"""Standard-library geometry checks for orthographic point/line/plane lessons.

All input uses the existing right-handed world axes: x right, y back, z up.
The front, top and left projection planes have normal axes y, z and x.
This module never changes the view layout or applies a textbook-axis conversion.

These are geometric checks, not an image-to-model or hidden-line solver.
Intersections refer to infinite supporting lines and planes, not automatically
to bounded segments or polygons. All coordinates use one consistent unit.
Malformed, nonfinite, degenerate or numerically unrepresentable input raises
ValueError. A tolerance must be finite and satisfy 0 < tol < 1.
"""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE

from collections.abc import Sequence
from math import atan2, degrees, fsum, hypot, isfinite
from numbers import Real


_VIEW_AXES = {"front": 1, "top": 2, "left": 0}


def _number(value, name):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a finite real number")
    try:
        value = float(value)
    except (OverflowError, ValueError):
        raise ValueError(f"{name} must be a finite real number") from None
    if not isfinite(value):
        raise ValueError(f"{name} must be a finite real number")
    return value


def _vector(value, name):
    if (not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray))
            or len(value) != 3):
        raise ValueError(f"{name} must contain three finite real coordinates")
    return tuple(_number(item, f"{name}[{i}]") for i, item in enumerate(value))


def _tolerance(tol):
    tol = _number(tol, "tol")
    if not 0 < tol < 1:
        raise ValueError("tol must satisfy 0 < tol < 1")
    return tol


def _finite_vector(vector):
    if not all(isfinite(value) for value in vector):
        raise ValueError("geometry overflows; rescale the coordinates")
    return tuple(vector)


def _difference(a, b):
    return _finite_vector(tuple(x - y for x, y in zip(a, b)))


def _dot(a, b):
    try:
        result = fsum(x * y for x, y in zip(a, b))
    except (OverflowError, ValueError):
        raise ValueError("geometry overflows; rescale the coordinates") from None
    if not isfinite(result):
        raise ValueError("geometry overflows; rescale the coordinates")
    return result


def _cross(a, b):
    return _finite_vector((a[1] * b[2] - a[2] * b[1],
                           a[2] * b[0] - a[0] * b[2],
                           a[0] * b[1] - a[1] * b[0]))


def _length(vector):
    result = hypot(*vector)
    if not isfinite(result):
        raise ValueError("geometry length overflows; rescale the coordinates")
    return result


def _unit(vector, name):
    scale = max(abs(value) for value in vector)
    if scale == 0:
        raise ValueError(f"{name} must be nonzero")
    scaled = tuple(value / scale for value in vector)
    length = hypot(*scaled)
    return tuple(value / length for value in scaled)


def _advance(point, unit_direction, distance):
    if not isfinite(distance):
        raise ValueError("intersection is numerically unrepresentable")
    return _finite_vector(tuple(value + distance * component
                                for value, component in zip(point, unit_direction)))


def orthogonal_project(p, plane_point, normal):
    """Return the 3D foot of p on the plane through plane_point.

    The normal may have any finite nonzero magnitude or either sign. The
    result is still in world coordinates; use the existing page projection
    helper separately when a two-coordinate drawing location is needed.
    """
    point = _vector(p, "p")
    anchor = _vector(plane_point, "plane_point")
    unit_normal = _unit(_vector(normal, "normal"), "normal")
    distance = _dot(_difference(point, anchor), unit_normal)
    return _advance(point, unit_normal, -distance)


def classify_line(a, b, tol=1e-9):
    """Classify a nonzero line segment's projections in front/top/left views.

    Return length, projections[view]={kind, length}, and angles_degrees[view].
    Angles are the acute inclinations of the spatial line to the projection
    planes, not its projected angles to page axes. Classification uses tol
    on normalized direction components. Projected lengths are not snapped
    to zero or to true length when they merely fall within that tolerance.
    """
    tolerance = _tolerance(tol)
    first, second = _vector(a, "a"), _vector(b, "b")
    direction = _difference(second, first)
    unit = _unit(direction, "line direction")
    length = _length(direction)
    projections, angles = {}, {}
    for view, axis in _VIEW_AXES.items():
        in_plane = tuple(direction[i] for i in range(3) if i != axis)
        unit_in_plane = tuple(unit[i] for i in range(3) if i != axis)
        projected_ratio = hypot(*unit_in_plane)
        perpendicular_ratio = abs(unit[axis])
        if projected_ratio <= tolerance:
            kind = "point"
        elif perpendicular_ratio <= tolerance:
            kind = "true_length"
        else:
            kind = "shortened"
        projections[view] = {"kind": kind, "length": hypot(*in_plane)}
        angles[view] = degrees(atan2(perpendicular_ratio, projected_ratio))
    return {"length": length, "projections": projections, "angles_degrees": angles}


