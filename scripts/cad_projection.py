"""Optional exact CAD hidden-line projection of an already modeled cq.Shape.

World axes are x right, y back, z up. Returned polylines use Cartesian Y up,
the shape's original units, and the world origin: no layout, scaling or SVG
Y inversion is applied. HLR visibility is computed by Open CASCADE; curved
edges are subsequently approximated by polylines. This module neither builds
a solid from an image nor infers missing dimensions or topology.

CadQuery/OCP is imported only when project_shape is called. The standard
library drawing helpers can therefore be used without this optional stack.
"""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE

from math import atan2, ceil, dist, floor, hypot, isfinite, pi
from numbers import Real


_VIEWS = {
    "front": ((0, -1, 0), (1, 0, 0)),
    "top": ((0, 0, 1), (1, 0, 0)),
    "left": ((-1, 0, 0), (0, -1, 0)),
    "iso": ((1, -1, 1), (1, 1, 0)),
    # Optical frame used for visibility in the book's half-depth cabinet view.
    "cabinet_normal": ((-2**-.5/2, -1, 2**-.5/2), (1, -2**-.5/2, 0)),
}
_KERNEL_TOLERANCE = 1e-7
_MIN_DEFLECTION = 1e-6


def _clean_path(points, tolerance):
    """Remove numerical repeats only, retaining each actual HLR edge split."""
    result = []
    for point in points:
        if not all(isfinite(value) for value in point):
            raise RuntimeError("CAD projection produced a nonfinite coordinate")
        if not result or dist(point, result[-1]) > tolerance:
            result.append(point)
    if len(result) > 2 and dist(result[0], result[-1]) <= tolerance:
        result[-1] = result[0]
    return result if len(result) >= 2 else None


def _same_path(first, second, tolerance):
    """Compare sampled paths, including reverse direction and closed-loop phase."""
    if len(first) != len(second):
        return False
    if all(dist(a, b) <= tolerance for a, b in zip(first, second)):
        return True
    if all(dist(a, b) <= tolerance for a, b in zip(first, reversed(second))):
        return True
    if first[0] != first[-1] or second[0] != second[-1]:
        return False
    a, b = first[:-1], second[:-1]
    size = len(a)
    for offset, point in enumerate(b):
        if dist(a[0], point) > tolerance:
            continue
        for direction in (1, -1):
            if all(dist(a[index], b[(offset + direction*index) % size]) <= tolerance
                   for index in range(size)):
                return True
    return False


def _unique_paths(paths, tolerance):
    result = []
    for path in paths:
        if not any(_same_path(path, other, tolerance) for other in result):
            result.append(path)
    return result


def _segment_covered(first, last, visible_segments, tolerance):
    """Check collinear coverage, allowing several visible segments to cover one."""
    length = dist(first, last)
    ux, uy = (last[0] - first[0])/length, (last[1] - first[1])/length
    intervals = []
    for start, end in visible_segments:
        sx, sy = start[0] - first[0], start[1] - first[1]
        ex, ey = end[0] - first[0], end[1] - first[1]
        if abs(sx*uy - sy*ux) > tolerance or abs(ex*uy - ey*ux) > tolerance:
            continue
        low, high = sorted((sx*ux + sy*uy, ex*ux + ey*uy))
        if high >= -tolerance and low <= length + tolerance:
            intervals.append((max(0.0, low), min(length, high)))
    reached = 0.0
    for low, high in sorted(intervals):
        if low > reached + tolerance:
            return False
        reached = max(reached, high)
        if reached >= length - tolerance:
            return True
    return False


