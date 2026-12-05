"""Exact source geometry for the 24 non-solid chapter-three lesson recipes.

World axes remain x right, y back, z up. No axis conversion, camera change,
fake thickness, CAD solid, or HTML is produced here. The caller projects the
same source points, adds face boundary lines, determines visibility, and builds
the lesson timeline. Auxiliary geometry uses v2 role='construction'.

All examples are independently parameterized teaching geometry. Check records
are computed from the returned geometry. A circle face is an explicitly stated
polygonal display approximation of analytically sampled points on one circle.
"""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE

from copy import deepcopy
from math import acos, atan2, cos, degrees, hypot, isclose, pi, sin, sqrt

from projection_geometry import project_point
from projection_foundations import (
    classify_line, classify_plane, line_plane_intersection, line_relation,
    orthogonal_project,
)


def _add(a, b):
    return [x + y for x, y in zip(a, b)]


def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


def _scale(a, factor):
    return [factor * x for x in a]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0]]


def _unit(a):
    return _scale(a, 1 / hypot(*a))


def _distance(a, b):
    return hypot(*_sub(a, b))


def _centroid(points):
    return [sum(point[i] for point in points) / len(points) for i in range(3)]


def _angle(a, b):
    return degrees(acos(max(-1, min(1, _dot(_unit(a), _unit(b))))))


def _close(measured, expected):
    if isinstance(expected, (list, tuple)):
        return (isinstance(measured, (list, tuple)) and len(measured) == len(expected)
                and all(_close(a, b) for a, b in zip(measured, expected)))
    if isinstance(expected, bool) or isinstance(expected, str):
        return measured == expected
    return isclose(measured, expected, rel_tol=1e-9, abs_tol=1e-8)


def _check(name, measured, expected):
    return {"name": name, "passed": bool(_close(measured, expected)),
            "measured": measured, "expected": expected}


def _line(identifier, points, role="object"):
    return {"id": identifier, "points": [list(point) for point in points], "role": role}


def _face(identifier, points, role="object"):
    item = {"id": identifier, "points": [list(point) for point in points], "role": role}
    if role == "construction":
        item.update(color="#4B91D1", opacity=0.14)
    return item


def _aux_point(identifier, at, label=None):
    return {"id": identifier, "at": list(at), "label": label or identifier,
            "role": "construction", "size_px": 5}


def _aux(points=None, lines=None, faces=None):
    return {"points": points or [], "lines": lines or [], "faces": faces or []}


def _case(points, lines=None, faces=None, auxiliary=None, checks=None,
          notes=None, parameters=None):
    return {"points": {name: list(point) for name, point in points.items()},
            "lines": lines or [], "faces": faces or [],
            "auxiliary": auxiliary or _aux(), "checks": checks or [],
            "notes": notes or [], "parameters": parameters or {}}


def _named_lines(points, names):
    return [_line(name, [points[name[0]], points[name[1]]]) for name in names]


def _area3d(vertices):
    anchor = vertices[0]
    return sum(hypot(*_cross(_sub(vertices[i], anchor), _sub(vertices[i + 1], anchor)))
               / 2 for i in range(1, len(vertices) - 1))


def _area2d(vertices):
    return abs(sum(vertices[i][0] * vertices[(i + 1) % len(vertices)][1]
                   - vertices[i][1] * vertices[(i + 1) % len(vertices)][0]
                   for i in range(len(vertices)))) / 2


def _inside(point, vertices):
    normal = classify_plane(vertices)["normal"]
    if abs(_dot(_sub(point, vertices[0]), normal)) > 1e-8:
        return False
    return all(_dot(_cross(_sub(vertices[(i + 1) % len(vertices)], vertices[i]),
                           _sub(point, vertices[i])), normal) >= -1e-8
               for i in range(len(vertices)))


