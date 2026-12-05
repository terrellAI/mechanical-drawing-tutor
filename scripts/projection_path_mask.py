"""Clip projected polylines against explicitly supplied answer curves.

This is curve coincidence, not a buffered-line or bounding-box subtraction.
Straight segments must be numerically collinear.  ``tolerance`` is an absolute
curve *sampling deflection* in the input coordinate units, not a stroke width.

For different samplings of a circle/ellipse/parabola/hyperbola, the vertices
must first satisfy the same nondegenerate conic to numerical precision.  Their
chord deflections must then fit the declared tolerance.  A projective conic
parameter identifies the common arc, including reversed and closed curves.
Other curves can match between shared vertices when both ordered subpaths
stay within the declared deflection.  Unanchored, unrecognised curves are
conservatively retained: proximity alone cannot establish curve identity.

Consecutive duplicate points are collapsed; empty, singleton and wholly
zero-length polylines are ignored.  Malformed/nonfinite coordinates and
negative/nonfinite tolerances are rejected.  Both public functions return
fresh lists, preserve source-path direction, and share exactly the same cut
intervals.  Point-only intersections have zero length and are never removed.

Standard library only.  Segment bounding boxes reject unrelated pairs early;
conic identity and sampling checks are performed once per polyline pair.
"""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE

import math

__all__ = ["mask_projected_paths", "select_projected_paths"]


def _dot(a, b):
    return a[0]*b[0]+a[1]*b[1]


def _sub(a, b):
    return (a[0]-b[0], a[1]-b[1])


def _cross(a, b):
    return a[0]*b[1]-a[1]*b[0]


def _lerp(a, b, t):
    if t <= 0:
        return list(a)
    if t >= 1:
        return list(b)
    return [a[0]+t*(b[0]-a[0]), a[1]+t*(b[1]-a[1])]


def _normalise(paths, name):
    if not isinstance(paths, (list, tuple)):
        raise TypeError(name+" must be a list of 2D polylines")
    result = []
    for path in paths:
        if not isinstance(path, (list, tuple)):
            raise TypeError(name+" must contain polylines")
        points = []
        for point in path:
            if not isinstance(point, (list, tuple)) or len(point) != 2:
                raise ValueError(name+" points must have exactly two coordinates")
            if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in point):
                raise ValueError(name+" coordinates must be real numbers")
            value = tuple(float(v) for v in point)
            if not all(math.isfinite(v) for v in value):
                raise ValueError(name+" coordinates must be finite")
            if not points or value != points[-1]:
                points.append(value)
        if len(points) >= 2:
            result.append(points)
    return result


def _bounds(points):
    return (min(p[0] for p in points), min(p[1] for p in points),
            max(p[0] for p in points), max(p[1] for p in points))


def _near_boxes(a, b, epsilon):
    return not (a[2]+epsilon < b[0] or b[2]+epsilon < a[0]
                or a[3]+epsilon < b[1] or b[3]+epsilon < a[1])


def _curved(points, epsilon):
    if len(points) < 3:
        return False
    a = points[0]
    b = max(points[1:], key=lambda p: math.dist(a, p))
    direction = _sub(b, a)
    length = math.hypot(*direction)
    return length > epsilon and any(abs(_cross(direction, _sub(p, a))) > epsilon*length
                                    for p in points[1:])


def _exact_interval(a, b, c, d, epsilon):
    direction = _sub(b, a)
    length = math.hypot(*direction)
    if length <= epsilon:
        return None
    if any(abs(_cross(direction, _sub(p, a))) > epsilon*length for p in (c, d)):
        return None
    values = sorted(_dot(_sub(p, a), direction)/(length*length) for p in (c, d))
    lo, hi = max(0., values[0]), min(1., values[1])
    return (lo, hi) if (hi-lo)*length > epsilon else None