def _refine_curve_samples(curve, parameters, deflection, screen_axes, source_samples=None):
    """Check the actual curve between quasi-uniform samples before drawing.

    HLR can return trimmed/BSpline adaptors for which the initial sampler's
    nominal deflection is optimistic. Quarter/midpoint checks refine those
    intervals, retaining straight edges as two-point paths. No visual fitting
    or curve type inference is used here: every new vertex is on the adaptor.
    """
    def point(parameter):
        value=curve.Value(parameter)
        xyz=(value.X(),value.Y(),value.Z())
        result=tuple(sum(v*a for v,a in zip(xyz,axis)) for axis in screen_axes)
        if not all(isfinite(v) for v in result):
            raise RuntimeError('HLR curve returned a nonfinite sample')
        return result
    def distance_to_chord(value,a,b):
        dx,dy=b[0]-a[0],b[1]-a[1]
        squared=dx*dx+dy*dy
        t=max(0.,min(1.,((value[0]-a[0])*dx+(value[1]-a[1])*dy)/squared)) if squared else 0.
        return hypot(value[0]-a[0]-t*dx,value[1]-a[1]-t*dy)
    values=[point(t) for t in parameters]
    result=[]
    def append(parameter, projected):
        result.append(projected)
        if source_samples is not None:
            value=curve.Value(parameter)
            source_samples.append((parameter,(value.X(),value.Y(),value.Z())))
    append(parameters[0],values[0])
    def interval(start,end,a,b,depth=0):
        probes=[point(start+(end-start)*fraction) for fraction in (.25,.5,.75)]
        if max(distance_to_chord(value,a,b) for value in probes)<=deflection:
            append(end,b)
            return
        if depth>=24 or len(result)>100000:
            raise RuntimeError('HLR curve sampling did not converge at the requested deflection')
        middle=(start+end)/2
        interval(start,middle,a,probes[1],depth+1)
        interval(middle,end,probes[1],b,depth+1)
    for start,end,a,b in zip(parameters,parameters[1:],values,values[1:]):
        interval(start,end,a,b)
    return result


def _conic_extrema_parameters(curve, curve_type, screen_axes, start, end):
    """Keep exact coordinate limits, independently of the chord-error budget.

    A sufficiently fine polygon can still lie strictly inside a circle at its
    extreme depth. Orthographic transfer needs that actual coordinate to exist
    on the finite drawing. For C + a*cos(t) + b*sin(t), each projected coordinate
    has derivative zero at atan2(b, a) modulo pi. Preserve those parameters in
    each real HLR interval; no screen-space extension or snapping is involved.
    """
    if curve_type not in ('circle', 'ellipse'):
        return []
    conic = curve.Circle() if curve_type == 'circle' else curve.Ellipse()
    major = conic.Radius() if curve_type == 'circle' else conic.MajorRadius()
    minor = conic.Radius() if curve_type == 'circle' else conic.MinorRadius()
    position = conic.Position()
    x_direction, y_direction = position.XDirection(), position.YDirection()
    x_axis = (x_direction.X(), x_direction.Y(), x_direction.Z())
    y_axis = (y_direction.X(), y_direction.Y(), y_direction.Z())
    result = []
    for axis in screen_axes:
        a = major * sum(x*y for x,y in zip(x_axis, axis))
        b = minor * sum(x*y for x,y in zip(y_axis, axis))
        if hypot(a, b) <= _KERNEL_TOLERANCE:
            continue
        phase = atan2(b, a)
        for k in range(ceil((start-phase)/pi), floor((end-phase)/pi)+1):
            parameter = phase+k*pi
            if start < parameter < end:
                result.append(parameter)
    return result