def _projection_method():
    points = {"A": [-38, -48, 30], "B": [-38, -16, 30]}
    foot = [-38, -5, 30]
    reference = [[-55, -5, 10], [-20, -5, 10], [-20, -5, 50], [-55, -5, 50]]
    auxiliary = _aux(
        [_aux_point("projection_foot", foot, "a′=b′")],
        [_line("projector", [[-38, -54, 30], foot], "construction")],
        [_face("reference_V", reference, "construction")])
    return _case(points, auxiliary=auxiliary, checks=[
        _check("正面投影重合", _distance(project_point(points["A"], "front"),
                                        project_point(points["B"], "front")), 0),
        _check("两个空间点仍分离", _distance(points["A"], points["B"]), 32),
        _check("同一参考面垂足", orthogonal_project(points["A"], foot, [0, 1, 0]), foot)],
        notes=["蓝色参考面为 y=-5，与 V 平行；它仅用于展示共同投射线，不改变主视图的原点或视向。"],
        parameters={"reference_plane_y": -5, "view_direction": [0, 1, 0]})


def _point_three_views():
    points = {"A": [-27, -34, 39]}
    expected = {"front": [-27, -39], "top": [-27, 34], "left": [34, -39]}
    return _case(points, checks=[_check(f"{view} 的原点零、比例一投影",
                                        project_point(points["A"], view), wanted)
                                for view, wanted in expected.items()],
                 notes=["校验数值使用页面原点零、比例一；课程排版可平移、同比例放大，但不改空间点。"],
                 parameters={"world_point": points["A"]})


def _relative_points():
    points = {"A": [-43, -18, 43], "B": [-18, -45, 16]}
    return _case(points, checks=[_check("B 相对 A 的有向坐标差",
                                        _sub(points["B"], points["A"]), [25, -27, -27])],
                 notes=["B 在 A 右方25、前方27、下方27；现世界坐标 y 越小越靠前。"],
                 parameters={"relative_order": "B right/front/below A"})


def _coincident_points():
    points = {"A": [-32, -46, 35], "B": [-32, -17, 35]}
    return _case(points, auxiliary=_aux(lines=[_line("depth_separation", points.values(), "construction")]),
                 checks=[_check("正面重影", project_point(points["A"], "front"),
                                project_point(points["B"], "front")),
                         _check("A 在前", points["A"][1] < points["B"][1], True),
                         _check("深度差", points["B"][1] - points["A"][1], 29)],
                 notes=["只在共同的正面投射线上判前后；本例 A 的 y 较小。"],
                 parameters={"front_visible_point": "A", "front_hidden_point": "B"})


def _general_line(ratio=False):
    points = {"A": [-50, -40, 5], "B": [-38, -24, 53]}
    direction = _sub(points["B"], points["A"])
    data = classify_line(points["A"], points["B"])
    checks = [_check("三个空间分量", direction, [12, 16, 48]),
              _check("真长", data["length"], 52),
              _check("俯投影长", data["projections"]["top"]["length"], 20),
              _check("两端高差", abs(direction[2]), 48)]
    parameters = {"displacement": direction, "true_length": 52}
    if ratio:
        points["C"] = _add(points["A"], _scale(direction, 0.6))
        for view in ("front", "top", "left"):
            a, b, c = [project_point(points[name], view) for name in "ABC"]
            vector = _sub(b, a)
            checks.append(_check(f"{view} 内分参数", _dot(_sub(c, a), vector) / _dot(vector, vector), 0.6))
        checks.append(_check("AC 与 CB 长度比", _distance(points["A"], points["C"])
                             / _distance(points["C"], points["B"]), 1.5))
        parameters.update(division_parameter=0.6, division_ratio=[3, 2])
    return _case(points, _named_lines(points, ["AB"]), checks=checks,
                 notes=["这条一般位置直线的三投影都缩短；真倾角由空间分量计算。"],
                 parameters=parameters)


def _special_lines(perpendicular=False):
    if perpendicular:
        points = {"A": [-52, -48, 10], "B": [-52, -48, 42],
                  "C": [-33, -50, 23], "D": [-33, -15, 23],
                  "E": [-52, -10, 48], "F": [-14, -10, 48]}
        selected = "point"
    else:
        points = {"A": [-56, -50, 12], "B": [-36, -37, 12],
                  "C": [-30, -49, 22], "D": [-10, -49, 45],
                  "E": [-45, -23, 32], "F": [-45, -8, 52]}
        selected = "true_length"
    mapping = {"AB": "top", "CD": "front", "EF": "left"}
    checks = [_check(f"{names} 的 {view} 投影",
                     classify_line(points[names[0]], points[names[1]])["projections"][view]["kind"], selected)
              for names, view in mapping.items()]
    return _case(points, _named_lines(points, mapping), checks=checks,
                 parameters={"named_views": mapping, "selected_projection_kind": selected})


