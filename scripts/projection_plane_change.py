"""Metric, sequential changes of orthogonal projection planes.

Source: 何铭新、钱可强、徐祖茂《机械制图》第 7 版, printed pp. 101–111,
figures 3-52–3-66. Figures 3-67–3-70, pp. 112–115, rotate the object and
are a different operation: this module always keeps world geometry fixed.

World coordinates remain x right, y back, z up. A ProjectionSystem records
two perpendicular *actual* planes and an isometric paper chart for each.
Changing one plane preserves the other chart exactly. Its new common axis
is a real intersection line, never an edge of an arbitrarily cropped face.

The signed transfer is decoded from the replaced projection's distance to
the CURRENT old axis. It equals the signed distance to the retained plane,
but is not assumed to be world z, y, or x after the first change. A single
unfold_sign applies to the whole new plane. For points on both sides, a
globally consistent unfolding need not put every pair on opposite sides;
that condition is reported without taking absolute values or flipping
individual points.

This standard-library-only module has no page layout, display scale,
finite-plane cropping, labels, renderer, CAD, or animation dependencies.
"""

from __future__ import annotations

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE

from dataclasses import dataclass
import math
from numbers import Real
from types import MappingProxyType
from typing import Mapping, Sequence


TOLERANCE = 1e-9
Vec2 = tuple[float, float]
Vec3 = tuple[float, float, float]

__all__ = [
    "PlaneFrame", "PlaneChart", "Axis3D", "ProjectionSystem", "PlaneChangeResult",
    "make_system", "standard_system", "change_plane", "project_points",
    "reconstruct_point", "inverse_change", "line_parallel_plane",
    "line_normal_plane", "plane_edge_on_plane", "plane_true_shape_plane",
]


def _vec(value, size, label="coordinate"):
    try:
        values = tuple(value)
    except TypeError as exc:
        raise ValueError(f"{label} must have {size} finite coordinates") from exc
    if len(values) != size or any(isinstance(x, bool) or not isinstance(x, Real)
                                  or not math.isfinite(float(x)) for x in values):
        raise ValueError(f"{label} must have {size} finite numeric coordinates")
    return tuple(float(x) for x in values)


def _add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _mul(s, a):
    return tuple(s * x for x in a)


def _dot(a, b):
    return math.fsum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _length(a):
    return math.hypot(*a)


def _unit(a, size=3, label="direction"):
    a = _vec(a, size, label)
    length = _length(a)
    if length <= 1e-12:
        raise ValueError(f"{label} is degenerate")
    return _mul(1 / length, a)


def _left(a):
    return (-a[1], a[0])


def _name(name):
    if not isinstance(name, str) or not name.strip():
        raise ValueError("plane and point names must be nonempty strings")
    return name


def _sign(value):
    if isinstance(value, bool) or value not in (-1, 1):
        raise ValueError("unfold_sign must be +1 or -1 for the entire plane")
    return int(value)


def _tolerance(*vectors):
    return TOLERANCE * max(1.0, *(_length(v) for v in vectors))


def _plain(value):
    if isinstance(value, Mapping):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(item) for item in value]
    return value


