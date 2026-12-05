#!/usr/bin/env python3
"""Small, exact BRep teaching cases for chapter four of 机械制图 (第7版).

Public API: ``build_solid_case(key)``.  All points, axes, and the returned
CadQuery solid use world x right, y back, z up, in millimetres.  Geometry is
deliberately contained in x/y [-70, 0], z [0, 70] for a shared lesson layout.
No independent drawing outline or mesh is stored: derive every view and mesh
from ``shape``.  Sample points are teaching constructions, not tessellations.

Most dimensions are authored teaching values, not measurements recovered from
the scanned textbook.  The cone-cylinder example uses the dimensions in
pp.174–175, table 4-3, translated into the existing world coordinate system.
"""

from __future__ import annotations

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE

import math
from typing import TYPE_CHECKING, Callable, Iterable

if TYPE_CHECKING:
    import cadquery as cq


CASE_KEYS = (
    "prism", "pyramid", "cylinder", "cone", "sphere", "cut_prism",
    "cut_cylinder", "cut_cone", "cut_sphere", "cross_cylinders",
    "offset_cylinders", "cone_cylinder_union",
)
_TOLERANCE = 2e-6
_CX, _CY = -35.0, -35.0


def _check(name: str, measured, expected, passed: bool) -> dict:
    return {"name": name, "passed": bool(passed), "measured": measured, "expected": expected}


def _small_residual(name: str, measured: float) -> dict:
    return _check(name, measured, f"<= {_TOLERANCE:g} mm", measured <= _TOLERANCE)


def _circle_angles(count: int = 8) -> list[float]:
    return [2 * math.pi * i / count for i in range(count)]


def _point_groups(groups: Iterable[Iterable[Iterable[float]]]) -> tuple[dict, list[dict]]:
    """Deduplicate spatial points while preserving each curve's connectivity."""
    points: dict[str, list[float]] = {}
    paths = []
    for group in groups:
        names = []
        for raw in group:
            point = [float(value) for value in raw]
            name = next((key for key, value in points.items() if math.dist(value, point) < 1e-9), None)
            if name is None:
                index = len(points)
                name = chr(65 + index) if index < 26 else f"P{index + 1}"
                points[name] = point
            names.append(name)
        paths.append({"points": names, "closed": True})
    return points, paths


def _polygon(radius: float, count: int) -> list[list[float]]:
    return [
        [_CX + radius * math.cos(math.pi / 2 + a), _CY + radius * math.sin(math.pi / 2 + a), 0.0]
        for a in _circle_angles(count)
    ]


def _prism(cq, vertices: list[list[float]], height: float):
    return cq.Workplane("XY").polyline([(p[0], p[1]) for p in vertices]).close().extrude(height).val()


def _pyramid(cq, vertices: list[list[float]], height: float):
    apex = [_CX, _CY, height]
    polygons = [list(reversed(vertices))]
    polygons += [[a, b, apex] for a, b in zip(vertices, vertices[1:] + vertices[:1])]
    faces = [
        cq.Face.makeFromWires(cq.Wire.makePolygon([cq.Vector(*p) for p in polygon], close=True))
        for polygon in polygons
    ]
    return cq.Solid.makeSolid(cq.Shell.makeShell(faces))


def _plane(origin: list[float], normal: list[float]) -> dict:
    length = math.sqrt(sum(value * value for value in normal))
    unit = [value / length for value in normal]
    return {"normal": unit, "offset": sum(a*b for a, b in zip(unit, origin)), "keep": "<="}


def _clip_below(cq, shape, height: float, slope_x: float, slope_y: float = 0.0):
    """Keep z <= height + slope_x*(x-CX) + slope_y*(y-CY)."""
    origin = [_CX, _CY, height]
    normal = [-slope_x, -slope_y, 1.0]
    plane = cq.Plane(origin=origin, xDir=(1, 0, slope_x), normal=normal)
    # All examples fit in a 70 mm box. This cutter covers their complete
    # positive half-space; it is never used as an infinite untrimmed surface.
    cutter = cq.Workplane(plane).rect(240, 240).extrude(240).val()
    return shape.cut(cutter).clean(), _plane(origin, normal)


def _z_axis(height: float, cx: float = _CX, cy: float = _CY, bottom: float = 0.0) -> list:
    return [[[cx, cy, bottom - 3], [cx, cy, height + 3]]]