def _fit_conic(points, epsilon):
    """Return a normalized implicit conic only when all samples determine it."""
    if not _curved(points, epsilon):
        return None
    box = _bounds(points)
    origin = ((box[0]+box[2])/2, (box[1]+box[3])/2)
    scale = max(box[2]-box[0], box[3]-box[1])
    xy = [((p[0]-origin[0])/scale, (p[1]-origin[1])/scale) for p in points]
    rows = [[x*x, x*y, y*y, x, y, 1.] for x, y in xy]
    # Rank-five nullspace of the six conic coefficients.  Rank six means the
    # samples do not lie on one conic; rank below five is underdetermined.
    pivots = []
    for column in range(6):
        row = len(pivots)
        if row == len(rows):
            break
        pivot = max(range(row, len(rows)), key=lambda i: abs(rows[i][column]))
        if abs(rows[pivot][column]) < 1e-11:
            continue
        rows[row], rows[pivot] = rows[pivot], rows[row]
        factor = rows[row][column]
        rows[row] = [v/factor for v in rows[row]]
        for i in range(len(rows)):
            if i != row:
                factor = rows[i][column]
                rows[i] = [v-factor*w for v, w in zip(rows[i], rows[row])]
        pivots.append(column)
    if len(pivots) != 5:
        return None
    free = next(i for i in range(6) if i not in pivots)
    coeff = [0.]*6
    coeff[free] = 1.
    for row, column in enumerate(pivots):
        coeff[column] = -rows[row][free]
    norm = math.sqrt(sum(v*v for v in coeff))
    coeff = tuple(v/norm for v in coeff)
    a, b, c, d, e, f = coeff
    determinant = a*c*f+b*d*e/4-a*e*e/4-c*d*d/4-b*b*f/4
    if abs(determinant) < 1e-14:
        return None  # A union of lines is not a smooth sampled conic.
    return origin, scale, coeff


def _conic_value_gradient(model, point):
    origin, scale, (a, b, c, d, e, f) = model
    x, y = (point[0]-origin[0])/scale, (point[1]-origin[1])/scale
    return (a*x*x+b*x*y+c*y*y+d*x+e*y+f,
            (2*a*x+b*y+d, b*x+2*c*y+e))


def _conic_distance(model, point):
    """Newton normal projection is used for small chord-deflection checks."""
    candidate = list(point)
    for _ in range(6):
        value, gradient = _conic_value_gradient(model, candidate)
        denominator = _dot(gradient, gradient)
        if denominator < 1e-28:
            return math.inf
        step = value*model[1]/denominator
        candidate[0] -= step*gradient[0]
        candidate[1] -= step*gradient[1]
    return math.dist(point, candidate)


def _samples_on_conic(model, points, epsilon):
    for point in points:
        value, gradient = _conic_value_gradient(model, point)
        norm = math.hypot(*gradient)
        if norm < 1e-14 or abs(value)*model[1]/norm > 32*epsilon:
            return False
    return True


def _deflection_fits(model, points, tolerance, epsilon):
    # Excludes coarse inscribed polygons; being concyclic is insufficient.
    return all(_conic_distance(model, _lerp(a, b, t)) <= tolerance+32*epsilon
               for a, b in zip(points, points[1:]) for t in (.25, .5, .75))


def _conic_parameters(model, points, base, epsilon):
    """A pencil of lines through a conic point parametrizes it modulo pi."""
    _, gradient = _conic_value_gradient(model, base)
    tangent_angle = math.atan2(gradient[0], -gradient[1]) % math.pi
    raw = [tangent_angle if math.dist(point, base) <= 32*epsilon
           else math.atan2(point[1]-base[1], point[0]-base[0]) % math.pi
           for point in points]
    result = [raw[0]]
    for previous, current in zip(raw, raw[1:]):
        delta = (current-previous+math.pi/2) % math.pi-math.pi/2
        result.append(result[-1]+delta)
    return result


def _merge(intervals, epsilon=1e-12):
    result = []
    for lo, hi in sorted(intervals):
        lo, hi = max(0., lo), min(1., hi)
        if hi-lo <= epsilon:
            continue
        if result and lo <= result[-1][1]+epsilon:
            result[-1][1] = max(result[-1][1], hi)
        else:
            result.append([lo, hi])
    return result