def _parallel_pair():
    points = {"A": [-53, -48, 10], "B": [-23, -24, 34],
              "C": [-55, -38, 25], "D": [-25, -14, 49]}
    result = line_relation(*(points[name] for name in "ABCD"))
    return _case(points, _named_lines(points, ["AB", "CD"]), checks=[
        _check("两支撑线关系", result["kind"], "parallel"),
        _check("方向向量相同", _sub(points["B"], points["A"]), _sub(points["D"], points["C"]))],
        parameters={"direction": _sub(points["B"], points["A"])})


def _intersecting_pair():
    points = {"A": [-50, -42, 13], "B": [-14, -18, 45],
              "C": [-46, -18, 39], "D": [-18, -42, 19], "K": [-32, -30, 29]}
    result = line_relation(*(points[name] for name in "ABCD"))
    return _case(points, _named_lines(points, ["AB", "CD"]), checks=[
        _check("空间关系", result["kind"], "intersecting"),
        _check("唯一公共点", result["point"], points["K"]),
        _check("两个有限线段参数", result["parameters"], [0.5, 0.5])],
        parameters={"intersection": "K"})


def _skew_pair():
    points = {"A": [-52, -45, 12], "B": [-12, -45, 52],
              "C": [-52, -17, 52], "D": [-12, -17, 12],
              "E": [-32, -45, 32], "F": [-32, -17, 32]}
    result = line_relation(*(points[name] for name in "ABCD"))
    triple = _dot(_sub(points["C"], points["A"]),
                  _cross(_sub(points["B"], points["A"]), _sub(points["D"], points["C"])))
    return _case(points, _named_lines(points, ["AB", "CD"]),
        auxiliary=_aux(lines=[_line("separate_depths", [points["E"], points["F"]], "construction")]),
        checks=[_check("空间关系", result["kind"], "skew"),
                _check("正投影交点重合", project_point(points["E"], "front"), project_point(points["F"], "front")),
                _check("交会位置的深度差", points["F"][1] - points["E"][1], 28),
                _check("非零混合积", triple, 89600)],
        notes=["E 与 F 分别属于不同空间直线，仅正投影重合；不把它们合称公共点 K。"],
        parameters={"projected_crossing_points": ["E", "F"]})


def _right_angle():
    points = {"A": [-53, -49, 12], "B": [-36, -49, 12], "C": [-53, -33, 29],
              "D": [-29, -24, 28], "E": [-11, -24, 46], "F": [-29, -7, 45]}
    ab, ac = _sub(points["B"], points["A"]), _sub(points["C"], points["A"])
    de, df = _sub(points["E"], points["D"]), _sub(points["F"], points["D"])
    return _case(points, _named_lines(points, ["AB", "AC", "DE", "DF"]), checks=[
        _check("AB 平行 H", ab[2], 0), _check("第一组空间角", _angle(ab, ac), 90),
        _check("第一组俯投影角", _angle(ab[:2], ac[:2]), 90),
        _check("反例的俯投影角", _angle(de[:2], df[:2]), 90),
        _check("反例的真实空间角", _angle(de, df), 60)],
        notes=["反例两条线都带非零高度分量，俯投影的直角不对应空间直角。"],
        parameters={"true_angle_degrees": 90, "counterexample_angle_degrees": 60})