@dataclass(frozen=True)
class PlaneFrame:
    """An affine plane with an explicit right-handed orthonormal 3D frame.

    u and v may have any nonzero magnitude, but must already be orthogonal;
    their orientation is preserved. normal = u × v is never inferred from
    a plane name such as H2 or V1.
    """

    name: str
    origin: Vec3
    u: Vec3
    v: Vec3

    def __post_init__(self):
        object.__setattr__(self, "name", _name(self.name))
        object.__setattr__(self, "origin", _vec(self.origin, 3, "plane origin"))
        u, v = _unit(self.u), _unit(self.v)
        if abs(_dot(u, v)) > TOLERANCE:
            raise ValueError("plane u and v must be orthogonal")
        v = _unit(_sub(v, _mul(_dot(u, v), u)))
        object.__setattr__(self, "u", u)
        object.__setattr__(self, "v", v)

    @property
    def normal(self):
        return _cross(self.u, self.v)

    def signed_distance(self, point):
        return _dot(_sub(_vec(point, 3, "point"), self.origin), self.normal)

    def project(self, point):
        point = _vec(point, 3, "point")
        return _sub(point, _mul(self.signed_distance(point), self.normal))

    @classmethod
    def from_normal(cls, name, origin, normal, u_hint=None):
        normal = _unit(normal, label="plane normal")
        if u_hint is None:
            candidates = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
            u_hint = min(candidates, key=lambda p: abs(_dot(p, normal)))
        u_hint = _vec(u_hint, 3, "plane u hint")
        u = _unit(_sub(u_hint, _mul(_dot(u_hint, normal), normal)), label="plane u hint")
        return cls(name, origin, u, _cross(normal, u))

    def to_dict(self):
        return _plain({"name": self.name, "origin": self.origin,
                       "u": self.u, "v": self.v, "normal": self.normal})

    @classmethod
    def from_dict(cls, data):
        try:
            result = cls(data["name"], data["origin"], data["u"], data["v"])
            if "normal" in data and _length(_sub(_vec(data["normal"], 3), result.normal)) > TOLERANCE:
                raise ValueError("serialized normal disagrees with the plane frame")
            return result
        except (KeyError, TypeError) as exc:
            raise ValueError("invalid serialized plane frame") from exc


@dataclass(frozen=True)
class PlaneChart:
    """Isometric 2D images of a PlaneFrame's origin, u and v.

    A reflection is allowed: unfolding an orthogonal plane onto paper can
    reverse orientation. Scaling or shearing is forbidden.
    """

    origin_2d: Vec2
    u_2d: Vec2
    v_2d: Vec2

    def __post_init__(self):
        for key in ("origin_2d", "u_2d", "v_2d"):
            object.__setattr__(self, key, _vec(getattr(self, key), 2, key))
        if (abs(_length(self.u_2d) - 1) > TOLERANCE
                or abs(_length(self.v_2d) - 1) > TOLERANCE
                or abs(_dot(self.u_2d, self.v_2d)) > TOLERANCE):
            raise ValueError("paper chart must be an isometry with an orthonormal 2D basis")

    def vector(self, plane, vector):
        vector = _vec(vector, 3, "3D vector")
        return _add(_mul(_dot(vector, plane.u), self.u_2d),
                    _mul(_dot(vector, plane.v), self.v_2d))

    def map(self, plane, point):
        return _add(self.origin_2d, self.vector(plane, _sub(_vec(point, 3), plane.origin)))

    def inverse(self, plane, point_2d):
        delta = _sub(_vec(point_2d, 2, "paper point"), self.origin_2d)
        return _add(plane.origin, _add(_mul(_dot(delta, self.u_2d), plane.u),
                                      _mul(_dot(delta, self.v_2d), plane.v)))

    def to_dict(self):
        return _plain({"origin_2d": self.origin_2d,
                       "u_2d": self.u_2d, "v_2d": self.v_2d})


@dataclass(frozen=True)
class Axis3D:
    point: Vec3
    direction: Vec3

    def __post_init__(self):
        object.__setattr__(self, "point", _vec(self.point, 3, "axis point"))
        object.__setattr__(self, "direction", _unit(self.direction, label="axis direction"))

    def foot(self, point):
        return _add(self.point, _mul(_dot(_sub(_vec(point, 3), self.point), self.direction),
                                     self.direction))

    def to_dict(self):
        return _plain({"point": self.point, "direction": self.direction})


def _intersection_axis(first, second, point=None, direction=None):
    n1, n2 = first.normal, second.normal
    product = _dot(n1, n2)
    if abs(product) > TOLERANCE:
        raise ValueError("the new plane must be perpendicular to the retained plane")
    if point is None:
        c1, c2 = _dot(n1, first.origin), _dot(n2, second.origin)
        point = _mul(1 / (1 - product * product),
                     _add(_mul(c1 - product * c2, n1), _mul(c2 - product * c1, n2)))
    axis = Axis3D(point, _cross(n1, n2) if direction is None else direction)
    for plane in (first, second):
        if abs(plane.signed_distance(axis.point)) > _tolerance(axis.point, plane.origin):
            raise ValueError("axis point must lie on both actual projection planes")
        if abs(_dot(axis.direction, plane.normal)) > TOLERANCE:
            raise ValueError("axis direction must be tangent to both projection planes")
    return axis