def _sphere_axes(radius: float, cz: float) -> list:
    extent = radius + 3
    return [
        [[_CX - extent, _CY, cz], [_CX + extent, _CY, cz]],
        [[_CX, _CY - extent, cz], [_CX, _CY + extent, cz]],
        [[_CX, _CY, cz - extent], [_CX, _CY, cz + extent]],
    ]


def _plane_residual(points: dict, plane: dict) -> float:
    return max(abs(sum(a*b for a, b in zip(plane["normal"], p)) - plane["offset"]) for p in points.values())


def _range_violation(values: Iterable[float], lower: float, upper: float) -> float:
    return max(max(lower - value, value - upper, 0.0) for value in values)


def _polygon_boundary_distance(point: list[float], vertices: list[list[float]]) -> float:
    distances = []
    for a, b in zip(vertices, vertices[1:] + vertices[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / (dx*dx + dy*dy)
        t = min(1.0, max(0.0, t))
        distances.append(math.hypot(point[0] - a[0] - t*dx, point[1] - a[1] - t*dy))
    return min(distances)


def _simpson(function: Callable[[float], float], lower: float, upper: float, count: int = 2048) -> float:
    step = (upper - lower) / count
    middle = sum((4 if i % 2 else 2) * function(lower + i*step) for i in range(1, count))
    return step / 3 * (function(lower) + middle + function(upper))


def _latitude_circle(center_xy: list[float], radius: float, point_a: list[float]) -> list[list[float]]:
    """A closed 96-division circle, retaining exact A and cardinal extrema.

    The returned world samples lie on the analytic circle.  A is inserted
    when it is not one of the uniform samples; the polyline starts and closes
    at A.  Its rendering chords approximate the circle rather than defining
    new straight surface edges.
    """
    cx, cy = center_xy
    angle_a = math.atan2(point_a[1]-cy, point_a[0]-cx) % (2*math.pi)
    angles = _circle_angles(96)
    if min(abs(math.remainder(angle-angle_a, 2*math.pi)) for angle in angles) > 1e-12:
        angles = sorted(angles + [angle_a])
    samples = [[cx+radius*math.cos(angle), cy+radius*math.sin(angle), point_a[2]] for angle in angles]
    index_a = min(range(len(samples)), key=lambda index: math.dist(samples[index], point_a))
    samples[index_a] = list(point_a)
    samples = samples[index_a:] + samples[:index_a]
    return samples + [list(samples[0])]


def _surface_auxiliary(parameters: dict, points: dict) -> tuple[dict | None, list[dict]]:
    """Actual finite surface constructions; no centre-to-surface interior rays."""
    kind = parameters["kind"]
    if kind not in ("pyramid", "cone", "sphere", "cylinder"):
        return None, []
    a = list(points["A"])
    auxiliary = {"lines": [], "points": []}
    checks = []

    def mark(suffix, at, label):
        auxiliary["points"].append({"id": kind+"-"+suffix, "at": list(at), "label": label})

    def line(suffix, samples, explanation, method):
        item = {"id": kind+"-"+suffix, "points": [list(p) for p in samples],
                "explanation": explanation, "method": method}
        auxiliary["lines"].append(item)
        return item["id"]

    if kind == "pyramid":
        height = parameters["height"]
        cx, cy, _ = parameters["base_center"]
        vertices = parameters["base_vertices"]
        apex = [cx, cy, height]
        fraction = (height-a[2])/height
        foot = [apex[i]+(a[i]-apex[i])/fraction for i in range(3)]
        mark("S", apex, "S")
        mark("F", foot, "F")
        identifier = line("face-line", [apex, a, foot],
            f"连接锥顶S与A，在A所属的同一三角形棱面内延长，止于底棱上的F；"
            f"SA/SF=({height:g}−{a[2]:g})/{height:g}={fraction:g}，辅助线限定在有效棱面内的S—F线段。",
            "face_line")
        # Independently check the chosen face plane, finite base edge and
        # A's affine parameter on the bounded S--F segment.
        u = [vertices[1][i]-vertices[0][i] for i in range(3)]
        v = [apex[i]-vertices[0][i] for i in range(3)]
        normal = [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]
        norm = math.sqrt(sum(value*value for value in normal))
        plane_distance = max(abs(sum(normal[i]*(p[i]-vertices[0][i]) for i in range(3)))/norm for p in (apex, a, foot))
        reconstructed_a = [(1-fraction)*apex[i]+fraction*foot[i] for i in range(3)]
        checks.extend([
            _small_residual("auxiliary_"+identifier+"_face_plane_residual_mm", plane_distance),
            _small_residual("auxiliary_"+identifier+"_A_on_segment_residual_mm", math.dist(a, reconstructed_a)),
            _small_residual("auxiliary_"+identifier+"_finite_base_edge_residual_mm", _polygon_boundary_distance(foot, vertices)),
            _small_residual("auxiliary_"+identifier+"_base_height_residual_mm", abs(foot[2])),
            _small_residual("auxiliary_"+identifier+"_finite_height_violation_mm", _range_violation((p[2] for p in (apex,a,foot)), 0, height)),
        ])
        return auxiliary, checks

    if kind in ("cone", "cylinder"):
        cx, cy, _ = parameters["base_center"]
        radius, height = parameters["radius"], parameters["height"]
        if kind == "cone":
            local_radius = radius*(1-a[2]/height)
            apex = [cx, cy, height]
            foot = [cx+(a[0]-cx)*radius/local_radius, cy+(a[1]-cy)*radius/local_radius, 0.0]
            mark("S", apex, "S")
            mark("B", foot, "B")
            line("generatrix", [apex, a, foot],
                 f"通过锥顶S和A作素线，延长到基圆上的B；只保留S至B的圆锥面段。"
                 f"A高{a[2]:g} mm，SA/SB=({height:g}−{a[2]:g})/{height:g}，各视图使用同一分点参数。",
                 "generatrix")
            latitude_explanation = (f"过A作垂直锥轴的水平纬圆，z={a[2]:g} mm；"
                f"半径r={radius:g}×(1−{a[2]:g}/{height:g})，约为{local_radius:.6f} mm。"
                "L、R为这一纬圆最左、最右的表面点，不能用底圆半径代替。")
            surface_residual = lambda p: abs(math.hypot(p[0]-cx,p[1]-cy)-radius*(1-p[2]/height))
        else:
            local_radius = radius
            foot, top = [a[0],a[1],0.0], [a[0],a[1],height]
            mark("B", foot, "B")
            mark("T", top, "T")
            line("generatrix", [foot,a,top],
                 f"过A作平行柱轴的素线B—A—T，B在底面z=0，T在顶面z={height:g} mm；"
                 "只绘制有效柱面上的这一段。沿柱轴观察，整条素线积聚为圆周上的一点。",
                 "generatrix")
            latitude_explanation = (f"在A的高度z={a[2]:g} mm作半径{radius:g} mm的水平圆，圆周全部位于柱面。"
                "沿柱轴观察，它与柱面的积聚圆重合；L、R分别是该圆最左、最右的表面点。")
            surface_residual = lambda p: abs(math.hypot(p[0]-cx,p[1]-cy)-radius)
    else:
        center = parameters["center"]
        cx, cy, cz = center
        radius = parameters["radius"]
        height = cz+radius
        local_radius = math.sqrt(radius**2-(a[2]-cz)**2)
        latitude_explanation = (f"过球面点A作水平纬圆，z={a[2]:g} mm；"
            f"半径r=√({radius:g}²−({a[2]:g}−{cz:g})²)，约为{local_radius:.6f} mm。"
            "L、R在球面上，是该圆最左、最右的点；它们与A的正投影共用同一水平直径投影。")
        surface_residual = lambda p: abs(math.dist(p,center)-radius)

    latitude = _latitude_circle([cx,cy],local_radius,a)
    mark("L", [cx-local_radius,cy,a[2]], "L")
    mark("R", [cx+local_radius,cy,a[2]], "R")
    latitude_id = line("latitude",latitude,latitude_explanation,"latitude_circle")
    checks.extend([
        _small_residual("auxiliary_"+latitude_id+"_height_residual_mm", max(abs(p[2]-a[2]) for p in latitude)),
        _small_residual("auxiliary_"+latitude_id+"_radius_residual_mm", max(abs(math.hypot(p[0]-cx,p[1]-cy)-local_radius) for p in latitude)),
        _small_residual("auxiliary_"+latitude_id+"_passes_A_residual_mm", min(math.dist(p,a) for p in latitude)),
        _small_residual("auxiliary_"+latitude_id+"_closure_residual_mm", math.dist(latitude[0],latitude[-1])),
    ])
    for item in auxiliary["lines"]:
        samples = item["points"]
        checks.extend([
            _small_residual("auxiliary_"+item["id"]+"_analytic_surface_residual_mm", max(surface_residual(p) for p in samples)),
            _small_residual("auxiliary_"+item["id"]+"_finite_height_violation_mm", _range_violation((p[2] for p in samples), 0 if kind != "sphere" else cz-radius, height)),
        ])
    return auxiliary, checks


def _finish(cq, shape, points, centerlines, parameters, notes, *, extra_checks=(), edge_points=False, volume=None):
    shape = shape.clean()
    solids = shape.Solids()
    valid = shape.isValid()
    checks = [
        _check("valid_brep", valid, True, valid),
        _check("solid_count", len(solids), 1, len(solids) == 1),
    ]
    if not valid or len(solids) != 1:
        raise RuntimeError(f"Teaching case did not produce one valid solid: {checks}")
    shape = solids[0]
    closed = all(shell.Closed() for shell in shape.Shells())
    # Adaptive integration matters for trimmed curved faces.  In the offset
    # cylinder case the kernel's default fixed quadrature differs from an
    # independent section integral by about 0.72 mm³; do not hide that by
    # loosening the geometry check's acceptance tolerance.
    actual_volume = shape.Volume(tol=1e-9)
    bounds = shape.BoundingBox()
    extent = [bounds.xmin, bounds.ymin, bounds.zmin, bounds.xmax, bounds.ymax, bounds.zmax]
    envelope_violation = max(
        _range_violation((bounds.xmin, bounds.xmax, bounds.ymin, bounds.ymax), -70, 0),
        _range_violation((bounds.zmin, bounds.zmax), 0, 70),
    )
    face_distance = max(
        min(cq.Vertex.makeVertex(*p).distance(face) for face in shape.Faces())
        for p in points.values()
    )
    checks += [
        _check("closed_shells", closed, True, closed),
        _check("volume_mm3", actual_volume, "> 0", math.isfinite(actual_volume) and actual_volume > 0),
        _check("teaching_envelope", extent, "x/y in [-70,0], z in [0,70] mm", envelope_violation <= _TOLERANCE),
        _small_residual("surface_distance_mm", face_distance),
    ]
    if edge_points:
        edge_distance = max(
            min(cq.Vertex.makeVertex(*p).distance(edge) for edge in shape.Edges())
            for p in points.values()
        )
        checks.append(_small_residual("intersection_edge_distance_mm", edge_distance))
    if volume is not None:
        checks.append(_check("independent_volume_mm3", actual_volume, volume, abs(actual_volume - volume) <= max(1e-5, abs(volume) * 2e-6)))
    checks.extend(extra_checks)
    auxiliary, auxiliary_checks = _surface_auxiliary(parameters, points)
    if auxiliary is not None:
        checks.extend(auxiliary_checks)
        for item in auxiliary["lines"]:
            samples = list(item["points"])
            if item["method"] != "latitude_circle":
                # Straight construction segments must also stay on the face
                # between their endpoints. Circular samples are points on the
                # analytic curve, not permission to treat its chords as edges.
                samples += [[(a+b)/2 for a,b in zip(p,q)] for p,q in zip(samples,samples[1:])]
            measured = max(min(cq.Vertex.makeVertex(*p).distance(face) for face in shape.Faces()) for p in samples)
            checks.append(_small_residual("auxiliary_"+item["id"]+"_surface_distance_mm", measured))
        measured = max(min(cq.Vertex.makeVertex(*item["at"]).distance(face) for face in shape.Faces()) for item in auxiliary["points"])
        checks.append(_small_residual("auxiliary_points_surface_distance_mm", measured))
    failed = [item for item in checks if not item["passed"]]
    if failed:
        raise RuntimeError(f"Teaching case geometry validation failed: {failed}")
    parameters = {"units": "mm", "coordinate_system": "x右/y后/z上", **parameters}
    result = {"shape": shape, "points": points, "centerlines": centerlines,
              "parameters": parameters, "checks": checks, "notes": notes}
    if auxiliary is not None:
        result["teaching_auxiliary"] = auxiliary
    return result


def _basic_case(cq, key: str) -> dict:
    notes = ["尺寸为教学自拟值，未由无尺寸扫描图恢复；各视图应由同一实体生成。"]
    if key in ("prism", "pyramid"):
        count, height = (5, 46.0) if key == "prism" else (3, 48.0)
        radius = 24.0
        vertices = _polygon(radius, count)
        area = count * radius**2 * math.sin(2 * math.pi / count) / 2
        if key == "prism":
            shape = _prism(cq, vertices, height)
            point = [0.35*vertices[0][i] + 0.65*vertices[1][i] for i in range(3)]
            point[2] = 28.0
            volume = area * height
            notes.append("正五棱柱：A在一个侧棱面内部，可用该面的积聚投影取点。教材图4-1、4-3（p116–117）。")
        else:
            shape = _pyramid(cq, vertices, height)
            apex = [_CX, _CY, height]
            point = [0.40*vertices[0][i] + 0.25*vertices[1][i] + 0.35*apex[i] for i in range(3)]
            volume = area * height / 3
            notes.append("正三棱锥：A在侧面内部，过A作锥顶连线或面内平行线求其它投影。教材图4-2、4-4（p117–118）。")
        return _finish(cq, shape, {"A": point}, _z_axis(height),
                       {"kind": key, "base_center": [_CX, _CY, 0], "base_vertices": vertices,
                        "circumradius": radius, "height": height}, notes, volume=volume)
    if key in ("cylinder", "cone"):
        radius, height = (20.0, 45.0) if key == "cylinder" else (22.0, 48.0)
        z, angle = (28.0, -math.pi/3) if key == "cylinder" else (20.0, -math.pi/4)
        local_radius = radius if key == "cylinder" else radius * (1 - z/height)
        point = [_CX + local_radius*math.cos(angle), _CY + local_radius*math.sin(angle), z]
        if key == "cylinder":
            shape = cq.Solid.makeCylinder(radius, height, (_CX, _CY, 0))
            notes.append("柱面在俯视积聚成圆；侧面转向轮廓并非实体棱。教材图4-8、4-9（p121）。")
        else:
            shape = cq.Solid.makeCone(radius, 0, height, (_CX, _CY, 0))
            notes.append("圆锥面无积聚投影；A的纬圆半径随高度改变，也可用过锥顶的素线求点。教材图4-10、4-11（p122–123）。")
        residual = abs(math.hypot(point[0] - _CX, point[1] - _CY) - local_radius)
        return _finish(cq, shape, {"A": point}, _z_axis(height),
                       {"kind": key, "base_center": [_CX, _CY, 0], "radius": radius, "height": height}, notes,
                       extra_checks=[_small_residual("analytic_surface_residual_mm", residual)],
                       volume=math.pi * radius**2 * height / (1 if key == "cylinder" else 3))
    radius, cz = 25.0, 27.0
    # makeSphere's default angular interval can create a hemisphere. State
    # both latitude limits explicitly, and verify the full sphere's volume.
    shape = cq.Solid.makeSphere(radius, (_CX, _CY, cz), angleDegrees1=-90, angleDegrees2=90)
    point = [_CX + 15, _CY - 12, cz + 16]
    notes.append("球面A满足15²+12²+16²=25²；用过A的纬圆求投影，各视向轮廓来自不同大圆。教材图4-12（p123）。")
    return _finish(cq, shape, {"A": point}, _sphere_axes(radius, cz),
                   {"kind": key, "center": [_CX, _CY, cz], "radius": radius}, notes,
                   extra_checks=[_small_residual("analytic_surface_residual_mm", abs(math.dist(point, [_CX, _CY, cz]) - radius))],
                   volume=4 * math.pi * radius**3 / 3)


def _cut_case(cq, key: str) -> dict:
    notes = ["尺寸为教学自拟值；保留下方材料。点均属于有限实体的实际截交边，不连接已删除的旧轮廓。"]
    if key == "cut_prism":
        radius, height, cut_height, ax, ay = 24.0, 46.0, 24.0, 0.35, 0.20
        vertices = _polygon(radius, 5)
        source = _prism(cq, vertices, height)
        shape, plane = _clip_below(cq, source, cut_height, ax, ay)
        samples = [[x, y, cut_height + ax*(x-_CX) + ay*(y-_CY)] for x, y, _ in vertices]
        points, groups = _point_groups([samples])
        source_residual = max(_polygon_boundary_distance(p, vertices) for p in points.values())
        volume = 5 * radius**2 * math.sin(2*math.pi/5) / 2 * cut_height
        parameters = {"base_vertices": vertices, "circumradius": radius, "height": height}
        notes.append("截平面穿过五条侧棱，截线按相邻棱面连接成五边形。教材图4-17（p129–130）的方法，截面位置自拟。")
    elif key in ("cut_cylinder", "cut_cone"):
        radius, height, cut_height, ax = (22.0, 50.0, 26.0, 0.55) if key == "cut_cylinder" else (24.0, 52.0, 26.0, 0.35)
        source = (cq.Solid.makeCylinder(radius, height, (_CX, _CY, 0)) if key == "cut_cylinder"
                  else cq.Solid.makeCone(radius, 0, height, (_CX, _CY, 0)))
        shape, plane = _clip_below(cq, source, cut_height, ax)
        samples = []
        for angle in _circle_angles():
            if key == "cut_cylinder":
                z = cut_height + ax * radius * math.cos(angle)
                local_radius = radius
            else:
                z = (cut_height + ax * radius * math.cos(angle)) / (1 + ax * radius/height * math.cos(angle))
                local_radius = radius * (1 - z/height)
            samples.append([_CX + local_radius*math.cos(angle), _CY + local_radius*math.sin(angle), z])
        points, groups = _point_groups([samples])
        source_residual = max(abs(math.hypot(p[0]-_CX, p[1]-_CY) - (radius if key == "cut_cylinder" else radius*(1-p[2]/height))) for p in points.values())
        parameters = {"base_center": [_CX, _CY, 0], "radius": radius, "height": height}
        if key == "cut_cylinder":
            volume = math.pi * radius**2 * cut_height
            notes.append("截平面斜交柱轴且未到端面，空间截线为完整椭圆；俯视仍落在柱面积聚圆上。教材表4-1（p136–137）。")
        else:
            k = radius / height
            removed = math.pi * k*k * (height-cut_height)**3 / (3 * (1-(ax*k)**2)**1.5)
            volume = math.pi * radius**2 * height / 3 - removed
            notes.append("截平面与锥轴夹角大于素线与轴夹角，且不切到底面；得到完整椭圆截线。教材表4-2、图4-27（p141–143）。")
    else:
        radius, cz, cut_height, ax = 25.0, 27.0, 32.0, -0.60
        source = cq.Solid.makeSphere(radius, (_CX, _CY, cz), angleDegrees1=-90, angleDegrees2=90)
        shape, plane = _clip_below(cq, source, cut_height, ax)
        normal = plane["normal"]
        center = [_CX, _CY, cz]
        distance = plane["offset"] - sum(a*b for a, b in zip(normal, center))
        circle_center = [c + distance*n for c, n in zip(center, normal)]
        circle_radius = math.sqrt(radius**2 - distance**2)
        scale = math.sqrt(1 + ax*ax)
        u, v = [1/scale, 0, ax/scale], [0, 1, 0]
        samples = [[circle_center[i] + circle_radius*(u[i]*math.cos(a) + v[i]*math.sin(a)) for i in range(3)] for a in _circle_angles()]
        points, groups = _point_groups([samples])
        source_residual = max(abs(math.dist(p, center) - radius) for p in points.values())
        height = cz + radius
        cap_height = radius - distance
        volume = 4*math.pi*radius**3/3 - math.pi*cap_height**2*(radius-cap_height/3)
        parameters = {"center": center, "radius": radius, "section_circle_center": circle_center,
                      "section_circle_radius": circle_radius}
        notes.append("球截线真形为圆，斜投影为椭圆；应按截线与球轮廓的切点删除原轮廓相应部分。教材图4-30（p145–146）。")
    checks = [
        _small_residual("section_plane_residual_mm", _plane_residual(points, plane)),
        _small_residual("source_surface_residual_mm", source_residual),
        _small_residual("finite_source_height_violation_mm", _range_violation((p[2] for p in points.values()), 0, height)),
    ]
    parameters = {"kind": key, **parameters, "cut_plane": plane, "point_groups": groups}
    axes = _sphere_axes(radius, cz) if key == "cut_sphere" else _z_axis(cut_height)
    return _finish(cq, shape, points, axes, parameters, notes, extra_checks=checks, edge_points=True, volume=volume)


def _two_cylinders(cq, key: str) -> dict:
    equal = key == "cross_cylinders"
    large_radius, small_radius = (16.0, 16.0) if equal else (20.0, 12.0)
    main_z, small_x, small_y = (30.0, -35.0, -35.0) if equal else (28.0, -32.0, -29.0)
    offset = small_y - _CY
    main = cq.Solid.makeCylinder(large_radius, 60, (-65, _CY, main_z), (1, 0, 0))
    upright = cq.Solid.makeCylinder(small_radius, 62, (small_x, small_y, 2), (0, 0, 1))
    shape = main.fuse(upright).clean()
    if equal:
        # The two full spatial ellipses meet at their y-extreme points.
        # Keeping two groups avoids incorrectly treating their crossing as
        # one generic smooth loop in a teaching animation.
        groups_xyz = [
            [[small_x + small_radius*math.cos(a), small_y + small_radius*math.sin(a),
              main_z + sign*small_radius*math.cos(a)] for a in _circle_angles()]
            for sign in (1, -1)
        ]
        overlap = 16 * large_radius**3 / 3
        notes = ["等径、轴线相交且正交的两个完整圆柱作真实并集；尺寸为教学自拟值。",
                 "相贯线为两个平面椭圆，正视积聚为两条相交直线；空间交线不是直线。教材图4-45（p163）的特殊情形。"]
    else:
        # 30-degree samples include sin(a)=-1/2: y equals the large axis,
        # producing the true highest/lowest intersection points z=48/8.
        groups_xyz = [
            [[small_x + small_radius*math.cos(a), small_y + small_radius*math.sin(a),
              main_z + sign*math.sqrt(large_radius**2 - (offset + small_radius*math.sin(a))**2)]
             for a in _circle_angles(12)] for sign in (1, -1)
        ]
        overlap = 4*small_radius**2 * _simpson(
            lambda a: math.cos(a)**2 * math.sqrt(large_radius**2-(offset+small_radius*math.sin(a))**2),
            -math.pi/2, math.pi/2,
        )
        notes = ["半径20与12的两柱轴线正交但不相交，最短距离6；此偏置变式为教学自拟。",
                 "两条空间闭曲线须分别取点；它们不具有等径相交例的直线投影，也不能照搬前后对称。方法关联教材图4-36（p153–154）。"]
    points, paths = _point_groups(groups_xyz)
    checks = [
        _small_residual("horizontal_cylinder_residual_mm", max(abs(math.hypot(p[1]-_CY, p[2]-main_z)-large_radius) for p in points.values())),
        _small_residual("vertical_cylinder_residual_mm", max(abs(math.hypot(p[0]-small_x, p[1]-small_y)-small_radius) for p in points.values())),
        _small_residual("finite_cylinder_domain_violation_mm", max(
            _range_violation((p[0] for p in points.values()), -65, -5),
            _range_violation((p[2] for p in points.values()), 2, 64))),
    ]
    volume = math.pi*large_radius**2*60 + math.pi*small_radius**2*62 - overlap
    parameters = {"kind": key, "axis_offset": abs(offset), "point_groups": paths,
                  "horizontal_cylinder": {"origin": [-65, _CY, main_z], "axis": [1, 0, 0], "radius": large_radius, "length": 60},
                  "vertical_cylinder": {"origin": [small_x, small_y, 2], "axis": [0, 0, 1], "radius": small_radius, "length": 62}}
    axes = [[[-68, _CY, main_z], [-2, _CY, main_z]], [[small_x, small_y, -1], [small_x, small_y, 67]]]
    return _finish(cq, shape, points, axes, parameters, notes, extra_checks=checks, edge_points=True, volume=volume)


def _cone_cylinder(cq) -> dict:
    cx, cy, radius, height, pipe_radius, pipe_z = -30.0, -35.0, 25.0, 50.0, 12.0, 15.0
    cone = cq.Solid.makeCone(radius, 0, height, (cx, cy, 0))
    cylinder = cq.Solid.makeCylinder(pipe_radius, 35, (cx-35, cy, pipe_z), (1, 0, 0))
    shape = cone.fuse(cylinder).clean()
    # The cylinder enters only the negative-x half of the cone.  Positive-x
    # roots solve the infinite surfaces but lie beyond this finite cylinder.
    limit_angle = math.acos(7/12)
    angles = sorted(_circle_angles(12) + [limit_angle, 2*math.pi-limit_angle])
    samples = []
    for angle in angles:
        y = cy + pipe_radius*math.sin(angle)
        z = pipe_z + pipe_radius*math.cos(angle)
        local_radius = radius*(1-z/height)
        x = cx - math.sqrt(local_radius**2-(y-cy)**2)
        samples.append([x, y, z])
    points, groups = _point_groups([samples])
    checks = [
        _small_residual("cone_surface_residual_mm", max(abs(math.hypot(p[0]-cx, p[1]-cy)-radius*(1-p[2]/height)) for p in points.values())),
        _small_residual("cylinder_surface_residual_mm", max(abs(math.hypot(p[1]-cy, p[2]-pipe_z)-pipe_radius) for p in points.values())),
        _small_residual("finite_surface_domain_violation_mm", max(
            _range_violation((p[0] for p in points.values()), cx-35, cx),
            _range_violation((p[2] for p in points.values()), 0, height))),
    ]

    def overlap_slice(angle: float) -> float:
        z = pipe_z + pipe_radius*math.sin(angle)
        half_width = pipe_radius*math.cos(angle)
        cone_radius = radius*(1-z/height)
        # Integral of sqrt(cone_radius²-y²) over the cylinder's y-chord.
        chord_integral = half_width*math.sqrt(max(0.0, cone_radius**2-half_width**2)) + cone_radius**2*math.asin(half_width/cone_radius)
        return chord_integral * pipe_radius*math.cos(angle)

    overlap = _simpson(overlap_slice, -math.pi/2, math.pi/2)
    volume = math.pi*radius**2*height/3 + math.pi*pipe_radius**2*35 - overlap
    parameters = {"kind": "cone_cylinder_union", "point_groups": groups,
                  "cone": {"base_center": [cx, cy, 0], "radius": radius, "height": height},
                  "cylinder": {"origin": [cx-35, cy, pipe_z], "axis": [1, 0, 0], "radius": pipe_radius, "length": 35},
                  "source": "机械制图第7版，p174–175，表4-3"}
    notes = ["采用教材表4-3尺寸：圆锥底半径25、高50，圆柱半径12、长35、柱轴上移15。",
             "把教材UCS操作改写为统一世界坐标：锥轴z；柱沿x，从锥轴左侧35处延伸到锥轴；整体平移到锥底中心(-30,-35,0)。",
             "选水平辅助平面可同时得到柱素线与锥纬圆；点需同时满足两曲面方程和有限柱长度，另一侧正根已排除。教材图4-39、4-41（p156–159）。"]
    axes = _z_axis(height, cx, cy) + [[[cx-38, cy, pipe_z], [cx+3, cy, pipe_z]]]
    return _finish(cq, shape, points, axes, parameters, notes, extra_checks=checks, edge_points=True, volume=volume)


def build_solid_case(key: str) -> dict:
    """Build and verify one teaching solid and its real construction points.

    ``parameters['point_groups']`` preserves closed-curve membership and order
    for cut/intersection cases.  A point can belong to both crossing ellipses.
    Checks include actual kernel validity, shells, count, volume, point-to-face
    and (for intersections) point-to-edge distances, plus analytic residuals.
    Basic pyramid/cone/sphere/cylinder cases also return ``teaching_auxiliary``
    with finite surface lines and named points. Methods are ``face_line``,
    ``generatrix`` and ``latitude_circle``; every line has a Chinese explanation.
    The original shape and main ``points`` remain unchanged. Auxiliary circles
    use 96 angular divisions plus A if necessary, with exact sampled incidence.
    Unsupported keys raise ValueError; unavailable CadQuery raises RuntimeError.
    """
    if not isinstance(key, str) or key not in CASE_KEYS:
        raise ValueError(f"Unknown solid case {key!r}; choose one of {', '.join(CASE_KEYS)}")
    try:
        import cadquery as cq
    except ImportError as error:
        raise RuntimeError("CadQuery and its OCP backend are required to build solid cases.") from error
    if key in ("prism", "pyramid", "cylinder", "cone", "sphere"):
        return _basic_case(cq, key)
    if key.startswith("cut_"):
        return _cut_case(cq, key)
    if key in ("cross_cylinders", "offset_cylinders"):
        return _two_cylinders(cq, key)
    return _cone_cylinder(cq)
