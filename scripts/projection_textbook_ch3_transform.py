"""27 independently modelled source fixtures for textbook figures 3-51–3-70.

Source: 何铭新、钱可强、徐祖茂《机械制图》第7版, printed pp. 100–115.
There are 11 numbered solved examples, 9 unnumbered constructions/concept
demonstrations, and 7 direct-metric illustrations, NOT 27 numbered examples.
All unspecified coordinates are authored test parameters, never measurements
from the scanned page. Literal beta=45 degrees, height=10 mm and CD=20 mm
remain textbook givens.

Public API: transform_cases() -> list[dict], build_transform_case(id) -> dict.
All returned values are fresh JSON-safe data, in world x-right/y-back/z-up.

Stable shared schema:
  points: {name: [x,y,z]}, containing given AND subsequently constructed points.
  given_points / result_points: disjoint lists of names; only given_points are
      initially completely known in 3D. Intermediate helpers may be in neither.
  given_projections: {"V"|"H"|"W": {name: [paper_u,paper_v]}}. This also records
      genuinely partial givens. Standard charts are V=(x,-z), H=(x,-y), W=(-y,-z).
  partial_givens: [{point_name, views:{plane:[u,v]}, description}], optional.
  lines/faces: ordered [{id, points:[xyz,...], point_names:[name,...],
      role:"given"|"construction"|"solution", title, description}]. An arc is
      a sampled true 3D polyline. point_names may be [] for sampled curves.
  segments: [[name,name],...] for actual named geometric segments.
  point_methods: {name:{description,depends_on?:[name,...],after_line?:line_id}}.
  known / solution_steps: list[str]; goal/answer_summary/parameter_note: str.
  checks: [{name,passed,measured,expected,tolerance}], all numerically evaluated.

Transform extensions:
  plane_changes: the FULL PlaneChangeResult.to_dict() for EVERY successive
      change, with change_index=1,2,...; system AND previous_system are retained.
  inverse_transforms: [{point_name,branch_id,from_generation,to_generation,
      retained_2d,new_2d,recovered:{point_3d,retained_2d,replaced_2d},paper_paths}]. This can
      include a newly constructed point absent from the original inputs.
  branches: [{id,accepted,selected,reason,...}] preserving mathematical choices
      and rejected finite-domain/known-side candidates, rather than hiding them.
  rotation: {projection_planes_fixed:true, axis_point,axis_direction,
      angle_degrees,matrix,selected_branch,point_map,branches:[{id,angle_degrees,
      matrix,points:{original_name:rotated_xyz},arcs:[{point_name,center,radius,
      points:[xyz,...]}]}]}. Every point in a branch uses the SAME rigid matrix.
      Original planes stay fixed; this is never a camera change or plane change.

Disclosure / drawing order:
  forward_points: names allowed to be projected forward (not unknown answers).
  solution_in_system: {generation,plane,point_names,description}.
  paper_constructions: [{id,kind:"line"|"polyline"|"circle"|"point",generation,
      plane,points?:[uv,...],at?:uv,center?:uv,radius?:number,point_name?:name,
      role,title,description,paper_only?:bool}]. Cross-chart projectors use
      paper_only=true and MUST NOT be unprojected into one physical plane.
  construction_sequence: ordered events of kind line/face/point (3D record id),
      plane_change (change_index,point_names), paper (paper_constructions id),
      inverse_change (inverse_index, zero-based in inverse_transforms).
  result_lines: ids of solution-role 3D lines to reveal only after construction.

solve_triangle_height_distance is an additional numerical fixture-family helper
for the zero/tangent/two-root and finite-triangle branches of example 3-20.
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
from itertools import combinations

from projection_plane_change import (
    PlaneFrame, change_plane, inverse_change, line_normal_plane, line_parallel_plane,
    plane_edge_on_plane, plane_true_shape_plane, standard_system,
)


CASE_IDS = (
    "ch3_fig_3_51a", "ch3_fig_3_51b", "ch3_fig_3_52",
    "ch3_ex_13", "ch3_ex_14", "ch3_ex_15", "ch3_fig_3_56", "ch3_fig_3_57",
    "ch3_fig_3_58", "ch3_fig_3_59", "ch3_ex_16", "ch3_ex_17", "ch3_fig_3_62",
    *(f"ch3_fig_3_63{letter}" for letter in "abcdefg"),
    "ch3_ex_18", "ch3_ex_19", "ch3_ex_20", "ch3_fig_3_67",
    "ch3_ex_21", "ch3_ex_22", "ch3_ex_23",
)


def _add(a, b):
    return [x + y for x, y in zip(a, b)]


def _sub(a, b):
    return [x - y for x, y in zip(a, b)]


def _mul(s, a):
    return [s * x for x in a]


def _dot(a, b):
    return math.fsum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0]]


def _norm(a):
    return math.hypot(*a)


def _unit(a):
    length = _norm(a)
    if length < 1e-12:
        raise ValueError("zero-length geometric direction")
    return _mul(1 / length, a)


def _angle(a, b):
    return math.degrees(math.acos(max(-1.0, min(1.0, _dot(_unit(a), _unit(b))))))


def _acute_angle(a, b):
    angle = _angle(a, b)
    return min(angle, 180 - angle)


def _area3(a, b, c):
    return _norm(_cross(_sub(b, a), _sub(c, a))) / 2


def _area2(a, b, c):
    d, e = _sub(b, a), _sub(c, a)
    return abs(d[0] * e[1] - d[1] * e[0]) / 2


def _normal(a, b, c):
    return _unit(_cross(_sub(b, a), _sub(c, a)))


def _barycentric(p, a, b, c):
    v, w, q = _sub(b, a), _sub(c, a), _sub(p, a)
    vv, vw, ww = _dot(v, v), _dot(v, w), _dot(w, w)
    determinant = vv * ww - vw * vw
    if determinant <= 1e-12 * max(1.0, vv * ww):
        raise ValueError("triangle is degenerate")
    beta = (_dot(q, v) * ww - _dot(q, w) * vw) / determinant
    gamma = (_dot(q, w) * vv - _dot(q, v) * vw) / determinant
    return [1 - beta - gamma, beta, gamma]


def _flatten(value):
    if isinstance(value, (tuple, list)):
        return [item for part in value for item in _flatten(part)]
    return [float(value)]


def _check(case, name, measured, expected, tolerance=1e-7):
    if isinstance(expected, bool):
        passed = isinstance(measured, bool) and measured == expected
    else:
        actual, desired = _flatten(measured), _flatten(expected)
        passed = (len(actual) == len(desired)
                  and all(math.isfinite(a) and abs(a - b) <= tolerance for a, b in zip(actual, desired)))
    case["checks"].append({"name": name, "passed": bool(passed), "measured": measured,
                           "expected": expected, "tolerance": tolerance})


def _new_case(identifier, title, pages, figures, points, given, *, pair="VH",
              method="plane_change", category=None, known=(), goal="", steps=()):
    example = f"3-{int(identifier.rsplit('_', 1)[1])}" if identifier.startswith("ch3_ex_") else None
    system = standard_system(pair)
    return {
        "id": identifier, "title": title, "example_number": example,
        "source_pages": list(pages), "source_figures": list(figures),
        "source": {"title": "机械制图 第7版", "basis": "按原书图形关系独立参数化复现"},
        "category": category or ("solved_example" if example else "method_construction"),
        "method_category": method, "known": list(known), "goal": goal,
        "solution_steps": list(steps), "answer_summary": "",
        "parameter_note": "图中未标出的坐标、边长和轴偏移均为满足教材关系的自拟测试参数，不是从原图测量的教材尺寸。",
        "book_numeric_givens": [], "points": {name: list(p) for name, p in points.items()},
        "given_points": list(given), "result_points": [], "lines": [], "faces": [],
        "segments": [], "checks": [], "initial_system": pair,
        "views": ["front", "top"] if pair == "VH" else ["front", "left"],
        "given_projections": {plane: {name: list(system.project(plane, points[name])) for name in given}
                               for plane in system.planes},
        "plane_changes": [], "point_methods": {}, "measurements": {},
    }


def _line(case, identifier, names, role, title, description="", coordinates=None):
    points = [case["points"][name] for name in names] if coordinates is None else coordinates
    case["lines"].append({"id": identifier, "point_names": list(names),
                           "points": [list(p) for p in points], "role": role,
                           "title": title, "description": description or title})
    if len(names) == 2 and list(names) not in case["segments"]:
        case["segments"].append(list(names))


def _face(case, identifier, names, role, title, description=""):
    case["faces"].append({"id": identifier, "point_names": list(names),
                           "points": [case["points"][name] for name in names], "role": role,
                           "title": title, "description": description or title})
    for a, b in zip(names, list(names[1:]) + [names[0]]):
        if [a, b] not in case["segments"] and [b, a] not in case["segments"]:
            case["segments"].append([a, b])


def _derived(case, name, point, *, result=False, description="", dependencies=(), after_line=None):
    case["points"][name] = list(point)
    if result:
        case["result_points"].append(name)
    method = {"description": description or f"按作图约束求得 {name}。", "depends_on": list(dependencies)}
    if after_line:
        method["after_line"] = after_line
    case["point_methods"][name] = method


def _offset_plane(system, keep, plane, points, margin=12):
    """An authored axis placement outside the retained projected point set."""
    retained = system.planes[keep]
    projected = [retained.project(p) for p in points]
    center = [sum(p[i] for p in projected) / len(projected) for i in range(3)]
    extent = max(_dot(_sub(p, center), plane.normal) for p in projected)
    origin = _add(center, _mul(extent + margin, plane.normal))
    return PlaneFrame(plane.name, origin, plane.u, plane.v)


def _record_changes(case, changes):
    for index, result in enumerate(changes, 1):
        serialized = result.to_dict()
        serialized["change_index"] = index
        case["plane_changes"].append(serialized)
        for invariant in result.invariants:
            _check(case, f"换面{index} · {invariant['name']}", invariant["residual"], 0,
                   invariant["tolerance"])


def _inverse_record(case, result, name, retained_2d, new_2d, branch_id="selected"):
    recovered = inverse_change(result, retained_2d, new_2d)
    world = recovered["point_3d"]
    old_foot = result.previous_system.axis.foot(world)
    new_foot = result.system.axis.foot(world)
    old_foot2 = result.previous_system.project(result.replaced_name, old_foot)
    new_foot2 = result.system.project(result.retained_name, new_foot)
    case.setdefault("inverse_transforms", []).append({
        "point_name": name, "branch_id": branch_id,
        "from_generation": result.system.generation,
        "to_generation": result.previous_system.generation,
        "retained_2d": list(retained_2d), "new_2d": list(new_2d), "recovered": recovered,
        "old_axis_foot_2d": list(old_foot2), "new_axis_foot_2d": list(new_foot2),
        "signed_transfer_distance": result.system.planes[result.retained_name].signed_distance(world),
        "paper_paths_are_unfolded": True,
        "spatial_points": {
            "point_3d": list(world),
            "retained_projection_3d": list(result.system.project_3d(result.retained_name, world)),
            "new_projection_3d": list(result.system.project_3d(result.new_name, world)),
            "previous_projection_3d": list(result.previous_system.project_3d(result.replaced_name, world)),
            "old_axis_foot_3d": list(old_foot), "new_axis_foot_3d": list(new_foot),
        },
        "paper_paths": {
            "new_to_retained": [list(new_2d), list(retained_2d)],
            "new_axis_distance": [list(new_foot2), list(new_2d)],
            "retained_to_previous": [list(retained_2d), list(recovered["replaced_2d"])],
            "old_axis_distance": [list(old_foot2), list(recovered["replaced_2d"])],
        },
    })
    return recovered


def _true_triangle_checks(case, result, names="ABC"):
    for a, b in combinations(names, 2):
        _check(case, f"{a}{b} 在新图反映真长",
               math.dist(result.points[a]["new_2d"], result.points[b]["new_2d"]),
               math.dist(case["points"][a], case["points"][b]))
    points3 = [case["points"][name] for name in names]
    points2 = [result.points[name]["new_2d"] for name in names]
    _check(case, "新图面积等于空间真面积", _area2(*points2), _area3(*points3))
    case["measurements"]["true_area"] = _area3(*points3)


def _line_true_length(identifier):
    settings = {
        "ch3_fig_3_52": ("一般直线换面求真长与对 H 倾角", [101, 102], ["3-52a", "3-52b"], "VH", "H", "V1", "alpha", 2),
        "ch3_ex_13": ("例3-13 · 保留 V 求真长与 β", [103], ["3-53"], "VH", "V", "H1", "beta", 1),
        "ch3_ex_14": ("例3-14 · 保留 W 求真长与 γ", [103], ["3-54"], "VW", "W", "V1", "gamma", 0),
    }
    title, pages, figures, pair, keep, new_name, symbol, coordinate = settings[identifier]
    points = {"A": [-50, -40, 5], "B": [-38, -24, 53]}
    case = _new_case(identifier, title, pages, figures, points, ["A", "B"], pair=pair,
                     known=[f"一般线 AB 在 {pair[0]}/{pair[1]} 中的两面投影。"],
                     goal=f"求 AB 真长及对 {keep} 面的真实倾角。",
                     steps=[f"保留 {keep}，作新轴平行 AB 的保留投影。",
                            "由保留投影作垂直新轴的对应线，逐点转移被替换图到旧轴的有向距离。",
                            f"连接新 {new_name} 投影；量取其真长及与新轴的锐角。"])
    system = standard_system(pair)
    if identifier == "ch3_fig_3_52":
        result = change_plane(system, points, keep=keep, new_name=new_name,
                              axis_point=(-44.4, -44.2, 0), axis_direction=(0.6, 0.8, 0), unfold_sign=1)
    else:
        plane = line_parallel_plane(system, keep, points["A"], points["B"], new_name=new_name)
        plane = _offset_plane(system, keep, plane, points.values())
        result = change_plane(system, points, keep=keep, new_plane=plane)
    _line(case, "given-ab", ["A", "B"], "given", "已知空间直线 AB")
    _record_changes(case, [result])
    delta, length = _sub(points["B"], points["A"]), math.dist(points["A"], points["B"])
    angle = math.degrees(math.asin(abs(delta[coordinate]) / length))
    projected = _sub(result.points["B"]["new_2d"], result.points["A"]["new_2d"])
    _check(case, "新投影为真长", _norm(projected), length)
    _check(case, "新线与新轴的锐夹角", _acute_angle(projected, result.new_axis["direction_2d"]), angle)
    case["measurements"].update(true_length=length, angle_degrees=angle, angle_symbol=symbol)
    case["answer_summary"] = f"自拟参数下 AB 真长为 {length:.6f}，{symbol}={angle:.6f}°；各端点的绝对有向距离均单独保留。"
    return case


def _single_true_shape(identifier):
    settings = {
        "ch3_fig_3_51a": ("换面概念 · 铅垂直角三角形的真形", [100, 101], ["3-51a"], "VH", "H", "V1",
                          {"A": [-50, -42, 45], "B": [-15, -18, 10], "C": [-50, -42, 10]}),
        "ch3_fig_3_59": ("正垂面一次换面求真形", [106], ["3-59"], "VH", "V", "H1",
                         {"A": [-50, -50, 40], "B": [-25, -20, 15], "C": [-10, -55, 0]}),
        "ch3_ex_16": ("例3-16 · V/W 中侧垂面的真形", [106, 107], ["3-60"], "VW", "W", "V1",
                      {"A": [-40, -45, 40], "B": [-55, -33, 56], "C": [-15, -27, 64]}),
    }
    title, pages, figures, pair, keep, new_name, points = settings[identifier]
    case = _new_case(identifier, title, pages, figures, points, list(points), pair=pair,
                     category="concept_demonstration" if identifier.endswith("51a") else None,
                     known=[f"三角形 ABC 垂直 {keep}，其 {keep} 投影积聚为一条直线。"],
                     goal="求三角形 ABC 真形。",
                     steps=[f"保留 {keep}，作新轴平行 ABC 的积聚投影。",
                            f"令新 {new_name} 面平行 ABC，逐点按当前轴转移有向距离。",
                            "连接三个新投影，以三边和面积核验真形。"])
    if identifier.endswith("51a"):
        case["known"].append("图3-51a为概念示意：AC铅垂、BC水平，直角在C。")
        _check(case, "C 为直角顶点", _dot(_sub(points["A"], points["C"]), _sub(points["B"], points["C"])), 0)
    system = standard_system(pair)
    plane = plane_true_shape_plane(system, keep, list(points.values()), new_name=new_name)
    plane = _offset_plane(system, keep, plane, points.values())
    result = change_plane(system, points, keep=keep, new_plane=plane)
    _face(case, "given-abc", list("ABC"), "given", "已知三角形 ABC")
    _record_changes(case, [result])
    _true_triangle_checks(case, result)
    case["answer_summary"] = f"{new_name} 中的新三角形反映真形；自拟参数的真面积为 {case['measurements']['true_area']:.6f}。"
    return case


def _line_to_point(identifier):
    two = identifier.endswith("57")
    points = {"A": [-50, -40, 5], "B": [-38, -24, 53]} if two else {"A": [-50, -35, 8], "B": [-22, -35, 50]}
    case = _new_case(identifier, "一般线两次换面成为积聚点" if two else "正平线一次换面成为积聚点",
                     [104, 105] if two else [104], ["3-57a", "3-57b"] if two else ["3-56a", "3-56b"],
                     points, ["A", "B"], known=["AB 为一般位置线。" if two else "AB 为正平线，V 投影已显示真长。"],
                     goal="使 AB 垂直新投影面，得到重合的端点投影。",
                     steps=(["保留 H，令 X1 平行 ab，先取得 V1 中的真长。"] if two else []) +
                           ["保留显示真长的投影面，新轴垂直该真长投影。",
                            "按当前体系旧轴的距离转移，得到 a2=b2。" if two else "转移两点相同的前后距离，得到 a1=b1。"])
    system, changes = standard_system("VH"), []
    if two:
        first = change_plane(system, points, keep="H", new_name="V1", axis_point=(-44.4, -44.2, 0),
                             axis_direction=(0.6, 0.8, 0), unfold_sign=1)
        changes.append(first)
        system, keep, name = first.system, "V1", "H2"
    else:
        keep, name = "V", "H1"
    plane = line_normal_plane(system, keep, points["A"], points["B"], new_name=name)
    plane = _offset_plane(system, keep, plane, points.values(), margin=17)
    last = change_plane(system, points, keep=keep, new_plane=plane)
    changes.append(last)
    _line(case, "given-ab", ["A", "B"], "given", "已知直线 AB")
    _record_changes(case, changes)
    _check(case, "新端点投影积聚", math.dist(last.points["A"]["new_2d"], last.points["B"]["new_2d"]), 0)
    if two:
        _check(case, "第一轮反映真长", math.dist(changes[0].points["A"]["new_2d"], changes[0].points["B"]["new_2d"]),
               math.dist(points["A"], points["B"]))
    case["answer_summary"] = f"经过 {len(changes)} 轮换面，AB 与 {name} 法向平行，两个端点在新图中严格重合。"
    return case


def _general_plane(identifier):
    two = identifier.endswith("62")
    points = {"A": [-50, -40, 25], "B": [-20, -50, 50], "C": [-10, -10, 5]}
    case = _new_case(identifier, "一般面两次换面求真形" if two else "一般面一次换面成为积聚线",
                     [107, 108] if two else [105, 106], ["3-62"] if two else ["3-58a", "3-58b"],
                     points, list("ABC"), known=["一般位置三角形 ABC；A 的高度位于 B、C 的高度之间。"],
                     goal="求 ABC 真形。" if two else "令 ABC 积聚，并求其对 H 的真实倾角。",
                     steps=["过 A 作面内水平线 AD，D 取在有限边 BC 上。",
                            "保留 H，作 X1 垂直 ad；新 V1 垂直 AD，使 ABC 积聚。"] +
                           (["保留 V1，作 X2 平行平面积聚线，以 H2 平行 ABC。", "逐点用上一体系的距离换出真形并逆传核验。"]
                            if two else ["从 V1 积聚线与 X1 的锐角读取平面对 H 的倾角。"] ))
    ratio = (points["A"][2] - points["B"][2]) / (points["C"][2] - points["B"][2])
    d = _add(points["B"], _mul(ratio, _sub(points["C"], points["B"])))
    _derived(case, "D", d, description="过 A 的水平线与 BC 相交。", dependencies=list("ABC"), after_line="level-ad")
    _face(case, "given-abc", list("ABC"), "given", "已知一般位置三角形")
    _line(case, "level-ad", ["A", "D"], "construction", "面内水平线 AD", "先令 a′d′ 平行 X，再在 BC 上确定 D。")
    system = standard_system("VH")
    plane = plane_edge_on_plane(system, "H", [points[k] for k in "ABC"], new_name="V1")
    plane = _offset_plane(system, "H", plane, points.values())
    first = change_plane(system, case["points"], keep="H", new_plane=plane)
    changes = [first]
    _check(case, "AD 为水平线", d[2], points["A"][2])
    _check(case, "D 在有限 BC 上", 0 < ratio < 1, True)
    _check(case, "A/D 在 V1 中重合", math.dist(first.points["A"]["new_2d"], first.points["D"]["new_2d"]), 0)
    _check(case, "ABC 在 V1 中积聚", _area2(*(first.points[k]["new_2d"] for k in "ABC")), 0)
    if two:
        next_plane = plane_true_shape_plane(first.system, "V1", [points[k] for k in "ABC"], new_name="H2")
        next_plane = _offset_plane(first.system, "V1", next_plane, points.values(), margin=18)
        second = change_plane(first.system, case["points"], keep="V1", new_plane=next_plane)
        changes.append(second)
        _true_triangle_checks(case, second)
        for name in "ABC":
            inv2 = _inverse_record(case, second, name, second.points[name]["retained_2d"], second.points[name]["new_2d"])
            inv1 = _inverse_record(case, first, name, inv2["replaced_2d"], inv2["retained_2d"])
            _check(case, f"{name} 两轮逆传闭环", inv1["point_3d"], points[name])
        case["answer_summary"] = f"第一轮积聚，第二轮 H2 显示真形；自拟三角形真面积 {case['measurements']['true_area']:.6f}。"
    else:
        normal = _normal(*(points[k] for k in "ABC"))
        angle = _acute_angle(normal, [0, 0, 1])
        line2 = _sub(first.points["B"]["new_2d"], first.points["A"]["new_2d"])
        _check(case, "积聚线夹角等于面与 H 倾角", _acute_angle(line2, first.new_axis["direction_2d"]), angle)
        case["measurements"]["angle_degrees"] = angle
        case["answer_summary"] = f"ABC 在 V1 中积聚，AD 积聚为一点；自拟参数的对 H 倾角为 {angle:.6f}°。"
    _record_changes(case, changes)
    return case


def _inverse_depth():
    a, bx, bz, beta = [-50, -55, 20], -32, 44, 45
    case = _new_case("ch3_ex_15", "例3-15 · 已知 β=45° 反求 B 的水平投影", [103, 104], ["3-55"],
                     {"A": a}, ["A"], known=["已知 a′b′ 和 a；B 在 A 后方，AB 对 V 的倾角 β=45°。"],
                     goal="只用已知前图、A 深度和角度条件求 b，并回到原 V/H 图。",
                     steps=["保留 V，令 X1 平行已知 a′b′，先换出已知 A 的 a1。",
                            "从 a1 作与 X1 成 45° 的两条候选线，分别与 b′ 对应线相交。",
                            "按 B 在 A 后方选择一支；由 b1 按有向距离逆传到原 H，得到 b。"])
    case["book_numeric_givens"] = [{"name": "beta", "value": 45, "unit": "degree"}]
    case["parameter_note"] += " 45°及B在A后方为教材给定，不能随参数改变。"
    case["given_projections"]["V"]["B"] = [bx, -bz]
    case["partial_givens"] = [{"point_name": "B", "views": {"V": [bx, -bz]},
                                "description": "B 只有正面投影已知；其 y 坐标是本题结果。"}]
    system = standard_system("VH")
    # The axis uses only the known x/z difference, never the unknown depth.
    front_direction = [bx - a[0], 0, bz - a[2]]
    proxy = _add(a, front_direction)
    plane = line_parallel_plane(system, "V", a, proxy, new_name="H1")
    plane = _offset_plane(system, "V", plane, [a, proxy])
    initial = change_plane(system, {"A": a}, keep="V", new_plane=plane)
    t2, q2 = initial.new_axis["direction_2d"], initial.new_axis["point_2d"]
    m2 = [-t2[1], t2[0]]
    b_front = [bx, -bz]
    foot = _add(q2, _mul(_dot(_sub(b_front, q2), t2), t2))
    depth_delta = _norm(front_direction) * math.tan(math.radians(beta))
    old_a_depth = initial.points["A"]["signed_transfer_distance"]
    branches = []
    for label, signed_depth_delta in (("behind", -depth_delta), ("front", depth_delta)):
        b1 = _add(foot, _mul(initial.unfold_sign * (old_a_depth + signed_depth_delta), m2))
        recovered = _inverse_record(case, initial, "B" if label == "behind" else "B_other",
                                    b_front, b1, label)
        p = recovered["point_3d"]
        accepted = p[1] > a[1]
        name = "B" if accepted else "B_other"
        _derived(case, name, p, result=accepted, dependencies=["A"], after_line="solution-ab" if accepted else None,
                 description="从新 H1 投影逆传得到完整 B；按后方条件选择。")
        branches.append({"id": label, "point_name": name, "point": p, "new_2d": b1,
                         "accepted": accepted, "selected": accepted,
                         "reason": "yB>yA，满足后方条件。" if accepted else "角度正确，但在A前方，按题设排除。"})
        _check(case, f"{label} 候选仍满足给定前图", system.project("V", p), b_front)
        angle = math.degrees(math.asin(abs(p[1] - a[1]) / math.dist(a, p)))
        _check(case, f"{label} 候选满足 45°", angle, beta)
    case["branches"] = branches
    final = change_plane(system, case["points"], keep="V", new_plane=plane, unfold_sign=initial.unfold_sign)
    _line(case, "solution-ab", ["A", "B"], "solution", "由后方分支补全 AB", "B 的深度来自换面逆传，不是初始已知。")
    _record_changes(case, [final])
    _check(case, "只保留后方一支", sum(branch["accepted"] for branch in branches), 1)
    _check(case, "B 的后移距离", case["points"]["B"][1] - a[1], depth_delta)
    case["measurements"].update(beta_degrees=beta, depth_difference=depth_delta)
    back, front_branch = branches
    case["forward_points"] = ["A"]
    case["solution_in_system"] = {"generation": 1, "plane": "H1", "point_names": ["B"],
                                   "description": "先由45°射线与已知b′的对应线求b1，再逆传b。"}
    case["paper_constructions"] = [
        {"id": "b-front-projector", "kind": "line", "generation": 1, "plane": "H1",
         "points": [b_front, back["new_2d"]], "paper_only": True,
         "role": "construction", "title": "从已知 b′ 作新轴垂线",
         "description": "B只有前图已知；此对应线尚未确定深度。"},
        {"id": "beta-back-ray", "kind": "line", "generation": 1, "plane": "H1",
         "points": [initial.points["A"]["new_2d"], back["new_2d"]], "role": "solution",
         "title": "从 a1 作后方45°射线", "description": "与b′的对应线交得所选b1。"},
        {"id": "beta-front-alternative", "kind": "line", "generation": 1, "plane": "H1",
         "points": [initial.points["A"]["new_2d"], front_branch["new_2d"]], "role": "construction",
         "title": "另一45°支：按前方条件排除", "description": "数学角度相同，但不满足B在A后方。"},
        {"id": "mark-b1", "kind": "point", "generation": 1, "plane": "H1", "at": back["new_2d"],
         "point_name": "B", "role": "solution", "title": "交点 b1", "description": "B的新投影此时才成为已求结果。"},
    ]
    case["construction_sequence"] = [
        {"kind": "plane_change", "change_index": 1, "point_names": ["A"]},
        *({"kind": "paper", "id": key} for key in ("b-front-projector", "beta-back-ray", "beta-front-alternative", "mark-b1")),
        {"kind": "inverse_change", "inverse_index": 0},
        {"kind": "line", "id": "solution-ab"}, {"kind": "point", "id": "B"},
    ]
    case["result_lines"] = ["solution-ab"]
    case["answer_summary"] = f"自拟已知前图的长度为 {_norm(front_direction):.6f}；B 向后 {depth_delta:.6f}，b={system.project('H', case['points']['B'])}。"
    return case


def _equilateral():
    # The large AB depth difference deliberately makes the accepted C in
    # front of AB's IN-PLANE half-space without being in front of both ends.
    a, b = [-50, -60, 15], [-47, -10, 19]
    case = _new_case("ch3_ex_17", "例3-17 · 在正垂面内作等边三角形", [107], ["3-61"],
                     {"A": a, "B": b}, ["A", "B"],
                     known=["已知 AB 的两面投影；ABC 为正垂等边三角形，C 在 AB 前方。"],
                     goal="在 H1 真形中求两个圆交点，按前方半平面选 C，并补回原两面图。",
                     steps=["保留 V，作 X1 平行 a′b′，令 H1 平行待求正垂面。",
                            "在 H1 以 a1、b1 为圆心，以 a1b1 为半径作圆，保留两个候选。",
                            "选择 AB 面内前方半平面的一支，先求 c′，再按有向距离逆传 c。"])
    system = standard_system("VH")
    support = [a, b, _add(a, [0, 10, 0])]
    plane = plane_true_shape_plane(system, "V", support, new_name="H1")
    plane = _offset_plane(system, "V", plane, [a, b])
    initial = change_plane(system, {"A": a, "B": b}, keep="V", new_plane=plane)
    a1, b1 = initial.points["A"]["new_2d"], initial.points["B"]["new_2d"]
    d1 = _sub(b1, a1)
    length = _norm(d1)
    midpoint1 = _mul(0.5, _add(a1, b1))
    perpendicular = _unit([-d1[1], d1[0]])
    axis2 = initial.new_axis["direction_2d"]
    midpoint = _mul(0.5, _add(a, b))
    ab = _sub(b, a)
    front = _unit(_sub([0, -1, 0], _mul(_dot([0, -1, 0], ab) / _dot(ab, ab), ab)))
    branches = []
    for sign in (1, -1):
        candidate2 = _add(midpoint1, _mul(sign * math.sqrt(3) * length / 2, perpendicular))
        retained2 = _add(initial.points["A"]["retained_2d"],
                         _mul(_dot(_sub(candidate2, a1), axis2), axis2))
        raw = inverse_change(initial, retained2, candidate2)
        signed_front = _dot(_sub(raw["point_3d"], midpoint), front)
        accepted = signed_front > 0
        name, branch_id = ("C", "front") if accepted else ("C_other", "back")
        recovered = _inverse_record(case, initial, name, retained2, candidate2, branch_id)
        _derived(case, name, recovered["point_3d"], result=accepted, dependencies=["A", "B"],
                 after_line="equilateral-circle-b" if accepted else None,
                 description="由两个等半径圆交点按面内前方选择，逐点逆传原体系。")
        branches.append({"id": branch_id, "point_name": name, "point": recovered["point_3d"],
                         "new_2d": candidate2, "signed_front_distance": signed_front,
                         "accepted": accepted, "selected": accepted,
                         "reason": "位于 AB 面内前方半平面。" if accepted else "等边条件成立，但在后方半平面。"})
        _check(case, f"{branch_id} 等边 AC", math.dist(a, raw["point_3d"]), length)
        _check(case, f"{branch_id} 等边 BC", math.dist(b, raw["point_3d"]), length)
    case["branches"] = branches
    _line(case, "given-ab", ["A", "B"], "given", "已知边 AB")
    # These circles lie on the new real plane. They are construction curves,
    # not rotations of the original object or fake-thickness geometry.
    for center_name, center2 in (("a", a1), ("b", b1)):
        ring = [initial.system.unproject("H1", _add(center2, [length * math.cos(2 * math.pi * i / 96),
                                                               length * math.sin(2 * math.pi * i / 96)])) for i in range(97)]
        _line(case, f"equilateral-circle-{center_name}", [], "construction", f"以 {center_name}1 为圆心作等半径圆", coordinates=ring)
    _face(case, "solution-abc", list("ABC"), "solution", "选择前方分支得到等边三角形")
    final = change_plane(system, case["points"], keep="V", new_plane=plane, unfold_sign=initial.unfold_sign)
    _record_changes(case, [final])
    _true_triangle_checks(case, final)
    _check(case, "正垂面的法向 y 分量", _normal(*(case["points"][k] for k in "ABC"))[1], 0)
    _check(case, "只选择面内前方一支", sum(branch["accepted"] for branch in branches), 1)
    case["measurements"]["side_length"] = length
    selected = next(branch for branch in branches if branch["accepted"])
    other = next(branch for branch in branches if not branch["accepted"])
    inverse_index = next(i for i, item in enumerate(case["inverse_transforms"]) if item["point_name"] == "C")
    case["forward_points"] = ["A", "B"]
    case["solution_in_system"] = {"generation": 1, "plane": "H1", "point_names": ["C"],
                                   "description": "在H1两圆求交，按面内前方选择后逐点逆传。"}
    case["paper_constructions"] = [
        {"id": "circle-a1", "kind": "circle", "generation": 1, "plane": "H1", "center": a1, "radius": length,
         "geometry_line_id": "equilateral-circle-a", "role": "construction", "title": "以 a1 作半径 a1b1 的圆", "description": "等边条件的第一个圆。"},
        {"id": "circle-b1", "kind": "circle", "generation": 1, "plane": "H1", "center": b1, "radius": length,
         "geometry_line_id": "equilateral-circle-b", "role": "construction", "title": "以 b1 作同半径圆", "description": "与前圆有两个等边候选。"},
        {"id": "mark-c1-other", "kind": "point", "generation": 1, "plane": "H1", "at": other["new_2d"],
         "point_name": "C_other", "role": "construction", "title": "后方候选：排除", "description": other["reason"]},
        {"id": "mark-c1", "kind": "point", "generation": 1, "plane": "H1", "at": selected["new_2d"],
         "point_name": "C", "role": "solution", "title": "前方候选 c1", "description": selected["reason"]},
        {"id": "new-equilateral", "kind": "polyline", "generation": 1, "plane": "H1",
         "points": [a1, b1, selected["new_2d"], a1], "role": "solution",
         "title": "H1 中先完成等边真形", "description": "完成后才能回传原图未知点C。"},
    ]
    case["construction_sequence"] = [
        {"kind": "plane_change", "change_index": 1, "point_names": ["A", "B"]},
        *({"kind": "paper", "id": key} for key in ("circle-a1", "circle-b1", "mark-c1-other", "mark-c1", "new-equilateral")),
        {"kind": "inverse_change", "inverse_index": inverse_index},
        {"kind": "point", "id": "C"}, {"kind": "face", "id": "solution-abc"},
    ]
    case["result_lines"], case["result_faces"] = [], ["solution-abc"]
    case["answer_summary"] = f"选得 C={tuple(round(x, 6) for x in case['points']['C'])}，三边均为 {length:.6f}；另一等边候选因在后方而排除。"
    return case


def _point_plane_distance():
    b, c, d = [-55, -30, 12], [-15, -50, 25], [-25, -10, 45]
    analytic_foot = _add(_add(_mul(0.3, b), _mul(0.3, c)), _mul(0.4, d))
    normal = _normal(b, c, d)
    a = _add(analytic_foot, _mul(18, normal))
    points = {"A": a, "B": b, "C": c, "D": d}
    case = _new_case("ch3_ex_18", "例3-18 · 一般点面距离与垂足回传", [109], ["3-64"], points, list(points),
                     known=["已知点 A 和一般位置三角形 BCD 的 V/H 投影。"],
                     goal="作 AK 垂直 BCD，求垂足 K 与真实距离。",
                     steps=["在 BCD 内作正平线 BE：先使 be 平行 X，再求 b′e′。",
                            "保留 V，作 X1 垂直 b′e′，换 H 为 H1，使 BCD 积聚。",
                            "在 H1 从 a1 向积聚线作垂线得 k1；其长度为真距。",
                            "在 V 作 a′k′ 平行 X1，按新旧轴有向距离将 K 逆传到原 H。"])
    fraction = (b[1] - c[1]) / (d[1] - c[1])
    e = _add(c, _mul(fraction, _sub(d, c)))
    _derived(case, "E", e, dependencies=list("BCD"), after_line="level-be", description="CD 上与 B 同 y 的点，确定面内正平线 BE。")
    system = standard_system("VH")
    plane = plane_edge_on_plane(system, "V", [b, c, d], new_name="H1")
    plane = _offset_plane(system, "V", plane, points.values())
    initial = change_plane(system, case["points"], keep="V", new_plane=plane)
    a1, b1, c1 = (initial.points[k]["new_2d"] for k in ("A", "B", "C"))
    edge = _sub(c1, b1)
    k1 = _add(b1, _mul(_dot(_sub(a1, b1), edge) / _dot(edge, edge), edge))
    axis2 = initial.new_axis["direction_2d"]
    kr = _add(initial.points["A"]["retained_2d"], _mul(_dot(_sub(k1, a1), axis2), axis2))
    inverse = _inverse_record(case, initial, "K", kr, k1)
    _derived(case, "K", inverse["point_3d"], result=True, dependencies=list("ABCD"), after_line="solution-ak",
             description="先在 H1 垂直积聚线求 k1，再按联系线及有向距离逆传 K。")
    _face(case, "given-bcd", list("BCD"), "given", "已知一般位置面 BCD")
    _line(case, "level-be", ["B", "E"], "construction", "面内正平线 BE")
    _line(case, "solution-ak", ["A", "K"], "solution", "真实垂线 AK")
    final = change_plane(system, case["points"], keep="V", new_plane=plane, unfold_sign=initial.unfold_sign)
    _record_changes(case, [final])
    _check(case, "BE 平行 V", e[1], b[1])
    _check(case, "K 与解析垂足一致", case["points"]["K"], analytic_foot)
    _check(case, "新图垂距反映真距", math.dist(a1, k1), math.dist(a, analytic_foot))
    _check(case, "K 在有限三角形内部", all(value > 0 for value in _barycentric(case["points"]["K"], b, c, d)), True)
    case["measurements"]["distance"] = math.dist(a, case["points"]["K"])
    case["forward_points"] = list("ABCDE")
    case["solution_in_system"] = {"generation": 1, "plane": "H1", "point_names": ["K"],
                                   "description": "在H1由点到积聚线的垂足求k1，得到真距，再逆传K。"}
    case["paper_constructions"] = [
        {"id": "bcd-edge-image", "kind": "polyline", "generation": 1, "plane": "H1",
         "points": [initial.points[k]["new_2d"] for k in ("B", "C", "D")], "role": "construction",
         "title": "BCD 的积聚线", "description": "面内正平线BE已使BCD在H1中积聚。"},
        {"id": "new-view-perpendicular-ak", "kind": "line", "generation": 1, "plane": "H1",
         "points": [a1, k1], "role": "solution", "title": "从 a1 向积聚线作垂线",
         "description": "先在新图求交点k1，a1k1直接反映真距。"},
        {"id": "mark-k1", "kind": "point", "generation": 1, "plane": "H1", "at": k1,
         "point_name": "K", "role": "solution", "title": "新图垂足 k1", "description": "K的旧投影此前未知。"},
        {"id": "retained-a-k-parallel-axis", "kind": "line", "generation": 1, "plane": "V",
         "points": [initial.points["A"]["retained_2d"], kr], "role": "construction",
         "title": "由 a′ 作 X1 平行线求 k′", "description": "与k1的轴垂线相交，随后把有向距离传回原H。"},
    ]
    case["construction_sequence"] = [
        {"kind": "line", "id": "level-be"}, {"kind": "point", "id": "E"},
        {"kind": "plane_change", "change_index": 1, "point_names": list("ABCDE")},
        *({"kind": "paper", "id": key} for key in ("bcd-edge-image", "new-view-perpendicular-ak", "mark-k1", "retained-a-k-parallel-axis")),
        {"kind": "inverse_change", "inverse_index": 0},
        {"kind": "line", "id": "solution-ak"}, {"kind": "point", "id": "K"},
    ]
    case["result_lines"] = ["solution-ak"]
    case["answer_summary"] = f"H1 中先作垂足，再逆传得到 K；自拟参数的 AK={case['measurements']['distance']:.6f}，K 位于 BCD 内部。"
    return case


def _hopper_dihedral():
    points = {"A": [-60, -55, 50], "B": [-45, -40, 10], "C": [-25, -40, 10], "D": [-10, -55, 50],
              "E": [-10, -5, 50], "F": [-25, -20, 10], "G": [-45, -20, 10], "H": [-60, -5, 50]}
    case = _new_case("ch3_ex_19", "例3-19 · 料斗相邻梯形面的真实夹角", [110], ["3-65"], points, list(points),
                     known=["上下对应矩形组成四个梯形面的料斗；求相邻面 ABCD、CDEF 的夹角，公共边 CD 为一般线。"],
                     goal="使公共边 CD 积聚，读取由两邻面内射线确定的二面角。",
                     steps=["只需公共线 CD 及两面内各一点 A、E 即可确定所求角。",
                            "保留 H，令 X1 平行 cd，取得 V1 中的 CD 真长。",
                            "保留 V1，令 X2 垂直 c1′d1′，使 H2 中 c2=d2。",
                            "连接公共积聚点与 a2、e2；保留题图内角分支，不把钝角强制改为锐角。"])
    for names in ("ABCD", "CDEF", "FEHG", "GHAB"):
        _face(case, f"given-face-{names.lower()}", list(names), "given", f"料斗梯形面 {names}")
        a, b, c, d = (points[k] for k in names)
        _check(case, f"{names} 共面", _dot(_sub(d, a), _normal(a, b, c)), 0)
        _check(case, f"{names} 上下边平行", _norm(_cross(_sub(a, d), _sub(b, c))), 0)
    system = standard_system("VH")
    plane = line_parallel_plane(system, "H", points["C"], points["D"], new_name="V1")
    plane = _offset_plane(system, "H", plane, points.values())
    first = change_plane(system, points, keep="H", new_plane=plane)
    next_plane = line_normal_plane(first.system, "V1", points["C"], points["D"], new_name="H2")
    next_plane = _offset_plane(first.system, "V1", next_plane, points.values(), margin=16)
    second = change_plane(first.system, points, keep="V1", new_plane=next_plane)
    _record_changes(case, [first, second])
    apex = second.points["C"]["new_2d"]
    ray_a = _sub(second.points["A"]["new_2d"], apex)
    ray_e = _sub(second.points["E"]["new_2d"], apex)
    angle = _angle(ray_a, ray_e)
    edge = _unit(_sub(points["D"], points["C"]))
    rays = [_sub(_sub(points[k], points["C"]), _mul(_dot(_sub(points[k], points["C"]), edge), edge)) for k in ("A", "E")]
    expected = _angle(*rays)
    _check(case, "第一轮 CD 为真长", math.dist(first.points["C"]["new_2d"], first.points["D"]["new_2d"]),
           math.dist(points["C"], points["D"]))
    _check(case, "第二轮 CD 积聚", math.dist(apex, second.points["D"]["new_2d"]), 0)
    _check(case, "图示内角等于空间面内射线夹角", angle, expected)
    _check(case, "自拟料斗保留钝内角", angle > 90, True)
    case["branches"] = [{"id": "interior", "angle_degrees": angle, "accepted": True, "selected": True,
                         "reason": "由 A、E 所在两半平面确定的料斗内角。"},
                        {"id": "supplement", "angle_degrees": 180 - angle, "accepted": False, "selected": False,
                         "reason": "两支持平面的另一角支，不是本题选定的内部射线角。"}]
    case["measurements"].update(dihedral_degrees=angle, supplement_degrees=180 - angle)
    case["answer_summary"] = f"自拟料斗的所选二面内角 θ={angle:.6f}°；其补角 {180-angle:.6f}° 单独记录，不代替原题分支。"
    return case


def _circle_line_parameters(start, end, center, radius):
    direction, delta = _sub(end, start), _sub(start, center)
    a, b, c = _dot(direction, direction), 2 * _dot(direction, delta), _dot(delta, delta) - radius * radius
    if a < 1e-20:
        raise ValueError("circle intersection requires a nonzero line")
    discriminant = b * b - 4 * a * c
    tolerance = 1e-12 * max(1.0, b * b, abs(4 * a * c))
    if discriminant < -tolerance:
        return []
    if abs(discriminant) <= tolerance:
        return [-b / (2 * a)]
    root = math.sqrt(discriminant)
    return sorted([(-b - root) / (2 * a), (-b + root) / (2 * a)])


def solve_triangle_height_distance(a, b, c, *, height=10, radius=20, strict_inside=True):
    """All points of ABC at z=height and distance radius from C.

    Intersect the finite triangle with the height plane first, then solve
    the line-circle equation and retain every accepted finite-domain root.
    strict_inside=True excludes all three triangle edges. A whole triangle
    in the height plane is an infinite-curve problem and is rejected
    explicitly rather than returned as a fake unique point.
    """
    triangle = [list(p) for p in (a, b, c)]
    if any(len(p) != 3 or any(isinstance(x, bool) or not isinstance(x, (int, float))
                             or not math.isfinite(x) for x in p) for p in triangle):
        raise ValueError("triangle coordinates must be finite 3D numbers")
    if not math.isfinite(height) or not math.isfinite(radius) or radius <= 0:
        raise ValueError("height must be finite and radius positive")
    a, b, c = triangle
    _normal(a, b, c)
    _barycentric(a, a, b, c)
    if all(abs(p[2] - height) < 1e-9 for p in triangle):
        raise ValueError("height plane contains the whole triangle; solution is not a finite point set")
    section = []

    def include(point):
        if not any(math.dist(point, old) <= 1e-8 for old in section):
            section.append(point)

    for start, end in ((a, b), (b, c), (c, a)):
        ds, de = start[2] - height, end[2] - height
        if abs(ds) < 1e-9:
            include(list(start))
        if abs(de) < 1e-9:
            include(list(end))
        if ds * de < 0:
            include(_add(start, _mul(-ds / (de - ds), _sub(end, start))))
    result = {"section_kind": "empty" if not section else "point" if len(section) == 1 else "segment",
              "section_points": section, "height": height, "radius": radius,
              "strict_inside": bool(strict_inside), "candidates": [], "solutions": []}
    if not section:
        return result
    if len(section) > 2:
        raise ValueError("unexpected non-linear section of a nondegenerate triangle")
    parameters = ([0.0] if abs(math.dist(section[0], c) - radius) < 1e-8 else []) if len(section) == 1 else \
                 _circle_line_parameters(section[0], section[1], c, radius)
    for parameter in parameters:
        point = list(section[0]) if len(section) == 1 else _add(section[0], _mul(parameter, _sub(section[1], section[0])))
        barycentric = _barycentric(point, a, b, c)
        boundary = min(abs(v) for v in barycentric) < 1e-8
        inside = all(v >= -1e-8 for v in barycentric) and all(v <= 1 + 1e-8 for v in barycentric)
        accepted = inside and (not strict_inside or min(barycentric) > 1e-8)
        candidate = {"parameter": parameter, "point": point, "barycentric": barycentric,
                     "inside_triangle": inside, "on_boundary": boundary,
                     "accepted": accepted,
                     "reason": "位于有限三角形内部。" if accepted else
                               "位于边界，严格内部条件排除。" if inside else "位于截线延长线上，三角形有限域排除。"}
        result["candidates"].append(candidate)
        if accepted:
            result["solutions"].append(point)
    return result


def _constrained_triangle_point():
    points = {"A": [-35, -40, 30], "B": [-60, -20, 8], "C": [-10, -5, 0]}
    case = _new_case("ch3_ex_20", "例3-20 · 三角形内高度 10 mm、距 C 为 20 mm 的点", [110, 111], ["3-66"],
                     points, list(points), known=["一般三角形 ABC 的两面投影；图示 C 位于 H。",
                                                   "D 在三角形内部，在 H 上方 10 mm，且 CD=20 mm。"],
                     goal="求全部满足高度、距离及有限三角域的 D，并逐级逆传原投影。",
                     steps=["求 ABC 与 z=10 的有限水平截线 EF，E 在 AB、F 在 AC。",
                            "保留 H，X1 垂直 ef，换出 V1，使 ABC 积聚且 E1=F1。",
                            "保留 V1，X2 平行其积聚线，换出 H2，显示 ABC 和 EF 真形。",
                            "以 c2 为圆心、20 mm 为半径与 e2f2 求交；保留所有数学根，再按三角形内部条件筛选。",
                            "先从 H2 逆传到 V1/H，再从 V1/H 逆传到原 V/H，分别恢复 d、d′。"])
    case["book_numeric_givens"] = [{"name": "D在H上", "value": 10, "unit": "mm"},
                                   {"name": "CD", "value": 20, "unit": "mm"}]
    case["parameter_note"] += " 高度10 mm及CD=20 mm保持教材原数值；ABC坐标自拟，C位于H。"
    solved = solve_triangle_height_distance(*(points[k] for k in "ABC"))
    e, f = solved["section_points"]
    _derived(case, "E", e, dependencies=["A", "B"], after_line="height-ef", description="AB 与 z=10 的交点。")
    _derived(case, "F", f, dependencies=["A", "C"], after_line="height-ef", description="AC 与 z=10 的交点。")
    system = standard_system("VH")
    plane1 = plane_edge_on_plane(system, "H", list(points.values()), new_name="V1")
    plane1 = _offset_plane(system, "H", plane1, points.values())
    first0 = change_plane(system, case["points"], keep="H", new_plane=plane1)
    plane2 = plane_true_shape_plane(first0.system, "V1", list(points.values()), new_name="H2")
    plane2 = _offset_plane(first0.system, "V1", plane2, points.values(), margin=16)
    second0 = change_plane(first0.system, case["points"], keep="V1", new_plane=plane2)
    e2, f2, c2 = (second0.points[k]["new_2d"] for k in ("E", "F", "C"))
    roots2 = _circle_line_parameters(e2, f2, c2, 20)
    branches = []
    accepted_count = 0
    for index, parameter in enumerate(roots2):
        d2 = _add(e2, _mul(parameter, _sub(f2, e2)))
        # All points of EF share the first edge-on projection E1=F1.
        d1 = first0.points["E"]["new_2d"]
        intermediate = inverse_change(second0, d1, d2)
        recovered = inverse_change(first0, intermediate["replaced_2d"], intermediate["retained_2d"])
        d = recovered["point_3d"]
        barycentric = _barycentric(d, *(points[k] for k in "ABC"))
        accepted = min(barycentric) > 1e-8
        name = "D" if accepted else "D_outside"
        accepted_count += int(accepted)
        branch_id = f"circle-root-{index + 1}"
        inv2 = _inverse_record(case, second0, name, d1, d2, branch_id)
        inv1 = _inverse_record(case, first0, name, inv2["replaced_2d"], inv2["retained_2d"], branch_id)
        _derived(case, name, d, result=accepted, dependencies=list("ABCEF"), after_line="radius-cd" if accepted else None,
                 description="由 H2 圆与截线的交点逐轮逆变换；仅内部根作为答案。")
        branches.append({"id": branch_id, "point_name": name, "point": d, "parameter": parameter,
                         "barycentric": barycentric, "new_2d": d2,
                         "accepted": accepted, "selected": accepted,
                         "reason": "三个重心坐标均正，是三角形内点。" if accepted else "仍满足10/20，但在EF延长线上，负重心分量排除。"})
        _check(case, f"根{index+1} 高度保留10", d[2], 10)
        _check(case, f"根{index+1} 到C距离保留20", math.dist(d, points["C"]), 20)
        _check(case, f"根{index+1} 两轮逆传闭环", inv1["point_3d"], d)
        _check(case, f"根{index+1} 与独立3D截线求解参数一致", parameter, solved["candidates"][index]["parameter"])
    case["branches"] = branches
    case["finite_domain"] = {"strict_inside": True, "section_points": [e, f],
                              "accepted_root_count": accepted_count,
                              "rejected_root_count": len(roots2) - accepted_count}
    _face(case, "given-abc", list("ABC"), "given", "给定有限三角形 ABC")
    _line(case, "height-ef", ["E", "F"], "construction", "高度 10 mm 的有限截线 EF")
    ring2 = [_add(c2, [20 * math.cos(2 * math.pi * i / 96), 20 * math.sin(2 * math.pi * i / 96)]) for i in range(97)]
    ring3 = [second0.system.unproject("H2", p) for p in ring2]
    _line(case, "radius-20-circle", [], "construction", "H2 真形中以 c2 为心作半径 20 的圆", coordinates=ring3)
    _line(case, "radius-cd", ["C", "D"], "solution", "保留内部根，CD=20 mm")
    first = change_plane(system, case["points"], keep="H", new_plane=plane1, unfold_sign=first0.unfold_sign)
    second = change_plane(first.system, case["points"], keep="V1", new_plane=plane2, unfold_sign=second0.unfold_sign)
    _record_changes(case, [first, second])
    _true_triangle_checks(case, second)
    _check(case, "E/F 第一轮积聚", math.dist(first.points["E"]["new_2d"], first.points["F"]["new_2d"]), 0)
    _check(case, "示例有两个无限直线数学根", len(roots2), 2)
    _check(case, "有限内部只接受一个根", accepted_count, 1)
    case["measurements"].update(height=case["points"]["D"][2], distance_cd=math.dist(points["C"], case["points"]["D"]))
    selected = next(branch for branch in branches if branch["accepted"])
    other = next(branch for branch in branches if not branch["accepted"])
    inverse_indices = [i for i, item in enumerate(case["inverse_transforms"]) if item["point_name"] == "D"]
    case["forward_points"] = list("ABCEF")
    case["solution_in_system"] = {"generation": 2, "plane": "H2", "point_names": ["D"],
                                   "description": "在第二新体系的三角形真形中解圆与有限截线，再逐级逆传。"}
    case["paper_constructions"] = [
        {"id": "finite-e2f2", "kind": "line", "generation": 2, "plane": "H2", "points": [e2, f2],
         "role": "construction", "title": "有限截线 e2f2", "description": "答案还必须在有限三角形内部。"},
        {"id": "circle-c2-r20", "kind": "circle", "generation": 2, "plane": "H2", "center": c2, "radius": 20,
         "geometry_line_id": "radius-20-circle", "role": "construction", "title": "以 c2 为心作 R20 圆", "description": "20 mm 是原题给定距离。"},
        {"id": "mark-d2-outside", "kind": "point", "generation": 2, "plane": "H2", "at": other["new_2d"],
         "point_name": "D_outside", "role": "construction", "title": "延长线上另一根：排除", "description": other["reason"]},
        {"id": "mark-d2", "kind": "point", "generation": 2, "plane": "H2", "at": selected["new_2d"],
         "point_name": "D", "role": "solution", "title": "内部交点 d2", "description": selected["reason"]},
        {"id": "c2d2-radius", "kind": "line", "generation": 2, "plane": "H2", "points": [c2, selected["new_2d"]],
         "role": "solution", "title": "真形内 c2d2=20", "description": "先在H2取得答案，再开始逆传。"},
    ]
    case["construction_sequence"] = [
        {"kind": "line", "id": "height-ef"}, {"kind": "point", "id": "E"}, {"kind": "point", "id": "F"},
        {"kind": "plane_change", "change_index": 1, "point_names": list("ABCEF")},
        {"kind": "plane_change", "change_index": 2, "point_names": list("ABCEF")},
        *({"kind": "paper", "id": key} for key in ("finite-e2f2", "circle-c2-r20", "mark-d2-outside", "mark-d2", "c2d2-radius")),
        *({"kind": "inverse_change", "inverse_index": i} for i in inverse_indices),
        {"kind": "point", "id": "D"}, {"kind": "line", "id": "radius-cd"},
    ]
    case["result_lines"] = ["radius-cd"]
    case["answer_summary"] = f"内部解 D={tuple(round(x, 6) for x in case['points']['D'])}；另一个圆交点位于 EF 延长线上，不能作为题目答案。"
    return case


def _rotation_matrix(axis, angle_degrees):
    x, y, z = _unit(axis)
    angle = math.radians(angle_degrees)
    c, s, t = math.cos(angle), math.sin(angle), 1 - math.cos(angle)
    return [[t*x*x+c, t*x*y-s*z, t*x*z+s*y],
            [t*x*y+s*z, t*y*y+c, t*y*z-s*x],
            [t*x*z-s*y, t*y*z+s*x, t*z*z+c]]


def _rotate(point, center, matrix):
    relative = _sub(point, center)
    return _add(center, [_dot(row, relative) for row in matrix])


def _rotation_branch(points, axis_point, axis_direction, angle, identifier, title):
    axis = _unit(axis_direction)
    matrix = _rotation_matrix(axis, angle)
    rotated = {name: _rotate(point, axis_point, matrix) for name, point in points.items()}
    arcs = []
    for name, point in points.items():
        center = _add(axis_point, _mul(_dot(_sub(point, axis_point), axis), axis))
        radius = math.dist(center, point)
        if radius < 1e-10:
            continue
        steps = max(16, math.ceil(abs(angle) / 3))
        arc = [_rotate(point, axis_point, _rotation_matrix(axis, angle * i / steps)) for i in range(steps + 1)]
        arcs.append({"point_name": name, "center": center, "radius": radius, "points": arc})
    return {"id": identifier, "title": title, "angle_degrees": angle,
            "matrix": matrix, "points": rotated, "arcs": arcs}


def _rotation_case(identifier):
    if identifier in ("ch3_fig_3_51b", "ch3_fig_3_67"):
        concept = identifier.endswith("51b")
        endpoint = "B" if concept else "C"
        points = ({"A": [-45, -35, 42], "B": [-19, -17, 10]} if concept else
                  {"A": [-35, -35, 36], "C": [-17, -23, 12]})
        d = _sub(points[endpoint], points["A"])
        angle = math.degrees(math.atan2(d[1], d[0]))
        axis, angles, branch_ids = [0, 0, 1], [180 - angle, -angle], ["left", "right"]
        pair, target, invariant, symbol = "VH", "V", 2, "alpha"
        title = "旋转概念 · 固定投影面求直线真长" if concept else "铅垂轴旋转一般线，求真长与 α"
        pages, figures = ([100, 101], ["3-51b"]) if concept else ([111, 112, 113], ["3-67a", "3-67b"])
        known = [f"一般线 A{endpoint} 的 V/H 两面投影。"]
        goal = f"固定投影面，将 A{endpoint} 旋转为正平线，求真长及对 H 倾角。"
        steps = ["过 A 作铅垂轴；其 H 投影积聚为 a。",
                 f"在 H 以 a 为心，将 {endpoint.lower()} 旋到过 a 的 X 平行线上，保留左右两分支。",
                 "另一面通过原点的 X 平行线与新对应线求交；图示选左支。",
                 "从 V 新投影读真长和 α；转角不是 α，圆轨迹半径不是线段真长。"]
    elif identifier == "ch3_ex_21":
        points = {"A": [-40, -45, 40], "B": [-22, -21, 16]}
        d = _sub(points["B"], points["A"])
        angle = math.degrees(math.atan2(d[2], d[0]))
        axis, angles, branch_ids = [0, 1, 0], [angle, angle + 180], ["right", "left"]
        pair, target, invariant, symbol, endpoint = "VH", "H", 1, "beta", "B"
        title, pages, figures = "例3-21 · 正垂轴旋转一般线求真长与 β", [113, 114], ["3-68"]
        known = ["一般线 AB 的 V/H 两面投影。"]
        goal = "绕过 A 的正垂轴，把 AB 转成水平线，求真长及对 V 倾角。"
        steps = ["以过 A 的正垂线为轴，所有点的 y 保持不变。",
                 "在 V 绕 a′ 将 a′b′ 转成 X 平行线，左右两支均保留。",
                 "从新 b1′ 引对应线，从原 b 作 X 平行线，交得 b1。",
                 "H 中 ab1 显示真长和 β，不能套用铅垂轴。"]
    elif identifier == "ch3_ex_22":
        points = {"A": [-40, -40, 44], "B": [-40, -40, 12], "C": [-16, -22, 22]}
        d = _sub(points["C"], points["A"])
        angle = math.degrees(math.atan2(d[1], d[0]))
        axis, angles, branch_ids = [0, 0, 1], [180 - angle, -angle], ["left", "right"]
        pair, target, invariant, symbol, endpoint = "VH", "V", 2, None, None
        title, pages, figures = "例3-22 · 绕铅垂边求铅垂面的真形", [114], ["3-69"]
        known = ["已知铅垂面 ABC，AB 恰为铅垂边；H 中 a=b。"]
        goal = "直接用 AB 为轴，转成正平面显示 ABC 真形。"
        steps = ["取已有铅垂边 AB 为旋转轴，A、B 均保持不动。",
                 "H 中以 ab 为心将 c 旋到过 ab 的 X 平行线上；记录左右两支。",
                 "由 c1 和原 c′ 的等高线求 c1′，连接 a′b′c1′。",
                 "逐边和面积核验真形；不能只检查单点旋转半径。"]
    elif identifier == "ch3_ex_23":
        points = {"A": [-40, -45, 40], "B": [-55, -33, 56], "C": [-15, -27, 64]}
        d = _sub(points["B"], points["A"])
        angle = math.degrees(math.atan2(d[1], d[2]))
        axis, angles, branch_ids = [1, 0, 0], [angle - 180, angle], ["down", "up"]
        pair, target, invariant, symbol, endpoint = "VW", "V", 0, None, None
        title, pages, figures = "例3-23 · V/W 中侧垂面旋转求真形", [114, 115], ["3-70"]
        known = ["侧垂面 ABC 在 V/W 中的两面投影；W 投影积聚为一条直线。"]
        goal = "绕过 A 的侧垂轴，把整个三角形旋成正平面，求真形。"
        steps = ["保持 V/W 不动，过 A 取侧垂轴，所有点各自的 x 不变。",
                 "在 W 以 a″ 为共同圆心，把 b″、c″用同一个转角转至 Z 平行线。",
                 "记录向上和向下两支；本例按教材图选择向下，禁止各点独立选支。",
                 "从新 W 点作 Z 垂线，与原 V 点的 Z 平行线相交，在 V 中连成真形。"]
    else:
        raise ValueError(f"unknown rotation fixture {identifier}")
    case = _new_case(identifier, title, pages, figures, points, list(points), pair=pair,
                     method="rotation", category="concept_demonstration" if identifier.endswith("51b") else None,
                     known=known, goal=goal, steps=steps)
    pivot = points["A"]
    branches = [_rotation_branch(points, pivot, axis, angle_value, branch_id, branch_id)
                for angle_value, branch_id in zip(angles, branch_ids)]
    selected = branches[0]
    point_map = {}
    for name, point in points.items():
        if math.dist(point, selected["points"][name]) < 1e-8:
            point_map[name] = name
        else:
            new_name = name + "1"
            point_map[name] = new_name
            _derived(case, new_name, selected["points"][name], result=True, dependencies=[name, "A"],
                     after_line=f"rotation-arc-{name.lower()}", description="绕同一真实轴按共同转角旋转，投影面固定。")
    case["rotation"] = {
        "projection_planes_fixed": True, "fixed_planes": list(pair),
        "axis_point": list(pivot), "axis_direction": axis,
        "angle_degrees": selected["angle_degrees"], "matrix": selected["matrix"],
        "selected_branch": selected["id"], "point_map": point_map,
        "branches": branches, "result_plane": target,
    }
    case["branches"] = [{"id": branch["id"], "accepted": True, "selected": index == 0,
                         "angle_degrees": branch["angle_degrees"], "points": branch["points"],
                         "reason": "整体同轴同角旋转的合法分支。"} for index, branch in enumerate(branches)]
    if len(points) == 2:
        _line(case, "given-line", ["A", endpoint], "given", f"已知一般线 A{endpoint}")
    else:
        _face(case, "given-abc", list("ABC"), "given", "已知三角形 ABC")
    radius = max((_norm(_sub(p, pivot)) for p in points.values()), default=10)
    axial_stations = [_dot(_sub(p, pivot), axis) for p in points.values()]
    margin = max(5.0, 0.2 * radius)
    axis_segment = [_add(pivot, _mul(min(axial_stations) - margin, axis)),
                    _add(pivot, _mul(max(axial_stations) + margin, axis))]
    _line(case, "rotation-axis", [], "construction", "固定的真实旋转轴", coordinates=axis_segment)
    for arc in selected["arcs"]:
        _line(case, f"rotation-arc-{arc['point_name'].lower()}", [], "construction",
              f"{arc['point_name']} 的空间圆弧轨迹", "圆心是原点在旋转轴上的垂足；轨迹位于垂直该轴的平面。", coordinates=arc["points"])
    if len(points) == 2:
        _line(case, "solution-rotated-line", ["A", point_map[endpoint]], "solution", "旋转后在目标面显示真长")
    else:
        _face(case, "solution-rotated-abc", [point_map[k] for k in "ABC"], "solution", "整体旋转后的三角形真形")
    system = standard_system(pair)
    for branch in branches:
        matrix = branch["matrix"]
        _check(case, f"{branch['id']} 矩阵行列式", _dot(matrix[0], _cross(matrix[1], matrix[2])), 1)
        _check(case, f"{branch['id']} 矩阵正交", [[_dot(a, b) for b in matrix] for a in matrix],
               [[1, 0, 0], [0, 1, 0], [0, 0, 1]])
        for name in points:
            _check(case, f"{branch['id']} {name} 轴向坐标不变", branch["points"][name][invariant], points[name][invariant])
        for a, b in combinations(points, 2):
            _check(case, f"{branch['id']} 保持 {a}{b} 长度", math.dist(branch["points"][a], branch["points"][b]), math.dist(points[a], points[b]))
            _check(case, f"{branch['id']} {target} 投影显示 {a}{b} 真长",
                   math.dist(system.project(target, branch["points"][a]), system.project(target, branch["points"][b])),
                   math.dist(points[a], points[b]))
        for arc in branch["arcs"]:
            error = max(abs(math.dist(p, arc["center"]) - arc["radius"]) for p in arc["points"])
            _check(case, f"{branch['id']} {arc['point_name']} 圆轨迹半径保持", error, 0)
        if len(points) == 3:
            coordinates2 = [system.project(target, branch["points"][name]) for name in "ABC"]
            _check(case, f"{branch['id']} 新投影面积反映真值", _area2(*coordinates2), _area3(*(points[name] for name in "ABC")))
    if len(points) == 2:
        delta, length = _sub(points[endpoint], points["A"]), math.dist(points["A"], points[endpoint])
        angle = math.degrees(math.asin(abs(delta[invariant]) / length))
        case["measurements"].update(true_length=length, angle_degrees=angle, angle_symbol=symbol)
        case["answer_summary"] = f"投影面固定，所选旋转角为 {selected['angle_degrees']:.6f}°；原线真长 {length:.6f}，{symbol}={angle:.6f}°。两旋转分支的真长和倾角相同。"
        if invariant == 2:
            # The concept cone is represented by real generating segments,
            # not a screen-space camera or a raster illustration.
            arc = next(item for item in selected["arcs"] if item["point_name"] == endpoint)
            case["rotation"]["swept_generators"] = [[list(pivot), list(p)] for p in arc["points"][::max(1, len(arc["points"]) // 12)]]
    else:
        true_area = _area3(*(points[name] for name in "ABC"))
        case["measurements"]["true_area"] = true_area
        case["answer_summary"] = f"所有顶点按同一矩阵旋转，{target} 新投影显示真形；自拟三角形的真面积为 {true_area:.6f}。"
    case["forward_points"] = list(points)
    case["solution_in_system"] = {"generation": 0, "plane": target, "point_names": case["result_points"],
                                   "description": "固定初始投影面，由主动刚体旋转产生新点；没有换面。"}
    case["result_lines"] = [item["id"] for item in case["lines"] if item["role"] == "solution"]
    return case


def _direct_metric(letter):
    vertical_face = {"A": [-50, -45, 48], "B": [-50, -45, 8], "C": [-10, -25, 8], "D": [-10, -25, 48]}
    settings = {
        "a": ("水平两点的真距", {"A": [-45, -40, 25], "B": [-15, -10, 25]},
              "A、B同高，AB为水平线。", "从 H 投影直接读两点距离。"),
        "b": ("点到铅垂线的真距", {"A": [-40, -35, 8], "B": [-40, -35, 50], "M": [-10, -10, 28]},
              "AB铅垂，M在线外；H中a=b。", "从 H 中 m 到积聚点 ab 的距离求点线真距。"),
        "c": ("一线铅垂时两交叉线的真距", {"A": [-45, -35, 5], "B": [-45, -35, 60], "C": [-20, -55, 12], "D": [-5, -10, 42]},
              "AB铅垂，与CD交叉。", "在 H 中从 ab 向 cd 作垂线，求两线公垂距。"),
        "d": ("点到铅垂面的真距", {**vertical_face, "M": [-15, -55, 30]},
              "ABCD铅垂，H中积聚为直线；M在面外。", "在 H 中从 m 向平面积聚线作垂线。"),
        "e": ("两水平射线的真实夹角", {"A": [-55, -30, 25], "B": [-30, -30, 25], "C": [-15, -10, 25]},
              "BA、BC相交于B且均为水平线。", "在 H 中读取题设两射线的真实角，不丢弃钝角分支。"),
        "f": ("水平线与铅垂面的真实夹角", {**vertical_face, "M": [-30, -35, 25], "N": [-5, -45, 25]},
              "MN水平，在M穿过铅垂面ABCD。", "在 H 中由 mn 与平面积聚线的锐角读取线面倾角。"),
        "g": ("两铅垂面的真实二面角", {"A": [-60, -30, 45], "B": [-60, -30, 5], "C": [-30, -30, 5],
                                            "D": [-30, -30, 45], "E": [-10, -5, 45], "F": [-10, -5, 5]},
              "两铅垂面ABCD/CDEF共用铅垂边CD。", "在 H 中读取两指定面内半射线的二面角。"),
    }
    title, points, known, goal = settings[letter]
    case = _new_case(f"ch3_fig_3_63{letter}", f"图3-63{letter} · {title}", [108], [f"3-63{letter}"],
                     points, list(points), method="direct_metric", category="direct_metric_illustration",
                     known=[known, "原图已经位于能直接度量的特殊位置，不额外虚构一般位置或换面轴。"],
                     goal=goal, steps=["确认题设的特殊位置关系及积聚投影。", goal, "用同一空间几何的距离或角度核验。"])
    system = standard_system("VH")
    if letter == "a":
        _line(case, "given-ab", ["A", "B"], "given", "水平线 AB")
        length = math.dist(points["A"], points["B"])
        _check(case, "两点同高", points["A"][2], points["B"][2])
        _check(case, "H中两点距为真距", math.dist(system.project("H", points["A"]), system.project("H", points["B"])), length)
        case["measurements"]["distance"] = length
    elif letter == "b":
        k = [points["A"][0], points["A"][1], points["M"][2]]
        _derived(case, "K", k, result=True, dependencies=["A", "B", "M"], after_line="solution-mk", description="AB上与M同高的垂足。")
        _line(case, "given-ab", ["A", "B"], "given", "铅垂线 AB")
        _line(case, "solution-mk", ["M", "K"], "solution", "水平公垂线 MK")
        case['lines'][-1]['orthographic_feet'] = dict(source='top', points=[dict(name='K', level='M')])
        distance = math.dist(points["M"], k)
        _check(case, "H中AB积聚", math.dist(system.project("H", points["A"]), system.project("H", points["B"])), 0)
        _check(case, "H点点距等于点线真距", math.dist(system.project("H", points["M"]), system.project("H", k)), distance)
        _check(case, "MK垂直AB", _dot(_sub(points["M"], k), _sub(points["B"], points["A"])), 0)
        case["measurements"]["distance"] = distance
    elif letter == "c":
        cd = _sub(points["D"], points["C"])
        fraction = _dot(_sub(points["A"][:2], points["C"][:2]), cd[:2]) / _dot(cd[:2], cd[:2])
        n = _add(points["C"], _mul(fraction, cd))
        k = [points["A"][0], points["A"][1], n[2]]
        _derived(case, "N", n, result=True, dependencies=list("ABCD"), after_line="solution-kn", description="H中垂足回到CD得到N。")
        _derived(case, "K", k, result=True, dependencies=["A", "B", "N"], after_line="solution-kn", description="AB上与N同高的K。")
        _line(case, "given-ab", ["A", "B"], "given", "铅垂线 AB")
        _line(case, "given-cd", ["C", "D"], "given", "与AB交叉的CD")
        _line(case, "solution-kn", ["K", "N"], "solution", "两线公垂线 KN")
        case['lines'][-1]['orthographic_feet'] = dict(source='top', points=[dict(name='N', edge='given-cd'), dict(name='K', level='N')])
        common = _cross(_sub(points["B"], points["A"]), cd)
        expected = abs(_dot(_sub(points["C"], points["A"]), common)) / _norm(common)
        _check(case, "KN同时垂直AB和CD", [_dot(_sub(n, k), _sub(points["B"], points["A"])), _dot(_sub(n, k), cd)], [0, 0])
        _check(case, "H公垂距等于空间交叉线距离", math.dist(system.project("H", n), system.project("H", k)), expected)
        case["measurements"]["distance"] = expected
    elif letter == "d":
        normal = _normal(points["A"], points["B"], points["C"])
        signed = _dot(_sub(points["M"], points["A"]), normal)
        k = _sub(points["M"], _mul(signed, normal))
        _derived(case, "K", k, result=True, dependencies=list("ABCDM"), after_line="solution-mk", description="H中垂足与M保持同高，回到铅垂面得到K。")
        _face(case, "given-abcd", list("ABCD"), "given", "铅垂面 ABCD")
        _line(case, "solution-mk", ["M", "K"], "solution", "点面垂线 MK")
        case['lines'][-1]['orthographic_feet'] = dict(source='top', points=[dict(name='K', level='M')])
        _check(case, "面法向水平", normal[2], 0)
        _check(case, "K与M同高", k[2], points["M"][2])
        _check(case, "H垂距为点面真距", math.dist(system.project("H", points["M"]), system.project("H", k)), abs(signed))
        case["measurements"]["distance"] = abs(signed)
    elif letter == "e":
        _line(case, "given-ba", ["B", "A"], "given", "指定射线 BA")
        _line(case, "given-bc", ["B", "C"], "given", "指定射线 BC")
        angle = _angle(_sub(points["A"], points["B"]), _sub(points["C"], points["B"]))
        h = {key: system.project("H", value) for key, value in points.items()}
        _check(case, "H投影保留指定射线角", _angle(_sub(h["A"], h["B"]), _sub(h["C"], h["B"])), angle)
        _check(case, "三点同高", [points[k][2] for k in "ABC"], [25, 25, 25])
        case["measurements"].update(angle_degrees=angle, supplement_degrees=180-angle)
    elif letter == "f":
        _face(case, "given-abcd", list("ABCD"), "given", "铅垂面 ABCD")
        _line(case, "given-mn", ["M", "N"], "given", "穿过面内 M 的水平线 MN")
        normal = _normal(points["A"], points["B"], points["C"])
        direction = _sub(points["N"], points["M"])
        angle = math.degrees(math.asin(abs(_dot(_unit(direction), normal))))
        line_h = _sub(system.project("H", points["N"]), system.project("H", points["M"]))
        face_h = _sub(system.project("H", points["C"]), system.project("H", points["B"]))
        _check(case, "M在支持平面内", _dot(_sub(points["M"], points["A"]), normal), 0)
        _check(case, "MN水平", direction[2], 0)
        _check(case, "H锐夹角反映线面倾角", _acute_angle(line_h, face_h), angle)
        case["measurements"]["angle_degrees"] = angle
    else:
        for names in ("ABCD", "CDEF"):
            _face(case, f"given-{names.lower()}", list(names), "given", f"铅垂面 {names}")
            _check(case, f"{names}铅垂", _normal(*(points[k] for k in names[:3]))[2], 0)
        ray_a, ray_e = _sub(points["A"], points["D"]), _sub(points["E"], points["D"])
        angle = _angle(ray_a, ray_e)
        a2, d2, e2 = (system.project("H", points[k]) for k in ("A", "D", "E"))
        _check(case, "公共边CD在H中积聚", math.dist(system.project("H", points["C"]), d2), 0)
        _check(case, "H中内角为二面角", _angle(_sub(a2, d2), _sub(e2, d2)), angle)
        case["measurements"].update(dihedral_degrees=angle, supplement_degrees=180-angle)
    case["answer_summary"] = "原图已处于可直接度量的特殊位置，无需换面；" + "，".join(f"{name}={value:.6f}" for name, value in case["measurements"].items()) + "（自拟参数计算值）。"
    case["forward_points"] = list(case["given_points"])
    case["result_lines"] = [item["id"] for item in case["lines"] if item["role"] == "solution"]
    return case


def _finalize(case):
    """Supply explicit disclosure defaults only for fully known forward tasks."""
    if "forward_points" not in case:
        # D on BC in figures 3-58/62 is constructed BEFORE the plane change.
        helpers = [name for name in case["point_methods"] if name not in case["result_points"]]
        case["forward_points"] = list(case["given_points"]) + helpers
    case.setdefault("result_lines", [line["id"] for line in case["lines"] if line["role"] == "solution"])
    if case["plane_changes"] and "solution_in_system" not in case:
        final = case["plane_changes"][-1]
        case["solution_in_system"] = {"generation": final["system"]["generation"], "plane": final["new_name"],
                                       "point_names": list(case["given_points"]),
                                       "description": "给定几何按逐轮换面后在此体系直接反映目标性质。"}
    if case["plane_changes"] and "construction_sequence" not in case:
        sequence = []
        for line in case["lines"]:
            if line["role"] == "construction":
                sequence.append({"kind": "line", "id": line["id"]})
                for name, method in case["point_methods"].items():
                    if method.get("after_line") == line["id"]:
                        sequence.append({"kind": "point", "id": name})
        sequence += [{"kind": "plane_change", "change_index": record["change_index"],
                      "point_names": list(case["forward_points"])} for record in case["plane_changes"]]
        case["construction_sequence"] = sequence
    return case


def build_transform_case(identifier):
    """Return one fresh, source-labelled fixture. Unknown IDs are errors."""
    if identifier not in CASE_IDS:
        raise ValueError(f"unknown chapter-three transformation case: {identifier}")
    if identifier in ("ch3_fig_3_52", "ch3_ex_13", "ch3_ex_14"):
        result = _line_true_length(identifier)
    elif identifier in ("ch3_fig_3_51a", "ch3_fig_3_59", "ch3_ex_16"):
        result = _single_true_shape(identifier)
    elif identifier in ("ch3_fig_3_56", "ch3_fig_3_57"):
        result = _line_to_point(identifier)
    elif identifier in ("ch3_fig_3_58", "ch3_fig_3_62"):
        result = _general_plane(identifier)
    elif identifier == "ch3_ex_15":
        result = _inverse_depth()
    elif identifier == "ch3_ex_17":
        result = _equilateral()
    elif identifier == "ch3_ex_18":
        result = _point_plane_distance()
    elif identifier == "ch3_ex_19":
        result = _hopper_dihedral()
    elif identifier == "ch3_ex_20":
        result = _constrained_triangle_point()
    elif identifier.startswith("ch3_fig_3_63"):
        result = _direct_metric(identifier[-1])
    else:
        result = _rotation_case(identifier)
    return _finalize(result)


def transform_cases():
    """All 27 tasks, in source-figure order; numbered examples occur once."""
    return [build_transform_case(identifier) for identifier in CASE_IDS]