def _chart_from_axes(plane, anchor3, along3, across3, anchor2, along2, across2):
    def vector(value):
        return _add(_mul(_dot(value, along3), along2), _mul(_dot(value, across3), across2))
    return PlaneChart(_add(anchor2, vector(_sub(plane.origin, anchor3))),
                      vector(plane.u), vector(plane.v))


@dataclass(frozen=True)
class ProjectionSystem:
    planes: Mapping[str, PlaneFrame]
    charts: Mapping[str, PlaneChart]
    axis: Axis3D
    generation: int = 0

    def __post_init__(self):
        planes, charts = dict(self.planes), dict(self.charts)
        if len(planes) != 2 or set(planes) != set(charts):
            raise ValueError("a projection system needs exactly two named planes and charts")
        if any(not isinstance(p, PlaneFrame) or p.name != name for name, p in planes.items()):
            raise ValueError("projection system plane names do not match their frames")
        if any(not isinstance(c, PlaneChart) for c in charts.values()) or not isinstance(self.axis, Axis3D):
            raise ValueError("projection system needs explicit charts and an actual 3D axis")
        if isinstance(self.generation, bool) or not isinstance(self.generation, int) or self.generation < 0:
            raise ValueError("generation must be a nonnegative integer")
        first, second = tuple(planes.values())
        _intersection_axis(first, second, self.axis.point, self.axis.direction)
        p1, p2 = (charts[p.name].map(p, self.axis.point) for p in (first, second))
        d1, d2 = (charts[p.name].vector(p, self.axis.direction) for p in (first, second))
        if _length(_sub(p1, p2)) > _tolerance(p1, p2) or _length(_sub(d1, d2)) > TOLERANCE:
            raise ValueError("both paper charts must agree along their common axis")
        object.__setattr__(self, "planes", MappingProxyType(planes))
        object.__setattr__(self, "charts", MappingProxyType(charts))

    def project(self, plane_name, point):
        plane = self._plane(plane_name)
        return self.charts[plane_name].map(plane, point)

    def project_3d(self, plane_name, point):
        return self._plane(plane_name).project(point)

    def unproject(self, plane_name, point_2d):
        plane = self._plane(plane_name)
        return self.charts[plane_name].inverse(plane, point_2d)

    def _plane(self, name):
        if name not in self.planes:
            raise ValueError(f"plane {name!r} is not in this projection system")
        return self.planes[name]

    def axis_dict(self):
        first = next(iter(self.planes.values()))
        return _plain({"point_3d": self.axis.point, "direction_3d": self.axis.direction,
                       "point_2d": self.project(first.name, self.axis.point),
                       "direction_2d": self.charts[first.name].vector(first, self.axis.direction)})

    def to_dict(self):
        return {"version": 1, "kind": "projection-plane-system", "generation": self.generation,
                "planes": {name: p.to_dict() for name, p in self.planes.items()},
                "charts": {name: c.to_dict() for name, c in self.charts.items()},
                "axis": self.axis.to_dict()}

    as_dict = to_dict

    @classmethod
    def from_dict(cls, data):
        try:
            if data.get("version") != 1 or data.get("kind") != "projection-plane-system":
                raise ValueError("unsupported projection system schema")
            planes = {name: PlaneFrame.from_dict(item) for name, item in data["planes"].items()}
            charts = {name: PlaneChart(item["origin_2d"], item["u_2d"], item["v_2d"])
                      for name, item in data["charts"].items()}
            axis = Axis3D(data["axis"]["point"], data["axis"]["direction"])
            return cls(planes, charts, axis, data["generation"])
        except (KeyError, TypeError, AttributeError) as exc:
            raise ValueError("invalid serialized projection system") from exc