def _general_plane(definition=False):
    if definition:
        points = {"A": [-53, -44, 12], "B": [-16, -39, 21], "C": [-39, -12, 48]}
    else:
        points = {"A": [-52, -47, 10], "B": [-16, -47, 40], "C": [-52, -17, 52]}
    vertices = [points[name] for name in "ABC"]
    points["M"] = _centroid(vertices)
    data = classify_plane(vertices)
    area = _area3d(vertices)
    checks = [_check("M 为面内点", _dot(_sub(points["M"], vertices[0]), data["normal"]), 0),
              _check("M 是三顶点的平均", points["M"], _centroid(vertices))]
    for view, axis in (("front", 1), ("top", 2), ("left", 0)):
        checks.append(_check(f"{view} 为变形投影", data["projections"][view]["kind"], "distorted"))
        projected = [project_point(point, view) for point in vertices]
        checks.append(_check(f"{view} 面积余弦关系", _area2d(projected), area * abs(data["normal"][axis])))
    medians = []
    if definition:
        for i, name in enumerate("ABC"):
            midpoint = _scale(_add(vertices[(i + 1) % 3], vertices[(i + 2) % 3]), 0.5)
            medians.append(_line(f"median_{name}", [vertices[i], midpoint], "construction"))
    return _case(points, faces=[_face("plane_ABC", vertices)],
                 auxiliary=_aux(lines=medians), checks=checks,
                 notes=["三角形是零厚度面；M 使用同一个三维重心生成全部投影。"],
                 parameters={"unit_normal": list(data["normal"]), "true_area": area})


def _special_planes(perpendicular=False):
    if perpendicular:
        coordinates = [[-56, -54, 8], [-42, -42, 8], [-42, -42, 26], [-56, -54, 26],
                       [-33, -52, 27], [-17, -52, 39], [-17, -35, 39], [-33, -35, 27],
                       [-50, -26, 34], [-50, -12, 46], [-31, -12, 46], [-31, -26, 34]]
        selected = "edge_on"
    else:
        coordinates = [[-56, -54, 10], [-38, -54, 10], [-38, -38, 10], [-56, -38, 10],
                       [-30, -51, 24], [-10, -51, 24], [-10, -51, 46], [-30, -51, 46],
                       [-48, -28, 32], [-48, -8, 32], [-48, -8, 54], [-48, -28, 54]]
        selected = "true_shape"
    points = dict(zip("ABCDEFGHIJKL", coordinates))
    faces, checks = [], []
    for names, plane, view in (("ABCD", "H", "top"), ("EFGH", "V", "front"), ("IJKL", "W", "left")):
        vertices = [points[name] for name in names]
        faces.append(_face(f"plane_{plane}", vertices))
        data = classify_plane(vertices)
        checks.append(_check(f"{names} 的 {view} 投影", data["projections"][view]["kind"], selected))
        checks.append(_check(f"{names} 的指定特殊投影唯一",
                             sum(item["kind"] == selected for item in data["projections"].values()), 1))
    return _case(points, faces=faces, checks=checks,
                 notes=["三块面分别摆放，既非同一平面，也不人为增加厚度。"],
                 parameters={"face_order": ["H", "V", "W"], "selected_projection_kind": selected})