def _conic_intervals(path, mask, model, epsilon):
    base = mask[len(mask)//2]
    p = _conic_parameters(model, path, base, epsilon)
    m = _conic_parameters(model, mask, base, epsilon)
    for i, point in enumerate(path):
        for j, anchor in enumerate(mask):
            if math.dist(point, anchor) <= 32*epsilon:
                p[i] = m[j]+round((p[i]-m[j])/math.pi)*math.pi
                break
    mask_ranges = [(min(a, b), max(a, b)) for a, b in zip(m, m[1:])]
    result = [[] for _ in range(len(path)-1)]
    for i, (a, b) in enumerate(zip(p, p[1:])):
        if abs(b-a) < 1e-13:
            continue
        low, high = min(a, b), max(a, b)
        for start, end in mask_ranges:
            first = math.ceil((low-end)/math.pi-1e-12)
            last = math.floor((high-start)/math.pi+1e-12)
            for turn in range(first, last+1):
                lo, hi = max(low, start+turn*math.pi), min(high, end+turn*math.pi)
                if hi-lo > 1e-13:
                    # Linear interpolation in this local smooth parameter
                    # keeps every output cut on its original source segment.
                    result[i].append(tuple(sorted(((lo-a)/(b-a), (hi-a)/(b-a)))))
    return result


def _point_path_position(point, path, minimum_position=-math.inf):
    best_distance, best_position, offset = math.inf, 0., 0.
    for a, b in zip(path, path[1:]):
        direction = _sub(b, a)
        length = math.hypot(*direction)
        if not length:
            continue
        t = max(0., min(1., _dot(_sub(point, a), direction)/(length*length)))
        distance = math.dist(point, _lerp(a, b, t))
        position = offset+t*length
        if position >= minimum_position and distance < best_distance:
            best_distance, best_position = distance, position
        offset += length
    return best_distance, best_position


def _ordered_close(source, target, tolerance, epsilon):
    if (math.dist(source[0], target[0]) > 32*epsilon
            or math.dist(source[-1], target[-1]) > 32*epsilon):
        return False
    previous = 0.
    samples = [p for a, b in zip(source, source[1:]) for p in (a, _lerp(a, b, .5))]+[source[-1]]
    for point in samples[1:-1]:
        # A closed target has identical first/last points.  Use the occurrence
        # compatible with traversal order rather than jumping to its seam.
        distance, position = _point_path_position(point, target, previous-epsilon)
        if distance > tolerance+epsilon or position+epsilon < previous:
            return False
        previous = position
    return True


def _anchor_routes(mask, start, end, epsilon):
    if math.dist(mask[0], mask[-1]) > 32*epsilon:
        if start != end:
            yield mask[start:end+1] if start < end else mask[end:start+1][::-1]
        return
    period = len(mask)-1
    start, end = start % period, end % period
    # Shared anchors can lie inside a closed mask, and a full source cycle can
    # begin and finish at that same interior anchor.  Check both cyclic routes.
    for direction in (1, -1):
        count = ((end-start)*direction) % period or period
        yield [mask[(start+direction*i) % period] for i in range(count+1)]


def _anchored_intervals(path, mask, tolerance, epsilon):
    """Conservative fallback for nonconic curves with exact shared anchors."""
    result = [[] for _ in range(len(path)-1)]
    anchors = [(i, [j for j, q in enumerate(mask) if math.dist(p, q) <= 32*epsilon])
               for i, p in enumerate(path)]
    anchors = [(i, js) for i, js in anchors if js]
    for (start, js), (end, ks) in zip(anchors, anchors[1:]):
        source = path[start:end+1]
        for j in js:
            for k in ks:
                for target in _anchor_routes(mask, j, k, epsilon):
                    if (_ordered_close(source, target, tolerance, epsilon)
                            and _ordered_close(target, source, tolerance, epsilon)):
                        for i in range(start, end):
                            result[i].append((0., 1.))
                        break
    return result


def _curve_intervals(path, mask, path_model, mask_model, tolerance, epsilon):
    if not tolerance or not (_curved(path, epsilon) and _curved(mask, epsilon)):
        return None
    for model in (mask_model, path_model):
        if (model and _samples_on_conic(model, path, epsilon)
                and _samples_on_conic(model, mask, epsilon)
                and _deflection_fits(model, path, tolerance, epsilon)
                and _deflection_fits(model, mask, tolerance, epsilon)):
            return _conic_intervals(path, mask, model, epsilon)
    # Independently determined different conics must not become a match just
    # because two very shallow arcs have nearby shapes or shared endpoints.
    if path_model is not None and mask_model is not None:
        return None
    return _anchored_intervals(path, mask, tolerance, epsilon)


def _clip(paths, masks, tolerance, select):
    if (isinstance(tolerance, bool) or not isinstance(tolerance, (int, float))
            or not math.isfinite(tolerance) or tolerance < 0):
        raise ValueError("tolerance must be a finite nonnegative number")
    paths, masks = _normalise(paths, "paths"), _normalise(masks, "masks")
    # CAD intersection endpoints may differ by a few 1e-8 model units.  This
    # numerical floor is independent of the much larger sampling deflection.
    epsilon = max([1e-8]+[32*math.ulp(v) for path in paths+masks for point in path for v in point])
    prepared_masks = [(mask, _bounds(mask), [_bounds((a, b)) for a, b in zip(mask, mask[1:])],
                       _fit_conic(mask, epsilon) if tolerance else None) for mask in masks]
    output = []
    for path in paths:
        cuts = [[] for _ in range(len(path)-1)]
        path_box = _bounds(path)
        path_model = _fit_conic(path, epsilon) if tolerance else None
        for mask, mask_box, segment_boxes, mask_model in prepared_masks:
            if not _near_boxes(path_box, mask_box, tolerance+epsilon):
                continue
            curve_cuts = _curve_intervals(path, mask, path_model, mask_model, tolerance, epsilon)
            if curve_cuts is not None:
                for target, intervals in zip(cuts, curve_cuts):
                    target.extend(intervals)
            for i, (a, b) in enumerate(zip(path, path[1:])):
                box = _bounds((a, b))
                for (c, d), mask_segment_box in zip(zip(mask, mask[1:]), segment_boxes):
                    if not _near_boxes(box, mask_segment_box, epsilon):
                        continue
                    interval = _exact_interval(a, b, c, d, epsilon)
                    if interval:
                        cuts[i].append(interval)
        current = []
        for (a, b), intervals in zip(zip(path, path[1:]), cuts):
            length = math.dist(a, b)
            if length <= epsilon:
                continue
            occupied = _merge(intervals, epsilon/length)
            if select:
                kept = occupied
            else:
                kept, end = [], 0.
                for lo, hi in occupied:
                    if lo-end > epsilon/length:
                        kept.append((end, lo))
                    end = hi
                if 1-end > epsilon/length:
                    kept.append((end, 1.))
            for lo, hi in kept:
                start, end = _lerp(a, b, lo), _lerp(a, b, hi)
                if current and math.dist(current[-1], start) <= epsilon:
                    if math.dist(current[-1], end) > epsilon:
                        current.append(end)
                else:
                    if len(current) > 1:
                        output.append(current)
                    current = [start, end]
            if not kept or kept[-1][1] < 1-epsilon/length:
                if len(current) > 1:
                    output.append(current)
                current = []
        if len(current) > 1:
            output.append(current)
    return output


def mask_projected_paths(paths, masks, tolerance=0.12):
    """Return the continuous portions of ``paths`` not coincident with masks.

    Coordinates and ``tolerance`` must use the same units.  For CAD projections
    sampled with a 0.12 mm deflection, call this before applying pixel scaling.
    See the module docstring for the conservative curve-identity requirements.
    """
    return _clip(paths, masks, tolerance, select=False)


def select_projected_paths(paths, masks, tolerance=0.12):
    """Return only the coincident portions, using the identical mask cut points."""
    return _clip(paths, masks, tolerance, select=True)