def make_system(first_plane, second_plane, *, axis_point=None, axis_direction=None,
                sheet_origin=(0, 0), sheet_axis=(1, 0), unfold_sign=-1):
    """Create a system with an arbitrary spatial and paper origin/basis.

    The first plane is the reference. Its across-axis direction
    ``axis_direction × first_plane.normal`` maps to the paper left-normal.
    The second plane's ``first_plane.normal`` maps to ``unfold_sign`` times
    that left-normal. All future changes retain the selected chart verbatim.
    """
    if not isinstance(first_plane, PlaneFrame) or not isinstance(second_plane, PlaneFrame):
        raise ValueError("make_system requires two PlaneFrame instances")
    if first_plane.name == second_plane.name:
        raise ValueError("projection planes must have distinct names")
    fold = _sign(unfold_sign)
    axis = _intersection_axis(first_plane, second_plane, axis_point, axis_direction)
    p2, t2 = _vec(sheet_origin, 2), _unit(sheet_axis, 2, "paper axis")
    m2, t3 = _left(t2), axis.direction
    first_chart = _chart_from_axes(first_plane, axis.point, t3, _cross(t3, first_plane.normal),
                                   p2, t2, m2)
    second_chart = _chart_from_axes(second_plane, axis.point, t3, first_plane.normal,
                                    p2, t2, _mul(fold, m2))
    return ProjectionSystem({first_plane.name: first_plane, second_plane.name: second_plane},
                             {first_plane.name: first_chart, second_plane.name: second_chart}, axis)


def standard_system(pair="VH"):
    """Initial textbook charts: V=(x,-z), H=(x,-y), W=(-y,-z).

    These are metric charts sharing X or Z. Separate page-panel placement
    belongs to a renderer and is deliberately absent from this kernel.
    """
    h = PlaneFrame("H", (0, 0, 0), (1, 0, 0), (0, 1, 0))
    v = PlaneFrame("V", (0, 0, 0), (1, 0, 0), (0, 0, 1))
    if pair == "VH":
        return make_system(h, v, axis_direction=(1, 0, 0), unfold_sign=-1)
    if pair == "VW":
        w = PlaneFrame("W", (0, 0, 0), (0, 1, 0), (0, 0, 1))
        return make_system(v, w, axis_direction=(0, 0, 1), sheet_axis=(0, -1), unfold_sign=1)
    raise ValueError("standard_system supports 'VH' and 'VW'; use make_system for other frames")


def _points(points):
    if not isinstance(points, Mapping):
        raise ValueError("points must map point names to world coordinates")
    return {_name(name): _vec(point, 3, f"point {name}") for name, point in points.items()}


def project_points(system, points):
    """Project any world points in an existing system, without a new change."""
    return {name: {plane_name: {"projection_2d": list(system.project(plane_name, point)),
                                "projection_3d": list(plane.project(point)),
                                "signed_distance_to_plane": plane.signed_distance(point)}
                   for plane_name, plane in system.planes.items()}
            for name, point in _points(points).items()}


def reconstruct_point(system, projections):
    """Invert two corresponding paper projections, including signed regions.

    Both projections must have the same station along the shared axis.
    The function also supports newly constructed points absent from the
    original input: figures 3-55, 3-61, 3-64 and 3-66 require this operation.
    """
    if not isinstance(projections, Mapping) or set(projections) != set(system.planes):
        raise ValueError("reconstruction needs one paper point for each current plane")
    first_name, second_name = tuple(system.planes)
    first = system.planes[first_name]
    p1 = system.unproject(first_name, projections[first_name])
    p2 = system.unproject(second_name, projections[second_name])
    mismatch = abs(_dot(_sub(p1, p2), system.axis.direction))
    if mismatch > _tolerance(p1, p2):
        raise ValueError("the two projections have inconsistent stations along their common axis")
    point = _add(p1, _mul(first.signed_distance(p2), first.normal))
    if _length(_sub(system.project_3d(second_name, point), p2)) > _tolerance(point, p2):
        raise ValueError("the two projections do not reconstruct a common world point")
    return point


@dataclass(frozen=True)
class PlaneChangeResult:
    previous_system: ProjectionSystem
    system: ProjectionSystem
    retained_name: str
    replaced_name: str
    new_name: str
    unfold_sign: int
    old_axis: dict
    new_axis: dict
    points: dict
    invariants: list

    @property
    def new_plane(self):
        return self.system.planes[self.new_name]

    @property
    def all_opposite_sides(self):
        return all(item["opposite_sides"] for item in self.points.values())

    def to_dict(self):
        return _plain({
            "version": 1, "kind": "projection-plane-change",
            "retained_name": self.retained_name, "replaced_name": self.replaced_name,
            "new_name": self.new_name, "unfold_sign": self.unfold_sign,
            "signed_distance_convention": "positive along the retained plane frame normal",
            "system": self.system.to_dict(), "previous_system": self.previous_system.to_dict(),
            "old_axis": self.old_axis, "new_axis": self.new_axis, "points": self.points,
            "all_opposite_sides": self.all_opposite_sides, "invariants": self.invariants,
        })

    as_dict = to_dict