def _circle_projection():
    center, radius, count = [-32, -32, 31], 18, 96
    u, v = [1 / sqrt(2), -1 / sqrt(2), 0], [1 / sqrt(6), 1 / sqrt(6), -2 / sqrt(6)]
    normal = _unit(_cross(u, v))
    def at(angle):
        return _add(center, _add(_scale(u, radius * cos(angle)), _scale(v, radius * sin(angle))))
    samples = [at(2 * pi * i / count) for i in range(count)]
    points = {"O": center, "A": at(0), "B": at(pi / 2), "C": at(pi), "D": at(3 * pi / 2)}
    # For the left projection (-y,z), the projected basis Gram matrix has
    # principal parameter phases -pi/3 and pi/6. These are real circle points,
    # not axis endpoints invented in the drawing after projection.
    points.update(E=at(-pi / 3), F=at(2 * pi / 3),
                  G=at(pi / 6), H=at(7 * pi / 6))
    checks = [_check("全部采样点的圆半径残差", max(abs(_distance(point, center) - radius) for point in samples), 0),
              _check("全部采样点的圆面残差", max(abs(_dot(_sub(point, center), normal)) for point in samples), 0),
              _check("两条特殊直径", [_distance(points["A"], points["C"]), _distance(points["B"], points["D"])], [36, 36])]
    left_axes = [_sub(project_point(points[b], "left"), project_point(points[a], "left"))
                 for a, b in (("E", "F"), ("G", "H"))]
    checks.extend([
        _check("左视长轴端点投影距离", hypot(*left_axes[0]), 2 * radius),
        _check("左视短轴端点投影距离", hypot(*left_axes[1]), 2 * radius / sqrt(3)),
        _check("左视长短轴正交", _dot(*left_axes), 0),
        _check("左视轴端点均在真实圆上", max(abs(_distance(points[name], center) - radius) for name in "EFGH"), 0),
        _check("左视轴端点均在真实圆面上", max(abs(_dot(_sub(points[name], center), normal)) for name in "EFGH"), 0),
    ])
    for view, axis in (("front", 1), ("top", 2), ("left", 0)):
        up, vp = project_point(u, view), project_point(v, view)
        aa, bb, ab = _dot(up, up), _dot(vp, vp), _dot(up, vp)
        discriminant = sqrt((aa - bb) ** 2 + 4 * ab ** 2)
        major = radius * sqrt((aa + bb + discriminant) / 2)
        minor = radius * sqrt(max(0, (aa + bb - discriminant) / 2))
        checks.extend([_check(f"{view} 半长轴", major, radius),
                       _check(f"{view} 半短轴", minor, radius * abs(normal[axis]))])
    return _case(points, faces=[_face("circle_disk", samples)],
                 auxiliary=_aux(lines=[_line("diameter_AC", [points["A"], points["C"]], "construction"),
                                       _line("diameter_BD", [points["B"], points["D"]], "construction"),
                                       _line("left_major_axis_EF", [points["E"], points["F"]], "construction"),
                                       _line("left_minor_axis_GH", [points["G"], points["H"]], "construction")]),
                 checks=checks,
                 notes=["圆盘用96边凸多边形近似显示；每个边界点都由同一个解析圆方程采样。",
                        "本例圆面为一般位置，三正投影都是椭圆；真圆和线段是改变圆面姿态后的特殊情形。",
                        "A、C 是水平直径两端，其俯投影为 H 椭圆长轴；B、D 对应 H 椭圆短轴。",
                        "E、F 是左视椭圆长轴对应的真实圆周点；G、H 对应左视椭圆短轴。两组不能混用。"],
                 parameters={"center": center, "radius": radius, "unit_normal": normal,
                             "basis_u": u, "basis_v": v, "sample_count": count,
                             "axis_points_by_view": {"top": {"major": ["A", "C"], "minor": ["B", "D"]},
                                                     "left": {"major": ["E", "F"], "minor": ["G", "H"]}},
                             "display_approximation": "inscribed_convex_96_gon"})


def _vertical_face(offset=-65):
    if offset == -70:
        return [[-55, -15, 10], [-20, -50, 10], [-20, -50, 50], [-55, -15, 50]]
    return [[-50, -15, 10], [-20, -45, 10], [-20, -45, 50], [-50, -15, 50]]


def _line_plane_parallel():
    vertices = _vertical_face()
    points = {"A": [-44, -21, 20], "B": [-28, -37, 40],
              "C": [-39, -16, 20], "D": [-23, -32, 40]}
    points.update(dict(zip("PQRS", vertices)))
    normal = classify_plane(vertices)["normal"]
    checks = []
    for names, expected in (("AB", "contained"), ("CD", "parallel")):
        a, b = points[names[0]], points[names[1]]
        result = line_plane_intersection(a, _sub(b, a), vertices[0], normal)
        checks.append(_check(f"{names} 与支撑平面的关系", result["kind"], expected))
    checks.extend([_check("AB 两端在有限面片内", all(_inside(points[name], vertices) for name in "AB"), True),
                   _check("分离直线到平面的距离", abs(_dot(_sub(points["C"], vertices[0]), normal)), sqrt(50))])
    return _case(points, _named_lines(points, ["AB", "CD"]), [_face("support_plane", vertices)],
                 checks=checks, parameters={"plane_equation": "x+y=-65", "normal": [1, 1, 0]})