def project_shape(shape, view, deflection=0.1, *, include_sources=False):
    """Return {'visible': [...], 'hidden': [...], 'bounds': (xmin,ymin,xmax,ymax)}.

    Each path is a list of (x,y) float tuples representing one HLR edge or
    visibility fragment. view is exactly front, top, left or iso. Directions
    and screen bases are fixed by _VIEWS; iso has X=(x+y)/sqrt(2) and
    Y=(-x+y+2*z)/sqrt(6). Accept a cq.Shape, e.g. workplane.val(), not a
    Workplane. Null, invalid, empty and point-only projections are rejected.

    deflection is a finite real number in model units, at least
    max(1e-6, model_bounding_box_diagonal*1e-8). The relative floor prevents
    impractically dense sampling; rescale the model for smaller tolerances.
    Short edges may be sampled more finely than requested to avoid collapsing
    small closed contours. Bounds enclose the returned sampled polylines.

    Sharp edges and silhouettes are included; Rg1 tangencies and surface seams
    are omitted. Numerically repeated paths and hidden paths wholly covered
    by matching visible samples or collinear visible segments are removed.
    Partial overlaps and coincident curves with different discretizations
    are not geometrically trimmed. Render ALL hidden paths first and ALL
    visible paths last, with visible stroke width at least the hidden width.

    Missing/broken optional imports and kernel projection/sampling failures
    raise RuntimeError. Bad values/geometry raise ValueError; a non-cq.Shape
    raises TypeError. This function does not modify the input solid.

    With include_sources=True, source_paths contains visible/hidden records
    aligned with every returned path and sample. Each record retains the
    actual source HLR curve's 3D points, parameters, type and parameter range.
    This is construction provenance, not a reconstruction from projected
    pixels. The default return shape remains unchanged for existing callers.
    """
    if not isinstance(view, str) or view not in _VIEWS:
        raise ValueError("view must be front, top, left or iso")
    if type(include_sources) is not bool:
        raise ValueError("include_sources must be a boolean")
    if isinstance(deflection, bool) or not isinstance(deflection, Real):
        raise ValueError("deflection must be a finite real number")
    try:
        requested = float(deflection)
    except (OverflowError, ValueError):
        raise ValueError("deflection must be a finite real number") from None
    if not isfinite(requested) or requested < _MIN_DEFLECTION:
        raise ValueError("deflection must be finite and at least 1e-6 model units")

    try:
        import cadquery as cq
        from OCP.GCPnts import GCPnts_QuasiUniformDeflection
        from OCP.GeomAbs import GeomAbs_Line
        from OCP.HLRAlgo import HLRAlgo_Projector
        from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape, HLRBRep_TypeOfResultingEdge
        from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    except (ImportError, OSError) as error:
        raise RuntimeError(
            "CAD projection requires a working CadQuery and OCP installation; "
            "install the optional 'cadquery' package in this Python environment"
        ) from error

    if not isinstance(shape, cq.Shape):
        raise TypeError("shape must be a CadQuery cq.Shape; use workplane.val()")
    if shape.wrapped.IsNull() or not shape.isValid() or not shape.Edges():
        raise ValueError("shape must be valid, nonempty and contain edges")
    try:
        box = shape.BoundingBox()
        coordinates = (box.xmin, box.ymin, box.zmin, box.xmax, box.ymax, box.zmax)
        diagonal = hypot(box.xlen, box.ylen, box.zlen)
    except Exception as error:
        raise ValueError("shape must have a finite usable bounding box") from error
    if (not all(isfinite(value) for value in coordinates)
            or not isfinite(diagonal) or diagonal <= _KERNEL_TOLERANCE):
        raise ValueError("shape must have finite coordinates and a nonzero extent")
    minimum = max(_MIN_DEFLECTION, diagonal*1e-8)
    if requested < minimum:
        raise ValueError(f"deflection must be at least {minimum:g} for this model scale")
    tolerance = max(_KERNEL_TOLERANCE, diagonal*1e-12)

    normal, x_direction = _VIEWS[view]
    screen_x=tuple(v/hypot(*x_direction) for v in x_direction)
    n=tuple(v/hypot(*normal) for v in normal)
    screen_y=(n[1]*screen_x[2]-n[2]*screen_x[1],
              n[2]*screen_x[0]-n[0]*screen_x[2],
              n[0]*screen_x[1]-n[1]*screen_x[0])
    try:
        hlr = HLRBRep_Algo()
        hlr.Add(shape.wrapped)
        axes = gp_Ax2(gp_Pnt(), gp_Dir(*normal), gp_Dir(*x_direction))
        hlr.Projector(HLRAlgo_Projector(axes))
        hlr.Update()
        hlr.Hide()
        converted = HLRBRep_HLRToShape(hlr)

        def sample_compounds(compounds):
            paths = []
            source_records = []
            for compound in compounds:
                if compound.IsNull():
                    continue
                # Request source 3D curves with exact HLR visibility intervals.
                # The kernel's already-projected VCompound can downgrade an
                # oblique ellipse to a coarse linear BSpline, losing accuracy
                # before our requested drawing deflection is applied.
                for edge in cq.Shape(compound).Edges():
                    length = edge.Length()
                    if not isfinite(length):
                        raise RuntimeError("HLR produced a nonfinite edge length")
                    if length <= tolerance:
                        continue
                    curve = edge._geomAdaptor()
                    start, end = curve.FirstParameter(), curve.LastParameter()
                    if not isfinite(start) or not isfinite(end):
                        raise RuntimeError("HLR produced a nonfinite curve parameter")
                    sampling = GCPnts_QuasiUniformDeflection(
                        curve, min(requested, length/16), start, end)
                    if not sampling.IsDone() or sampling.NbPoints() < 2:
                        raise RuntimeError("could not sample an HLR curve")
                    parameters = [sampling.Parameter(index)
                                  for index in range(1, sampling.NbPoints() + 1)]
                    curve_type=edge.geomType().lower()
                    parameters=sorted(set(parameters+_conic_extrema_parameters(
                        curve,curve_type,(screen_x,screen_y),start,end)))
                    # A short curved visibility interval may meet the drawing
                    # deflection with one chord. Keep its actual curvature so
                    # partial input/answer matching never mistakes it for an
                    # independent straight edge. These are real curve points.
                    if curve.GetType()!=GeomAbs_Line and len(parameters)<9:
                        parameters=sorted(set(parameters+[start+(end-start)*i/8 for i in range(9)]))
                    samples=[] if include_sources else None
                    raw_path=_refine_curve_samples(curve,parameters,min(requested,length/16),
                                                   (screen_x,screen_y),samples)
                    path = _clean_path(raw_path,tolerance)
                    if path is not None and not any(_same_path(path,other,tolerance) for other in paths):
                        paths.append(path)
                        if include_sources:
                            # Apply exactly the numerical-repeat removal used
                            # by _clean_path while keeping the genuine source
                            # parameter associated with each retained sample.
                            retained=[]
                            for index,point in enumerate(raw_path):
                                if not retained or dist(point,raw_path[retained[-1]])>tolerance:
                                    retained.append(index)
                            source_records.append(dict(
                                points=[samples[index][1] for index in retained],
                                parameters=[samples[index][0] for index in retained],
                                curve_type=curve_type,parameter_range=[start,end]))
            return paths,source_records

        kinds=(HLRBRep_TypeOfResultingEdge.HLRBRep_Sharp,HLRBRep_TypeOfResultingEdge.HLRBRep_OutLine)
        visible,visible_sources = sample_compounds(tuple(converted.CompoundOfEdges(kind,True,True) for kind in kinds))
        hidden,hidden_sources = sample_compounds(tuple(converted.CompoundOfEdges(kind,False,True) for kind in kinds))
    except Exception as error:
        raise RuntimeError(f"CAD hidden-line projection failed: {error}") from error

    visible_segments = [(first, last) for path in visible
                        for first, last in zip(path, path[1:])]
    retained_hidden = [index for index,path in enumerate(hidden)
              if not any(_same_path(path, other, tolerance) for other in visible)
              and not all(_segment_covered(first, last, visible_segments, tolerance)
                          for first, last in zip(path, path[1:]))]
    hidden = [hidden[index] for index in retained_hidden]
    if include_sources:
        hidden_sources = [hidden_sources[index] for index in retained_hidden]
    points = [point for path in visible + hidden for point in path]
    if not points:
        raise ValueError("projection contains no nonzero drawable edges")
    xs, ys = zip(*points)
    result = {"visible": visible, "hidden": hidden,
              "bounds": (min(xs), min(ys), max(xs), max(ys))}
    if include_sources:
        result["source_paths"]={"visible":visible_sources,"hidden":hidden_sources}
    return result