def change_plane(system, points, *, keep, new_name=None, axis_point=None,
                 axis_direction=None, new_plane=None, unfold_sign=None):
    """Replace one plane and return a reusable system plus construction data.

    Supply either (new_name, axis_point, axis_direction) or new_plane. An
    axis must lie in the retained plane. It and that plane's normal span
    the new plane; the intersection cannot be moved off the retained plane.

    ``unfold_sign=+1`` maps positive retained-normal distances to the left
    normal of the directed new paper axis; -1 maps to the other side.
    If omitted, choose one global sign from the first non-axis point so
    that its two projections are on opposite sides. Other points report
    their own side check, including mixed regions where no global sign
    can satisfy every point. Signed distances are never replaced by abs().
    """
    if not isinstance(system, ProjectionSystem):
        raise ValueError("change_plane requires a ProjectionSystem")
    retained = system._plane(keep)
    replaced_name = next(name for name in system.planes if name != keep)
    replaced = system.planes[replaced_name]
    points = _points(points)
    if new_plane is not None:
        if not isinstance(new_plane, PlaneFrame):
            raise ValueError("new_plane must be a PlaneFrame")
        if axis_point is not None or axis_direction is not None:
            raise ValueError("supply a new_plane or an axis, not both")
        if new_name is not None and new_name != new_plane.name:
            raise ValueError("new_name disagrees with new_plane.name")
        new_name = new_plane.name
        # Removing the retained-normal component stays in the new plane
        # exactly when the two planes are perpendicular (checked below).
        anchor = retained.project(new_plane.origin)
        axis = _intersection_axis(retained, new_plane, anchor)
    else:
        if new_name is None or axis_point is None or axis_direction is None:
            raise ValueError("supply new_name, axis_point and axis_direction")
        axis = Axis3D(axis_point, axis_direction)
        if abs(retained.signed_distance(axis.point)) > _tolerance(axis.point, retained.origin):
            raise ValueError("new axis point must lie in the retained plane")
        if abs(_dot(axis.direction, retained.normal)) > TOLERANCE:
            raise ValueError("new axis direction must be tangent to the retained plane")
        new_plane = PlaneFrame(new_name, axis.point, axis.direction, retained.normal)
        _intersection_axis(retained, new_plane, axis.point, axis.direction)
    if _name(new_name) == keep:
        raise ValueError("the new plane must have a different name from the retained plane")

    retained_chart, replaced_chart = system.charts[keep], system.charts[replaced_name]
    old_axis = system.axis_dict()
    old_t2, old_p2 = old_axis["direction_2d"], old_axis["point_2d"]
    old_m2 = _left(old_t2)
    transfer_orientation = _dot(replaced_chart.vector(replaced, retained.normal), old_m2)
    if abs(abs(transfer_orientation) - 1) > TOLERANCE:
        raise ValueError("old replaced chart does not preserve retained-normal distances")
    new_p2 = retained_chart.map(retained, axis.point)
    new_t2 = _unit(retained_chart.vector(retained, axis.direction), 2)
    new_m2 = _left(new_t2)

    prepared = {}
    for name, point in points.items():
        r2, k2 = system.project(replaced_name, point), system.project(keep, point)
        old_foot3 = system.axis.foot(point)
        old_foot2 = system.project(replaced_name, old_foot3)
        raw_distance = _dot(_sub(r2, old_foot2), old_m2)
        transfer_distance = raw_distance / transfer_orientation
        foot3 = axis.foot(retained.project(point))
        foot2 = retained_chart.map(retained, foot3)
        keep_side = _dot(_sub(k2, foot2), new_m2)
        prepared[name] = (point, r2, k2, old_foot3, old_foot2, raw_distance,
                          transfer_distance, foot3, foot2, keep_side)
    if unfold_sign is None:
        fold = 1
        for values in prepared.values():
            product = values[6] * values[9]
            if abs(values[6]) > TOLERANCE and abs(values[9]) > TOLERANCE:
                fold = -1 if product > 0 else 1
                break
    else:
        fold = _sign(unfold_sign)
    new_chart = _chart_from_axes(new_plane, axis.point, axis.direction, retained.normal,
                                 new_p2, new_t2, _mul(fold, new_m2))
    next_system = ProjectionSystem({keep: retained, new_name: new_plane},
                                   {keep: retained_chart, new_name: new_chart}, axis,
                                   system.generation + 1)

    invariants = []

    def check(name, residual, scale=1.0):
        tolerance = TOLERANCE * max(1.0, scale)
        invariants.append({"name": name, "passed": abs(residual) <= tolerance,
                           "residual": float(abs(residual)), "tolerance": tolerance})

    check("new_plane_perpendicular_retained", _dot(retained.normal, new_plane.normal))
    check("new_axis_on_retained_plane", retained.signed_distance(axis.point), _length(axis.point))
    check("new_axis_on_new_plane", new_plane.signed_distance(axis.point), _length(axis.point))
    check("new_axis_tangent_retained", _dot(axis.direction, retained.normal))
    check("new_axis_tangent_new_plane", _dot(axis.direction, new_plane.normal))
    check("old_chart_distance_orientation", abs(transfer_orientation) - 1)
    records = {}
    for name, values in prepared.items():
        point, r2, k2, old_foot3, old_foot2, raw, distance, foot3, foot2, keep_side = values
        new_side = fold * distance
        new2 = _add(foot2, _mul(new_side, new_m2))
        new3 = new_plane.project(point)
        constructed3 = _add(foot3, _mul(distance, retained.normal))
        opposite = (abs(keep_side) <= TOLERANCE or abs(new_side) <= TOLERANCE
                    or keep_side * new_side < 0)
        records[name] = _plain({
            "point_3d": point, "retained_2d": k2, "replaced_2d": r2, "new_2d": new2,
            "old_axis_foot_2d": old_foot2, "new_axis_foot_2d": foot2,
            "old_axis_foot_3d": old_foot3, "new_axis_foot_3d": foot3,
            "signed_transfer_distance": distance,
            "replaced_axis_signed_distance": raw,
            "retained_axis_signed_distance": keep_side, "new_axis_signed_distance": new_side,
            "transfer_orientation": transfer_orientation, "opposite_sides": opposite,
            "retained_projection_3d": retained.project(point),
            "replaced_projection_3d": replaced.project(point), "projection_3d": new3,
            "projection_ray_3d": [point, new3],
        })
        scale = max(1.0, _length(point), _length(new2), _length(k2))
        check(f"{name}.signed_distance_transfer", distance - retained.signed_distance(point), scale)
        check(f"{name}.retained_projection_unchanged", _length(_sub(next_system.project(keep, point), k2)), scale)
        check(f"{name}.projector_perpendicular_new_axis", _dot(_sub(new2, k2), new_t2), scale)
        check(f"{name}.paper_projection_matches_chart", _length(_sub(new2, next_system.project(new_name, point))), scale)
        check(f"{name}.projection_3d_matches_transfer", _length(_sub(new3, constructed3)), scale)
        check(f"{name}.projection_on_new_plane", new_plane.signed_distance(new3), scale)
        check(f"{name}.ray_normal_new_plane", _length(_cross(_sub(new3, point), new_plane.normal)), scale)
        reconstructed = reconstruct_point(next_system, {keep: k2, new_name: new2})
        check(f"{name}.inverse_reconstruction", _length(_sub(reconstructed, point)), scale)

    return PlaneChangeResult(system, next_system, keep, replaced_name, new_name, fold,
                              old_axis, next_system.axis_dict(), records, invariants)