def _line_plane_intersection():
    vertices = _vertical_face()
    points = {"A": [-50, -40, 15], "B": [-20, -20, 45]}
    points.update(dict(zip("PQRS", vertices)))
    result = line_plane_intersection(points["A"], _sub(points["B"], points["A"]), vertices[0], [1, 1, 0])
    points["K"] = list(result["point"])
    case = _case(points, _named_lines(points, ["AB"]), [_face("support_plane", vertices)], checks=[
        _check("唯一线面交点", result["kind"], "intersecting"),
        _check("线段交点参数", result["parameter"], 0.5),
        _check("交点坐标", points["K"], [-35, -30, 30]),
        _check("K 在有限面片内", _inside(points["K"], vertices), True),
        _check("铅垂面的俯投影积聚", classify_plane(vertices)["projections"]["top"]["kind"], "edge_on")],
        parameters={"plane_equation": "x+y=-65", "intersection_parameter": result["parameter"]})
    case["derived_points"] = {
        "K": {"first_view": "top", "sources": ["A", "B", "P", "Q"],
              "description": "在 H 图中，用直线 ab 与铅垂面 PQRS 的积聚线 pq 求交点 k；再按同 x 投影到 V 图的 a′b′ 上。"}
    }
    return case


def _perpendicular_plane_line():
    vertices = _vertical_face(-70)
    points = {"A": [-50, -40, 20], "B": [-30, -20, 20],
              "C": [-50, -40, 32], "D": [-30, -20, 52]}
    points.update(dict(zip("PQRS", vertices)))
    normal = _unit([1, 1, 0])
    ab, cd = _sub(points["B"], points["A"]), _sub(points["D"], points["C"])
    return _case(points, _named_lines(points, ["AB", "CD"]), [_face("support_plane", vertices)], checks=[
        _check("AB 平行 H", ab[2], 0),
        _check("AB 与平面法向平行", hypot(*_cross(_unit(ab), normal)), 0),
        _check("反例保留相同水平分量", cd[:2], ab[:2]),
        _check("反例新增高度分量", cd[2], 20),
        _check("反例与法向不平行", hypot(*_cross(_unit(cd), normal)), 1 / sqrt(3)),
        _check("两组俯投影都垂直积聚线", [_dot(ab[:2], [1, -1]), _dot(cd[:2], [1, -1])], [0, 0])],
        notes=["所谓相同分量明确指 H 面内的水平分量，不是目标铅垂面内的分量。"],
        parameters={"plane_equation": "x+y=-70", "unit_normal": normal,
                    "counterexample_vertical_component": 20})


def _plane_plane_intersection():
    horizontal = [[-55, -50, 30], [-10, -50, 30], [-10, -10, 30], [-55, -10, 30]]
    vertical = [[-45, -20, 10], [-20, -45, 10], [-20, -45, 50], [-45, -20, 50]]
    points = dict(zip("ABCDEFGH", horizontal + vertical))
    points.update(K=[-45, -20, 30], L=[-20, -45, 30])
    normals = [classify_plane(face)["normal"] for face in (horizontal, vertical)]
    direction = _sub(points["L"], points["K"])
    checks = [_check("交线长度", hypot(*direction), 25 * sqrt(2)),
              _check("交线方向同时垂直两法向", [_dot(direction, n) for n in normals], [0, 0])]
    for name in ("K", "L"):
        for index, face in enumerate((horizontal, vertical)):
            checks.append(_check(f"{name} 在面片 {index + 1} 内", _inside(points[name], face), True))
    case = _case(points, _named_lines(points, ["KL"]),
                 [_face("horizontal_face", horizontal), _face("vertical_face", vertical)],
                 checks=checks,
                 notes=["有限交线的两端由竖直面片的两条边限定；它们也位于较大的水平面片内部。"],
                 parameters={"plane_equations": ["z=30", "x+y=-65"], "common_segment": ["K", "L"]})
    case["derived_points"] = {
        "K": {"first_view": "front", "sources": ["A", "B", "E", "H"],
              "description": "在 V 图中，用水平面 ABCD 的积聚线 a′b′ 与边 e′h′ 相交求 k′；再向 H 图传 x，与 EFGH 的积聚线相交求 k。"},
        "L": {"first_view": "front", "sources": ["A", "B", "F", "G"],
              "description": "在 V 图中，用水平面 ABCD 的积聚线 a′b′ 与边 f′g′ 相交求 l′；再向 H 图传 x，与 EFGH 的积聚线相交求 l。"},
    }
    return case