def classify_plane(vertices, tol=1e-9):
    """Classify an ordered, convex, coplanar polygon's projection shapes.

    Return a unit normal following vertex winding and projections[view]
    with kind true_shape, edge_on or distorted. Reversed winding reverses
    the normal but not the projection kinds. Collinear intermediate boundary
    vertices are allowed; duplicate vertices, self-intersections, concavity,
    zero-area and noncoplanar polygons are rejected.

    Coplanarity, duplicate-point and near-collinearity tolerances are relative
    to the polygon's size, independent of its translation. Angular tests use
    normalized directions. No general polygon triangulation is performed.
    """
    tolerance = _tolerance(tol)
    if (not isinstance(vertices, Sequence)
            or isinstance(vertices, (str, bytes, bytearray)) or len(vertices) < 3):
        raise ValueError("vertices must be an ordered polygon of at least three points")
    points = [_vector(value, f"vertices[{i}]") for i, value in enumerate(vertices)]
    offsets = [_difference(point, points[0]) for point in points]
    extent = max(_length(offset) for offset in offsets)
    if extent == 0:
        raise ValueError("polygon must have nonzero area")
    local = [tuple(value / extent for value in offset) for offset in offsets]
    for i, point in enumerate(local):
        for other in local[:i]:
            if _length(_difference(point, other)) <= tolerance:
                raise ValueError("polygon contains duplicate or indistinguishable vertices")

    # The longest anchor vector avoids privileging a short first edge.
    baseline = max(local[1:], key=_length)
    crosses = [_cross(baseline, point) for point in local[1:]]
    strongest = max(crosses, key=_length)
    if _length(strongest) <= tolerance:
        raise ValueError("polygon is collinear or numerically degenerate")
    normal = _unit(strongest, "plane normal")
    if any(abs(_dot(point, normal)) > tolerance for point in local):
        raise ValueError("polygon vertices are not coplanar")

    signed_area_twice = fsum(_dot(_cross(local[i], local[(i + 1) % len(local)]), normal)
                             for i in range(len(local)))
    if abs(signed_area_twice) <= tolerance:
        raise ValueError("polygon has zero area or invalid vertex ordering")
    if signed_area_twice < 0:
        normal = tuple(-value for value in normal)

    # In an ordered convex polygon, every other vertex lies on the inner side
    # of every directed boundary edge. This also catches crossed outlines.
    for i, start in enumerate(local):
        edge = _difference(local[(i + 1) % len(local)], start)
        edge_unit = _unit(edge, "polygon edge")
        for point in local:
            side = _dot(_cross(edge_unit, _difference(point, start)), normal)
            if side < -tolerance:
                raise ValueError("polygon must be convex and ordered around its boundary")

    projections = {}
    for view, axis in _VIEW_AXES.items():
        parallel_component = hypot(*(normal[i] for i in range(3) if i != axis))
        if abs(normal[axis]) <= tolerance:
            kind = "edge_on"
        elif parallel_component <= tolerance:
            kind = "true_shape"
        else:
            kind = "distorted"
        projections[view] = {"kind": kind}
    return {"normal": normal, "projections": projections}


def line_plane_intersection(p, d, q, n, tol=1e-9):
    """Intersect the infinite line p+t*d with the plane through q, normal n.

    Return kind contained, parallel or intersecting. A unique intersection
    additionally has parameter t and its 3D point. Direction and normal must
    be nonzero, but need not be unit vectors. tol is used on normalized
    angular relationships and as an absolute distance in the input unit for
    containment. Scaling d changes t but not the represented line or hit.
    The caller must separately check segment/polygon bounds when applicable.
    """
    tolerance = _tolerance(tol)
    point, direction = _vector(p, "p"), _vector(d, "d")
    anchor, normal = _vector(q, "q"), _vector(n, "n")
    unit_direction = _unit(direction, "line direction")
    unit_normal = _unit(normal, "plane normal")
    cosine = _dot(unit_direction, unit_normal)
    distance = _dot(_difference(anchor, point), unit_normal)
    if abs(cosine) <= tolerance:
        return {"kind": "contained" if abs(distance) <= tolerance else "parallel"}
    travel = distance / cosine
    hit = _advance(point, unit_direction, travel)
    parameter = travel / _length(direction)
    if not isfinite(parameter):
        raise ValueError("line parameter overflows; rescale the direction")
    return {"kind": "intersecting", "parameter": parameter, "point": hit}


def line_relation(a, b, c, d, tol=1e-9):
    """Classify the infinite supporting lines AB and CD in 3D.

    Return kind coincident, parallel, intersecting or skew. Intersecting
    lines also return point and parameters (s,t) for A+s*(B-A), C+t*(D-C).
    Parameters outside 0..1 are valid here: this is not a segment test.
    tol is dimensionless for directions, and an absolute input-unit distance
    for coincidence/coplanarity. Projected crossings are never used to infer
    spatial intersections. Both endpoint pairs must define nonzero lines.
    """
    tolerance = _tolerance(tol)
    first, second = _vector(a, "a"), _vector(b, "b")
    third, fourth = _vector(c, "c"), _vector(d, "d")
    ab, cd = _difference(second, first), _difference(fourth, third)
    u, v = _unit(ab, "AB direction"), _unit(cd, "CD direction")
    offset = _difference(third, first)
    cross = _cross(u, v)
    sine = _length(cross)
    if sine <= tolerance:
        distance = _length(_cross(offset, u))
        return {"kind": "coincident" if distance <= tolerance else "parallel"}

    common_normal = tuple(value / sine for value in cross)
    if abs(_dot(offset, common_normal)) > tolerance:
        return {"kind": "skew"}
    travel_ab = _dot(_cross(offset, v), common_normal) / sine
    travel_cd = _dot(_cross(offset, u), common_normal) / sine
    first_hit = _advance(first, u, travel_ab)
    second_hit = _advance(third, v, travel_cd)
    # Coplanarity may be satisfied within tolerance, so report the midpoint
    # of the two numerically closest points rather than privileging one line.
    point = _finite_vector(tuple(x / 2 + y / 2 for x, y in zip(first_hit, second_hit)))
    parameters = (travel_ab / _length(ab), travel_cd / _length(cd))
    if not all(isfinite(value) for value in parameters):
        raise ValueError("line parameters overflow; rescale the endpoint separation")
    return {"kind": "intersecting", "point": point, "parameters": parameters}