def inverse_change(result, retained_2d, new_2d):
    """Return a newly constructed point to the previous projection system."""
    point = reconstruct_point(result.system, {result.retained_name: retained_2d,
                                               result.new_name: new_2d})
    return _plain({"point_3d": point,
                   "retained_2d": result.previous_system.project(result.retained_name, point),
                   "replaced_2d": result.previous_system.project(result.replaced_name, point)})


def _helper_plane(system, keep, new_name, direction, sample_point, axis_point):
    retained = system._plane(keep)
    origin = retained.project(sample_point) if axis_point is None else _vec(axis_point, 3)
    if abs(retained.signed_distance(origin)) > _tolerance(origin, retained.origin):
        raise ValueError("helper axis point must lie in the retained plane")
    if new_name == keep:
        raise ValueError("new plane name must differ from the retained plane")
    return PlaneFrame(new_name, origin, direction, retained.normal)


def line_parallel_plane(system, keep, a, b, *, new_name, axis_point=None):
    """One change: a general line becomes parallel to the new plane.

    The new axis is parallel to the line's retained projection (figs. 3-52,
    3-53 and 3-54). A line already normal to the retained plane has a point
    projection and does not determine a unique axis; that case is rejected.
    """
    a, b = _vec(a, 3), _vec(b, 3)
    retained = system._plane(keep)
    direction = _unit(_sub(b, a), label="object line")
    tangent = _sub(direction, _mul(_dot(direction, retained.normal), retained.normal))
    tangent = _unit(tangent, label="retained line projection; choose an explicit axis for a point projection")
    return _helper_plane(system, keep, new_name, tangent, a, axis_point)