def _change_plane_line():
    points = {"A": [-50, -40, 5], "B": [-38, -24, 53]}
    normal, axis = [0.8, -0.6, 0], [0.6, 0.8, 0]
    anchor = _add(points["A"], _scale(normal, 7))
    projected = {name + "1": list(orthogonal_project(point, anchor, normal)) for name, point in points.items()}
    corners = [_add(anchor, _add(_scale(axis, s), [0, 0, z - anchor[2]]))
               for s, z in ((-4, 5), (24, 5), (24, 58), (-4, 58))]
    rays = [_line(f"projector_{name}", [points[name], projected[name + "1"]], "construction") for name in "AB"]
    rays.append(_line("new_true_length", [projected["A1"], projected["B1"]], "construction"))
    checks = [_check("V1 垂直 H", normal[2], 0),
              _check("AB 平行 V1", _dot(_sub(points["B"], points["A"]), normal), 0),
              _check("新投影真长", _distance(projected["A1"], projected["B1"]), 52)]
    for name in "AB":
        checks.extend([_check(f"{name} 的高度保持", projected[name + "1"][2], points[name][2]),
                       _check(f"{name} 新投影位于 V1", _dot(_sub(projected[name + "1"], anchor), normal), 0),
                       _check(f"{name} 投射线垂直 V1", hypot(*_cross(_sub(projected[name + "1"], points[name]), normal)), 0)])
    return _case(points, _named_lines(points, ["AB"]), auxiliary=_aux(
        [_aux_point(name, point) for name, point in projected.items()], rays,
        [_face("new_plane_V1", corners, "construction")]), checks=checks,
        notes=["原 AB 完全不动；蓝色面是保留 H 后新设的 V1，投射线与新面垂直。",
               "面片只显示 V1 的有限可见区域，不把它的下边界冒称为原 H 面的投影轴。"],
        parameters={"plane_point": anchor, "unit_normal": normal, "axis_direction": axis,
                    "retained_plane": "H", "new_plane": "V1", "true_length": 52})


def _change_plane_shape():
    points = {"A": [-52, -48, 12], "B": [-21, -43, 22], "C": [-43, -19, 46]}
    vertices = [points[name] for name in "ABC"]
    normal = list(classify_plane(vertices)["normal"])
    anchor = _add(_centroid(vertices), _scale(normal, 6))
    projected = {name + "1": list(orthogonal_project(point, anchor, normal)) for name, point in points.items()}
    projected_vertices = [projected[name + "1"] for name in "ABC"]
    center = _centroid(projected_vertices)
    outer = [_add(center, _scale(_sub(point, center), 1.15)) for point in projected_vertices]
    u = _unit(_sub(points["B"], points["A"]))
    v = _unit(_cross(normal, u))
    coordinates = [[_dot(_sub(point, anchor), u), _dot(_sub(point, anchor), v)] for point in projected_vertices]
    checks = []
    for i, first in enumerate("ABC"):
        second = "ABC"[(i + 1) % 3]
        checks.append(_check(f"真形边 {first}{second}", _distance(coordinates[i], coordinates[(i + 1) % 3]),
                             _distance(points[first], points[second])))
        checks.append(_check(f"{first} 投射线垂直新面", hypot(*_cross(_sub(projected[first + "1"], points[first]), normal)), 0))
    checks.append(_check("真形面积", _area2d(coordinates), _area3d(vertices)))
    rays = [_line(f"projector_{name}", [points[name], projected[name + "1"]], "construction") for name in "ABC"]
    rays.append(_line("true_shape_outline", projected_vertices + [projected_vertices[0]], "construction"))
    return _case(points, faces=[_face("plane_ABC", vertices)], auxiliary=_aux(
        [_aux_point(name, point) for name, point in projected.items()], rays,
        [_face("final_parallel_plane", outer, "construction")]), checks=checks,
        notes=["只展示最终与 ABC 平行的新投影面、投射线和真形量度核验。",
               "本例没有演示从原 V/H 体系开始的完整两轮换面，不能把最终面示意称为完整作图步骤。"],
        parameters={"plane_point": anchor, "unit_normal": normal, "basis_u": u, "basis_v": v,
                    "true_area": _area3d(vertices), "construction_scope": "final_parallel_projection_only",
                    "two_step_construction_shown": False})


def _rotation():
    points = {"A": [-50, -44, 10], "B": [-32, -20, 48], "C": [-20, -44, 48]}
    angle = -atan2(24, 18)
    center, radius = [-50, -44, 48], 30
    arc = [_add(center, [radius * cos(-angle * (1 - i / 64)),
                         radius * sin(-angle * (1 - i / 64)), 0]) for i in range(65)]
    vector = _sub(points["B"], points["A"])
    rotated = [cos(angle) * vector[0] - sin(angle) * vector[1],
               sin(angle) * vector[0] + cos(angle) * vector[1], vector[2]]
    checks = [_check("同角刚体旋转后的端点", _add(points["A"], rotated), points["C"]),
              _check("旋转保长", _distance(points["A"], points["C"]), _distance(points["A"], points["B"])),
              _check("转后为正平线", points["C"][1] - points["A"][1], 0),
              _check("圆弧半径残差", max(abs(_distance(point, center) - radius) for point in arc), 0),
              _check("旋转中高度保持", max(abs(point[2] - 48) for point in arc), 0)]
    return _case(points, _named_lines(points, ["AB", "AC"]), auxiliary=_aux(
        [_aux_point("arc_center", center, "O")],
        [_line("rotation_axis", [[-50, -44, 5], [-50, -44, 58]], "construction"),
         _line("rotation_arc", arc, "construction")]), checks=checks,
        notes=["AB 为原线，AC 为同轴同角旋转后的线；A 位于旋转轴上且保持不动。"],
        parameters={"axis_point": points["A"], "axis_direction": [0, 0, 1],
                    "angle_degrees": degrees(angle), "arc_center": center, "arc_radius": radius})


_FACTORIES = {
    "projection-method": _projection_method,
    "point-three-views": _point_three_views,
    "relative-points": _relative_points,
    "coincident-points": _coincident_points,
    "general-line": _general_line,
    "parallel-lines": _special_lines,
    "perpendicular-lines": lambda: _special_lines(True),
    "ratio-point": lambda: _general_line(True),
    "parallel-pair": _parallel_pair,
    "intersecting-pair": _intersecting_pair,
    "skew-pair": _skew_pair,
    "right-angle": _right_angle,
    "plane-definition": lambda: _general_plane(True),
    "parallel-planes": _special_planes,
    "perpendicular-planes": lambda: _special_planes(True),
    "general-plane": _general_plane,
    "circle-projection": _circle_projection,
    "line-plane-parallel": _line_plane_parallel,
    "line-plane-intersection": _line_plane_intersection,
    "perpendicular-plane-line": _perpendicular_plane_line,
    "plane-plane-intersection": _plane_plane_intersection,
    "change-plane-line": _change_plane_line,
    "change-plane-shape": _change_plane_shape,
    "rotation": _rotation,
}


def build_primitive_case(key):
    """Return a fresh geometry/check dictionary for one non-solid recipe key.

    Object points are a name-to-world-coordinate mapping. Object lines/faces
    and all auxiliary primitives already carry v2-compatible ids and roles.
    No action binding is added here. Unknown keys and failed internal geometry
    checks raise ValueError rather than returning a misleading teaching case.
    """
    if not isinstance(key, str) or key not in _FACTORIES:
        raise ValueError(f"unknown primitive recipe: {key!r}")
    case = _FACTORIES[key]()
    failed = [check["name"] for check in case["checks"] if not check["passed"]]
    if failed:
        raise ValueError(f"invalid geometry for {key}: {', '.join(failed)}")
    return deepcopy(case)