def line_normal_plane(system, keep, a, b, *, new_name, axis_point=None):
    """One change after the line is parallel to the retained plane.

    The new axis is perpendicular to its retained true-length projection;
    the new projection collapses (figs. 3-56, 3-57 and 3-65).
    """
    a, b = _vec(a, 3), _vec(b, 3)
    retained = system._plane(keep)
    direction = _unit(_sub(b, a), label="object line")
    if abs(_dot(direction, retained.normal)) > TOLERANCE:
        raise ValueError("line must first be parallel to the retained plane; use two changes")
    axis = _unit(_cross(retained.normal, direction))
    return _helper_plane(system, keep, new_name, axis, a, axis_point)


def _polygon_plane(points):
    try:
        points = [_vec(p, 3, "plane point") for p in points]
    except TypeError as exc:
        raise ValueError("object plane needs three or more coplanar points") from exc
    if len(points) < 3:
        raise ValueError("object plane needs three or more coplanar points")
    normal = None
    for i in range(1, len(points) - 1):
        for j in range(i + 1, len(points)):
            candidate = _cross(_sub(points[i], points[0]), _sub(points[j], points[0]))
            if _length(candidate) > 1e-12:
                normal = _unit(candidate)
                break
        if normal is not None:
            break
    if normal is None:
        raise ValueError("object plane points are collinear or coincident")
    scale = max(1.0, *(_length(_sub(p, points[0])) for p in points))
    if any(abs(_dot(_sub(p, points[0]), normal)) > TOLERANCE * scale for p in points):
        raise ValueError("object plane points must be coplanar")
    return points[0], normal


def plane_edge_on_plane(system, keep, points, *, new_name, axis_point=None):
    """Make a general plane edge-on (figs. 3-58, 3-62 and 3-64).

    A line in the object plane parallel to the retained plane supplies the
    new normal. Thus the new axis is perpendicular to that *level line's*
    retained projection, not to an arbitrary sloping polygon edge.
    """
    sample, normal = _polygon_plane(points)
    retained = system._plane(keep)
    level_line = _unit(_cross(normal, retained.normal),
                       label="level line; parallel planes do not determine a unique edge-on axis")
    axis = _unit(_cross(retained.normal, level_line))
    return _helper_plane(system, keep, new_name, axis, sample, axis_point)


def plane_true_shape_plane(system, keep, points, *, new_name, axis_point=None):
    """Make an already edge-on plane parallel to the new plane.

    General planes need the preceding edge-on change (figs. 3-59–3-62).
    """
    sample, normal = _polygon_plane(points)
    retained = system._plane(keep)
    if abs(_dot(normal, retained.normal)) > TOLERANCE:
        raise ValueError("object plane must first be edge-on to the retained plane; use two changes")
    axis = _unit(_cross(retained.normal, normal))
    return _helper_plane(system, keep, new_name, axis, sample, axis_point)
