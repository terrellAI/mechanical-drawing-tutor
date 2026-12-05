#!/usr/bin/env python3
"""Executable constructions for 机械制图 第7版 solved examples 3-1..3-12.

Coordinates are authored fixtures, not dimensions measured from the scan.
Book ratios, angles and distances are retained explicitly. All calculations
use world x right, y back, z up, with V:y=0 and H:z=0. Geometry roles and point
dependencies let a renderer distinguish initial givens from later answers.
"""

from __future__ import annotations

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE

from copy import deepcopy
import math

from projection_foundations import line_relation, orthogonal_project


CASE_IDS = tuple(f"ch3_ex_{i:02d}" for i in range(1, 13))
_EPS = 1e-8


def _sub(a, b):
    return [x-y for x, y in zip(a, b)]


def _add(a, b):
    return [x+y for x, y in zip(a, b)]


def _scale(a, factor):
    return [factor*x for x in a]


def _dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def _cross(a, b):
    return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]


def _norm(a):
    return math.sqrt(_dot(a, a))


def _unit(a):
    length = _norm(a)
    if length <= _EPS:
        raise ValueError("A nonzero construction direction is required")
    return _scale(a, 1/length)


def _at(a, b, fraction):
    return _add(a, _scale(_sub(b, a), fraction))


def _normal(points):
    return _unit(_cross(_sub(points[1], points[0]), _sub(points[2], points[0])))


def _line_residual(point, a, b):
    return _norm(_cross(_sub(point, a), _sub(b, a)))/math.dist(a, b)


def _plane_residual(point, polygon):
    return abs(_dot(_sub(point, polygon[0]), _normal(polygon)))


def _inside(point, polygon):
    n = _normal(polygon)
    values = [_dot(_cross(_sub(b, a), _sub(point, a)), n)
              for a, b in zip(polygon, polygon[1:]+polygon[:1])]
    return _plane_residual(point, polygon) < _EPS and min(values) >= -_EPS


def _intersection(a, b, c, d):
    result = line_relation(a, b, c, d)
    if result["kind"] != "intersecting":
        raise RuntimeError(f"Expected a unique construction intersection: {result}")
    return list(result["point"])


def _near(name, measured, expected=0., tolerance=_EPS):
    return {"name": name, "measured": measured, "expected": expected,
            "passed": bool(abs(measured-expected) <= tolerance*max(1., abs(expected)))}


def _equal(name, measured, expected):
    return {"name": name, "measured": measured, "expected": expected, "passed": bool(measured == expected)}


def _line(identifier, points, role, title, description):
    return {"id": identifier, "points": [list(p) for p in points], "role": role,
            "title": title, "description": description}


def _face(identifier, points, role, title, description):
    return {"id": identifier, "points": [list(p) for p in points], "role": role,
            "title": title, "description": description}


def _patch(center, u, v, half_u, half_v):
    u, v = _unit(u), _unit(v)
    return [_add(center, _add(_scale(u, su*half_u), _scale(v, sv*half_v)))
            for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def _method(description, depends_on, after_line):
    return {"description": description, "depends_on": list(depends_on), "after_line": after_line}


_META = {
    1: {"title": "例3-1：按3∶2内分线段", "source_pages": [74, 75], "source_figures": ["3-15a", "3-15b"],
        "known": ["已知线段AB的正面、水平投影。", "C满足AC∶CB=3∶2。"],
        "goal": "作内分点C的两面投影。", "book_numeric_givens": [{"name": "AC:CB", "value": [3, 2], "unit": "ratio"}],
        "solution_steps": ["从A的水平投影作辅助射线，沿射线取5个等长单位。", "连接第5份点与B，通过第3份点作其平行线，与AB交于C。", "由C的水平投影沿对应投射线求正面投影；两图的分割比相同。"]},
    2: {"title": "例3-2：由真长与两倾角反求投影", "source_pages": [76, 77], "source_figures": ["3-18a", "3-18b"],
        "known": ["已知A的两面投影和AB真长；本测试自拟真长40 mm。", "教材给定alpha=30°、beta=45°，从A到B向右、向后、向下。"],
        "goal": "由真长、倾角与方向条件求B及AB两面投影。", "book_numeric_givens": [{"name": "alpha", "value": 30, "unit": "degree"}, {"name": "beta", "value": 45, "unit": "degree"}],
        "solution_steps": ["以给定真长为直径作圆，从同一端点作30°、45°射线并连接另一端点，利用圆周直角求两个投影长及两项距离差。", "在H图以a为圆心、水平投影长为半径作圆弧，与向后距离差条件线相交；选择位于a右侧的b。", "由向下高度差确定b′所在高度，再按同一点对应关系完成AB两面投影。", "用空间有向分量核验真长和两倾角；辅助直径圆位于H作图面，不是被求空间线段。"]},
    3: {"title": "例3-3：两侧平线的相对位置", "source_pages": [80, 81], "source_figures": ["3-20a", "3-20b", "3-20c"],
        "known": ["AB、CD均为侧平线，各自在前俯两图都呈投射线方向。", "两侧平线有左右间距，因而不可能相交。"],
        "goal": "用教材的三种方法判定两线平行还是交叉。", "book_numeric_givens": [],
        "solution_steps": ["解法一：补出侧面投影，比较a″b″与c″d″的方向。", "解法二：连接AD、BC，检验两条连接线是否在同一点相交，从而检验四点共面。", "解法三：先核对前后、上下指向，再比较两线正面与水平投影的有向长度比。", "三种方法都得到本题AB平行CD；不能只凭前俯两图分别平行。"]},
    4: {"title": "例3-4：投影交叉不等于空间相交", "source_pages": [81, 82], "source_figures": ["3-21"],
        "known": ["已知AB、CD的两面投影，前图相交；图示AB侧平、CD水平。"],
        "goal": "判断前图交点是否代表同一个空间点。", "book_numeric_givens": [],
        "solution_steps": ["把前图交点视为AB上的E投影，按分割比例求E的水平投影。", "比较E与CD上拥有同一前图投影的点F；F是本测试补充的辅助命名。", "两点深度不同，故两线为空间异面线。"]},
    5: {"title": "例3-5：水平线横截三条特殊直线", "source_pages": [82], "source_figures": ["3-22"],
        "known": ["AB侧平、CD正垂、EF铅垂，给出它们的两面投影。", "水平线MN依次与三线相交于M、S、T；N在V面之前6 mm。"],
        "goal": "作M、S、T及满足深度条件的N，完成MN。", "book_numeric_givens": [{"name": "N在V前的距离", "value": 6, "unit": "mm"}],
        "solution_steps": ["CD的积聚正投影确定MN的高度，在这个高度分别求AB上的M、EF上的T。", "连接M、T，并与CD求得S；M、S、T同高共线。", "将MT延长，与V前6 mm的水平位置线相交得N，再完成MN两面投影。"]},
    6: {"title": "例3-6：点到正平线的垂足和真距", "source_pages": [83], "source_figures": ["3-24"],
        "known": ["已知点C和正平线AB；AB平行V面。"], "goal": "求垂足D以及C到AB的真实距离。", "book_numeric_givens": [],
        "solution_steps": ["在正面投影中作c′d′垂直a′b′，由d′回传到ab求d。", "连接C、D得到空间垂线。", "在H作图面以cd为一条直角边，过c作垂线并量取C、D高度差得到c₀。", "连接dc₀；该平面直角三角形的斜边直接给出CD真长。c₀是辅助展开点，不是新的物点。"]},
    7: {"title": "例3-7：异面两线的公垂线", "source_pages": [83, 84], "source_figures": ["3-25a", "3-25b"],
        "known": ["AB为铅垂线，CD为非铅垂的一般线；两线交叉。"], "goal": "求公垂线EF和两线之间的距离。", "book_numeric_givens": [],
        "solution_steps": ["在水平图中由积聚点a=b作ef垂直cd，交得f。", "由f沿对应线求CD上的F。", "从F作水平线到AB，得到E；EF水平且同时垂直AB、CD，俯图ef直接反映真距。"]},
    8: {"title": "例3-8：判断点是否在平面上", "source_pages": [90], "source_figures": ["3-32"],
        "known": ["已知三角形ABC和点D的两面投影。"], "goal": "用平面内直线检验D是否属于平面ABC。", "book_numeric_givens": [],
        "solution_steps": ["连接A、D的同面投影并延长，与BC同面投影分别求交。", "检验两幅图的交点是否对应同一个空间点E。", "本题E同时位于BC和AD上，AE位于平面ABC，故D在平面ABC上。"]},
    9: {"title": "例3-9：平面上取指定高度和深度的点", "source_pages": [90, 91], "source_figures": ["3-33"],
        "known": ["已知共面四边形ABCD的两面投影。", "K在H面之上10 mm，在V面之前15 mm。"],
        "goal": "在有限四边形内作满足两项距离条件的K。", "book_numeric_givens": [{"name": "K在H上", "value": 10, "unit": "mm"}, {"name": "K在V前", "value": 15, "unit": "mm"}],
        "solution_steps": ["先在平面内作z=10 mm的水平线EF，E、F分别由AB、CD求得。", "在EF上与y=-15 mm的位置线求交，得到K。", "由同一空间K生成前俯投影，核验平面归属及两项距离。"]},
    10: {"title": "例3-10：三个特殊平面子问", "source_pages": [91, 92], "source_figures": ["3-35a", "3-35b", "3-35c"],
        "known": ["已知点A、B及直线CD两面投影。", "子问b要求过B的正垂面对H倾角为45°。"],
        "goal": "分别过A作正平面、过B作两支45°正垂面、过CD作铅垂面。", "book_numeric_givens": [{"name": "正垂面对H倾角alpha", "value": 45, "unit": "degree"}],
        "solution_steps": ["子问a：过a作平行X的积聚线P_H，得到过A的正平面P。", "子问b：过b′作与X成+45°的积聚线，得到正垂面Q。", "子问b：保留另一条-45°积聚线，得到不同的正垂面R；本子问恰有两个解。", "子问c：延长非积聚的cd作为S_H，得到过CD的唯一铅垂面S。"]},
    11: {"title": "例3-11：过点作两种平行平面", "source_pages": [98], "source_figures": ["3-46"],
        "known": ["已知A、直线BC及铅垂面DEFG两面投影。"], "goal": "子问a过A作正垂面P平行BC；子问b过A作Q平行DEFG。", "book_numeric_givens": [],
        "solution_steps": ["子问a：过a′作P_V平行b′c′，表示通过A且平行BC的正垂面P。", "子问b：过a作Q_H平行DEFG的H积聚线，表示通过A且平行DEFG的铅垂面Q。", "分别检验点归属、特殊面方向及空间平行关系，不只比较图上线的平行。"]},
    12: {"title": "例3-12：点到正垂面的法线和真距", "source_pages": [99], "source_figures": ["3-49"],
        "known": ["已知A和正垂面BCDE；其V投影积聚为线。"], "goal": "求AF垂直BCDE、垂足F及点面真实距离。", "book_numeric_givens": [],
        "solution_steps": ["AF必须平行V；在俯图中先确定af平行X的方向。", "在前图中过a′作垂直平面积聚线的a′f′，再由f′回传到af求f。", "连接同一空间A、F；由于AF为正平线，前图a′f′直接反映真距。"]},
}


def _finish(number, points, given, result, lines, faces, checks, methods, answer, *, sequence=None, note=""):
    case = deepcopy(_META[number])
    case.update(id=f"ch3_ex_{number:02d}", example_number=f"3-{number}",
                points={name: [float(v) for v in point] for name, point in points.items()},
                given_points=list(given), result_points=list(result), lines=lines, faces=faces,
                checks=checks, point_methods=methods, answer_summary=answer,
                parameter_note="各点坐标及未标注边长为自拟测试参数，未从扫描示意图量取；教材给定的比值、角度和距离另列保留。世界坐标x右、y后、z上。"+note,
                views=["front", "top", "left"] if number == 3 else ["front", "top"])
    if sequence is not None:
        case["construction_sequence"] = sequence
    failed = [item for item in checks if not item["passed"]]
    if failed:
        raise RuntimeError(f"Textbook example 3-{number} failed geometry verification: {failed}")
    if set(points) != set(given) | set(result) or set(given) & set(result):
        raise RuntimeError("Given/result point ownership is incomplete or overlapping")
    if set(methods) != set(result):
        raise RuntimeError("Every result point needs an explicit construction method")
    return case


def _case_01():
    a, b = [-52., -43., 9.], [-17., -12., 49.]
    c = _at(a, b, 3/5)
    ray_unit = [5., -2., 0.]
    r3, r5 = _add(a, _scale(ray_unit, 3)), _add(a, _scale(ray_unit, 5))
    lines = [_line("given_AB", [a, b], "given", "已知AB", "线段AB是题目给定。"),
             _line("division_ray", [a, r5], "construction", "从A作辅助射线", "在水平投影中选择不与ab共线的辅助方向。")]
    tick = _scale(_unit([2., 5., 0.]), .6)
    for i in range(1, 6):
        p = _add(a, _scale(ray_unit, i))
        lines.append(_line(f"unit_tick_{i}", [_sub(p, tick), _add(p, tick)], "construction", f"辅助射线第{i}份", "沿射线取得等长单位，建立3份与2份的比例。"))
    lines += [_line("division_diagonal", [r5, b], "construction", "连接第5份点与B", "建立过第3份点所要平行的方向。"),
              _line("division_parallel", [r3, c], "construction", "过第3份点作平行线", "与已知AB相交得到C；再把C回传到另一投影。")]
    checks = [_near("C_on_AB_mm", _line_residual(c, a, b)), _near("AC_to_CB", math.dist(a, c)/math.dist(c, b), 1.5),
              _near("division_parallel_cross", _norm(_cross(_sub(c, r3), _sub(b, r5))))]
    return _finish(1, {"A": a, "B": b, "C": c}, "AB", "C", lines, [], checks,
                   {"C": _method("辅助平行线与AB交得C，AC:CB=3:2。", "AB", "division_parallel")}, "C为AB内的3/5分点，AC∶CB=3∶2。")


def _case_02():
    a, length, alpha, beta = [-55., -50., 45.], 40., math.radians(30), math.radians(45)
    dy, dz = length*math.sin(beta), -length*math.sin(alpha)
    dx = math.sqrt(length*length-dy*dy-dz*dz)
    b = _add(a, [dx, dy, dz])
    h_foot, v_foot = [b[0], b[1], a[2]], [b[0], a[1], b[2]]
    # The source's diameter-circle construction is a genuine planar drawing,
    # separate from the object AB. Its placement on H is arbitrary, its lengths
    # and angles are not. The two chord triangles have the same diameter L.
    diameter_start, diameter_end = [-112., -38., 0.], [-72., -38., 0.]
    circle_center = _at(diameter_start, diameter_end, .5)
    circle = [_add(circle_center, [length/2*math.cos(i*math.tau/96), length/2*math.sin(i*math.tau/96), 0.]) for i in range(97)]
    alpha_corner = _add(diameter_start, [length*math.cos(alpha)**2, -length*math.cos(alpha)*math.sin(alpha), 0.])
    beta_corner = _add(diameter_start, [length*math.cos(beta)**2, length*math.cos(beta)*math.sin(beta), 0.])
    a_h = [a[0], a[1], 0.]
    radius = length*math.cos(alpha)
    target_angle = math.atan2(dy, dx)
    arc_angles = sorted({i*math.pi/80 for i in range(41)} | {target_angle})
    projection_arc = [_add(a_h, [radius*math.cos(theta), radius*math.sin(theta), 0.]) for theta in arc_angles]
    lines = [_line("length_diameter", [diameter_start, diameter_end], "given", "已知真长L的辅助量取线", "将题目给定的真长放在H作图面，作为辅助圆的直径；位置是自拟排图位置。"),
             _line("length_diameter_circle", circle, "construction", "以真长L为直径作圆", "圆周上的角为直角，用于按给定倾角反求投影长度和距离差。"),
             _line("alpha_projection_chord", [diameter_start, alpha_corner], "construction", "作30°射线与圆求交", "这条弦长为水平投影长度L cos(30°)。"),
             _line("alpha_difference_chord", [alpha_corner, diameter_end], "construction", "连接另一端点取得高度差", "与前弦垂直；长度为L sin(30°)，即A、B的高度差绝对值。"),
             _line("beta_projection_chord", [diameter_start, beta_corner], "construction", "作45°射线与圆求交", "另一条弦长为正面投影长度L cos(45°)。"),
             _line("beta_difference_chord", [beta_corner, diameter_end], "construction", "连接另一端点取得前后差", "与45°弦垂直；长度为L sin(45°)，用于向后定位B。"),
             _line("top_projection_length_arc", projection_arc, "construction", "以a为圆心量取水平投影长", "在H图画位于a右后方的圆弧，半径采用直径圆已求出的ab长度。"),
             _line("top_depth_locus", [[a[0]-3, b[1], 0], [a[0]+length, b[1], 0]], "construction", "作向后的深度条件线", "与圆弧的右侧交点给出b；未选向左的另一圆交点。"),
             _line("front_height_locus", [[a[0]-3, 0, b[2]], [a[0]+length, 0, b[2]]], "construction", "作向下的高度条件线", "在V图以已求出的高度差确定b′所在水平线，再保持与b的同一点对应。"),
             _line("horizontal_component", [a, h_foot], "construction", "核验水平长度分量", "由L cos(alpha)得到水平长度；此空间水平边与俯投影等长。"),
             _line("height_difference", [h_foot, b], "construction", "按向下条件取高度差", "高度差的绝对值为L sin(alpha)，方向向下。"),
             _line("front_component", [a, v_foot], "construction", "正面投影长度分量", "由L cos(beta)得到正平分量，核验前投影长度。"),
             _line("depth_difference", [v_foot, b], "construction", "按向后条件取深度差", "前后距离差为正的L sin(beta)。"),
             _line("solution_AB", [a, b], "solution", "完成AB", "由三项有向分量得到唯一B，并绘出AB。")]
    d = _sub(b, a)
    checks = [_near("true_length_mm", _norm(d), length), _near("alpha_degrees", math.degrees(math.asin(abs(d[2])/_norm(d))), 30),
              _near("beta_degrees", math.degrees(math.asin(abs(d[1])/_norm(d))), 45),
              _equal("right_back_down", [d[0] > 0, d[1] > 0, d[2] < 0], [True, True, True]),
              _near("H_projection_mm", math.hypot(d[0], d[1]), length*math.cos(alpha)),
              _near("V_projection_mm", math.hypot(d[0], d[2]), length*math.cos(beta)),
              _near("diameter_circle_max_radius_error_mm", max(abs(math.dist(sample, circle_center)-length/2) for sample in circle)),
              _near("alpha_inscribed_right_angle_dot", _dot(_sub(diameter_start, alpha_corner), _sub(diameter_end, alpha_corner))),
              _near("beta_inscribed_right_angle_dot", _dot(_sub(diameter_start, beta_corner), _sub(diameter_end, beta_corner))),
              _near("alpha_chord_projection_mm", math.dist(diameter_start, alpha_corner), math.hypot(dx, dy)),
              _near("alpha_chord_height_mm", math.dist(diameter_end, alpha_corner), abs(dz)),
              _near("beta_chord_projection_mm", math.dist(diameter_start, beta_corner), math.hypot(dx, dz)),
              _near("beta_chord_depth_mm", math.dist(diameter_end, beta_corner), abs(dy)),
              _near("b_on_projection_arc_mm", min(math.dist(sample, [b[0], b[1], 0]) for sample in projection_arc))]
    return _finish(2, {"A": a, "B": b}, "A", "B", lines, [], checks,
                   {"B": _method("先由直径圆作出投影长度与距离差，再用圆弧/距离条件线并按向右、向后、向下分支求B。", "A", "solution_AB")},
                   f"B=({b[0]:.6g},{b[1]:.6g},{b[2]:.6g})；AB=40 mm，alpha=30°，beta=45°。", note="40 mm真长是本fixture自拟值，教材仅以图示长度给出；H上的直径圆是作图工具，其平移位置没有物体坐标含义。")


def _case_03():
    a, b = [-52., -48., 48.], [-52., -20., 10.]
    c = [-22., -44., 42.]
    d = _add(c, _scale(_sub(b, a), .7))
    diagonal = line_relation(a, d, b, c)
    ab, cd = _sub(b, a), _sub(d, c)
    side_cross = ab[1]*cd[2]-ab[2]*cd[1]
    ratio1, ratio2 = ab[2]/ab[1], cd[2]/cd[1]
    lines = [_line("given_AB", [a, b], "given", "已知侧平线AB", "AB的x坐标恒定。"),
             _line("given_CD", [c, d], "given", "已知侧平线CD", "CD位于另一侧平面，与AB有左右间距。"),
             _line("diagonal_AD", [a, d], "construction", "解法二：连接AD", "与BC共同检验四点共面。"),
             _line("diagonal_BC", [b, c], "construction", "解法二：连接BC", "两连接线在同一三维点相交，支持四点共面。")]
    checks = [_equal("spatial_relation", line_relation(a, b, c, d)["kind"], "parallel"),
              _near("third_view_parallel", abs(side_cross)), _equal("diagonal_coplanarity", diagonal["kind"], "intersecting"),
              _near("directed_projection_ratio", ratio1, ratio2),
              _equal("matching_depth_height_direction", [ab[1]*cd[1] > 0, ab[2]*cd[2] > 0], [True, True])]
    return _finish(3, dict(zip("ABCD", (a, b, c, d))), "ABCD", [], lines, [], checks, {},
                   "AB与CD平行：侧图方向一致，连接线AD/BC相交，有向投影比例相同。")


def _case_04():
    a, b, c, d = [-45., -50., 10.], [-45., -15., 50.], [-60., -50., 32.], [-15., -20., 32.]
    t = (c[2]-a[2])/(b[2]-a[2])
    e = _at(a, b, t)
    f = _at(c, d, (e[0]-c[0])/(d[0]-c[0]))
    lines = [_line("given_AB", [a, b], "given", "已知AB", "AB为侧平线。"), _line("given_CD", [c, d], "given", "已知CD", "CD为水平线。"),
             _line("locate_E_by_ratio", [a, e], "construction", "按前图分割比定位E", "从前图交点得到AB上的同一分割参数，再求水平投影。"),
             _line("front_projector_EF", [e, f], "construction", "比较重影点的前后位置", "E和辅助点F有相同前图投影，但它们在不同深度。")]
    checks = [_equal("spatial_relation", line_relation(a, b, c, d)["kind"], "skew"),
              _near("E_on_AB_mm", _line_residual(e, a, b)), _near("F_on_CD_mm", _line_residual(f, c, d)),
              _near("same_front_projection_mm", math.hypot(e[0]-f[0], e[2]-f[2])),
              _equal("different_depth", abs(e[1]-f[1]) > 1., True)]
    methods = {"E": _method("用前图交点在AB上的分割参数求同一点E的俯投影。", "ABCD", "locate_E_by_ratio"),
               "F": _method("在CD上求与E前图重合的辅助点F，比较实际深度。", "CDE", "front_projector_EF")}
    return _finish(4, dict(zip("ABCDEF", (a, b, c, d, e, f))), "ABCD", "EF", lines, [], checks, methods,
                   f"AB与CD异面；前图重影的E、F相隔{abs(e[1]-f[1]):.6g} mm深度。", note="F是为解释重影关系添加的辅助命名，不冒称教材另给点F。")


def _case_05():
    a, b = [-55., -52., 48.], [-55., -32., 8.]
    c, d = [-40., -50., 28.], [-40., -14., 28.]
    e, f = [-25., -8., 55.], [-25., -8., 5.]
    z = c[2]
    m = _at(a, b, (z-a[2])/(b[2]-a[2]))
    t = _at(e, f, (z-e[2])/(f[2]-e[2]))
    s = _at(m, t, (c[0]-m[0])/(t[0]-m[0]))
    n = _at(m, t, (-6-m[1])/(t[1]-m[1]))
    support_end = _at(m, t, 1.2)
    lines = [_line("given_AB", [a, b], "given", "已知侧平线AB", "用其与给定高度相交求M。"),
             _line("given_CD", [c, d], "given", "已知正垂线CD", "其积聚正投影确定水平线的高度。"),
             _line("given_EF", [e, f], "given", "已知铅垂线EF", "用其与给定高度相交求T。"),
             _line("locate_M", [a, m], "construction", "在AB上定位M", "采用CD确定的高度，在AB上求同高交点M。"),
             _line("locate_T", [e, t], "construction", "在EF上定位T", "将相同高度转到铅垂线EF上。"),
             _line("MT_support", [m, support_end], "construction", "连接并延长MT", "MT是待求水平线的支持线；与CD交得S。"),
             _line("depth_6_locus", [[-65, -6, z], [-5, -6, z]], "construction", "量取V前6 mm", "在同一高度作y=-6的距离条件线，与MT延长线交得N。"),
             _line("answer_MN", [m, n], "solution", "完成水平线MN", "M、S、T、N均位于同一水平直线上。")]
    height_patch = [[-62, -56, z], [-20, -56, z], [-20, -4, z], [-62, -4, z]]
    faces = [_face("height_plane", height_patch, "construction", "由CD确定同高层", "辅助水平面z=z_CD用来理解M、S、T必须同高。")]
    checks = [_near("M_on_AB_mm", _line_residual(m, a, b)), _near("S_on_CD_mm", _line_residual(s, c, d)),
              _near("T_on_EF_mm", _line_residual(t, e, f)), _near("S_on_MN_mm", _line_residual(s, m, n)),
              _near("T_on_MN_mm", _line_residual(t, m, n)), _near("same_height_mm", max(abs(p[2]-z) for p in (m, s, t, n))),
              _near("N_in_front_of_V_mm", -n[1], 6.)]
    methods = {"M": _method("CD积聚正投影给定高度，与AB求交得到M。", "ABCD", "locate_M"),
               "T": _method("把同一高度转到铅垂线EF上得到T。", "CDEF", "locate_T"),
               "S": _method("MT与正垂线CD相交得到S。", ["M", "T", "C", "D"], "MT_support"),
               "N": _method("MT延长线与V前6 mm条件线相交得到N。", ["M", "S", "T"], "depth_6_locus")}
    sequence = [{"kind": "face", "id": "height_plane"}]+[{"kind": "line", "id": line["id"]} for line in lines if line["role"] != "given"]
    points = dict(zip("ABCDEF", (a, b, c, d, e, f))); points.update(M=m, S=s, T=t, N=n)
    return _finish(5, points, "ABCDEF", ["M", "S", "T", "N"], lines, faces, checks, methods,
                   f"MN位于z={z:g} mm，分别交三线于M、S、T；N的y=-6 mm。", sequence=sequence)


def _case_06():
    a, b, c = [-55., -30., 12.], [-15., -30., 42.], [-42., -46., 40.5]
    ab = _sub(b, a)
    d = _add(a, _scale(ab, _dot(_sub(c, a), ab)/_dot(ab, ab)))
    c_h, d_h = [c[0], c[1], 0.], [d[0], d[1], 0.]
    h_direction = _sub(c_h, d_h)
    perpendicular_h = _unit([-h_direction[1], h_direction[0], 0.])
    folded_c = _add(c_h, _scale(perpendicular_h, abs(c[2]-d[2])))
    lines = [_line("given_AB", [a, b], "given", "已知正平线AB", "AB平行V，因此前图保持与它相交的直角。"),
             _line("normal_CD", [c, d], "solution", "作CD垂直AB", "先在前图作垂线求d′，再用同一点对应求d。"),
             _line("distance_H_projection", [d_h, c_h], "construction", "取H图的cd作为直角边", "这条辅助边是真实H投影，长度为CD的水平投影长度。"),
             _line("distance_folded_height", [c_h, folded_c], "construction", "过c作垂线并量取高度差", "在H作图面内垂直cd量取|z_C-z_D|，得到辅助点c₀；c₀不是物点C的新投影。"),
             _line("distance_true_hypotenuse", [folded_c, d_h], "construction", "连接dc₀取得CD真长", "同一H平面内的直角三角形已构成；斜边dc₀的长度等于空间CD。")]
    checks = [_near("D_on_AB_mm", _line_residual(d, a, b)), _near("CD_perpendicular_AB_dot", _dot(_sub(c, d), ab)),
              _near("AB_parallel_V", b[1]-a[1]), _near("right_triangle_length_mm", math.dist(c, d), math.hypot(math.hypot(c[0]-d[0], c[1]-d[1]), c[2]-d[2])),
              _equal("front_projection_is_shortened", math.hypot(c[0]-d[0], c[2]-d[2]) < math.dist(c, d), True),
              _near("H_triangle_right_angle_dot", _dot(_sub(d_h, c_h), _sub(folded_c, c_h))),
              _near("H_triangle_height_leg_mm", math.dist(c_h, folded_c), abs(c[2]-d[2])),
              _near("H_triangle_true_hypotenuse_mm", math.dist(d_h, folded_c), math.dist(c, d))]
    return _finish(6, {"A": a, "B": b, "C": c, "D": d}, "ABC", "D", lines, [], checks,
                   {"D": _method("从c′向正平线前图作垂线，再回传得到空间垂足D。", "ABC", "normal_CD")},
                   f"D=({d[0]:.6g},{d[1]:.6g},{d[2]:.6g})，点线真距为{math.dist(c, d):.6g} mm。")


def _case_07():
    a, b, c, d = [-15., -45., 55.], [-15., -45., 5.], [-55., -50., 10.], [-25., -15., 45.]
    cd = _sub(d, c)
    fraction = ((a[0]-c[0])*cd[0]+(a[1]-c[1])*cd[1])/(cd[0]*cd[0]+cd[1]*cd[1])
    f = _at(c, d, fraction)
    e = [a[0], a[1], f[2]]
    e0, f0 = [a[0], a[1], 0.], [f[0], f[1], 0.]
    lines = [_line("given_AB", [a, b], "given", "已知铅垂线AB", "H投影a与b重合。"),
             _line("given_CD", [c, d], "given", "已知一般线CD", "公垂线的另一垂足须在CD上。"),
             _line("H_perpendicular_ef", [e0, f0], "construction", "俯图作ef垂直cd", "在H面由积聚点ab向cd作垂线求f；此辅助线是真实H投影。"),
             _line("lift_F", [f0, f], "construction", "由f回传到CD求F", "沿铅垂对应关系取得CD上的同一空间点F。"),
             _line("horizontal_EF", [f, e], "solution", "从F作水平线到AB", "所得E、F同高，EF同时垂直两已知线。")]
    ef, ab = _sub(f, e), _sub(b, a)
    expected = abs(_dot(_sub(c, a), _cross(ab, cd)))/_norm(_cross(ab, cd))
    checks = [_near("E_on_AB_mm", _line_residual(e, a, b)), _near("F_on_CD_mm", _line_residual(f, c, d)),
              _near("EF_perpendicular_AB_dot", _dot(ef, ab)), _near("EF_perpendicular_CD_dot", _dot(ef, cd)),
              _near("horizontal_EF", ef[2]), _near("minimum_line_distance_mm", _norm(ef), expected)]
    methods = {"F": _method("由H图垂足f沿投射线回传到CD，求得F。", "ABCD", "lift_F"),
               "E": _method("通过F作水平线，与铅垂线AB交得E。", ["A", "B", "F"], "horizontal_EF")}
    return _finish(7, dict(zip("ABCDEF", (a, b, c, d, e, f))), "ABCD", ["F", "E"], lines, [], checks, methods,
                   f"EF为两线的公垂线，真距{_norm(ef):.6g} mm，等于俯投影ef长度。")


def _case_08():
    a, b, c = [-55., -50., 12.], [-20., -45., 45.], [-35., -12., 22.]
    d = [sum(w*p[i] for w, p in zip((.25, .35, .4), (a, b, c))) for i in range(3)]
    e = _intersection(a, d, b, c)
    lines = [_line("connect_AD", [a, d], "construction", "连接A、D", "在两幅已知投影中连接同名点。"),
             _line("extend_AD_to_E", [d, e], "construction", "延长AD与BC求E", "两幅图得到同一空间交点E，建立平面内直线AE。")]
    faces = [_face("given_ABC", [a, b, c], "given", "已知平面ABC", "以非退化三角形表示已知平面。")]
    checks = [_near("D_plane_membership_mm", _plane_residual(d, [a, b, c])),
              _near("E_on_BC_mm", _line_residual(e, b, c)), _near("E_on_AD_mm", _line_residual(e, a, d)),
              _equal("D_inside_triangle", _inside(d, [a, b, c]), True)]
    return _finish(8, dict(zip("ABCDE", (a, b, c, d, e))), "ABCD", "E", lines, faces, checks,
                   {"E": _method("延长AD与BC求同一交点E，核对两幅投影的对应关系。", "ABCD", "extend_AD_to_E")},
                   "D在平面ABC上：A、D、E共线且E在BC上。")


def _case_09():
    def on_plane(x, y):
        return [float(x), float(y), -.4*x+.5*y+5.5]
    a, b, c, d = on_plane(-55, -10), on_plane(-50, -35), on_plane(-15, -20), on_plane(-25, -5)
    e = _at(a, b, (10-a[2])/(b[2]-a[2]))
    f = _at(c, d, (10-c[2])/(d[2]-c[2]))
    k = _at(e, f, (-15-e[1])/(f[1]-e[1]))
    lines = [_line("height10_EF", [e, f], "construction", "先取z=10的面内水平线", "分别与AB、CD求交得到E和F，再连接EF。"),
             _line("front15_locus", [[-60, -15, 10], [-5, -15, 10]], "construction", "再取V前15 mm", "在相同高度作y=-15条件线，与EF相交得到K。")]
    polygon = [a, b, c, d]
    faces = [_face("given_ABCD", polygon, "given", "已知共面四边形ABCD", "题目只给平面四边形，不添加矩形条件。")]
    checks = [_near("E_on_AB_mm", _line_residual(e, a, b)), _near("F_on_CD_mm", _line_residual(f, c, d)),
              _near("K_on_EF_mm", _line_residual(k, e, f)), _near("K_on_plane_mm", _plane_residual(k, polygon)),
              _near("K_above_H_mm", k[2], 10), _near("K_in_front_of_V_mm", -k[1], 15),
              _equal("K_inside_finite_quad", _inside(k, polygon), True)]
    methods = {"E": _method("z=10的水平截线与AB相交得E。", "ABCD", "height10_EF"),
               "F": _method("同一水平截线与CD相交得F。", "ABCD", "height10_EF"),
               "K": _method("EF与V前15 mm的条件线相交得K。", ["E", "F"], "front15_locus")}
    return _finish(9, dict(zip("ABCDEFK", (a, b, c, d, e, f, k))), "ABCD", "EFK", lines, faces, checks, methods,
                   f"K=({k[0]:.6g},{k[1]:.6g},{k[2]:.6g})，位于平面内且满足H上10、V前15 mm。")


def _case_10():
    a, b, c, d = [-55., -38., 24.], [-30., -24., 30.], [-50., -50., 12.], [-12., -16., 48.]
    p = _patch(a, [1, 0, 0], [0, 0, 1], 11, 16)
    q = _patch(b, [1, 0, 1], [0, 1, 0], 12, 9)
    r = _patch(b, [1, 0, -1], [0, 1, 0], 12, 9)
    horizontal = _unit([d[0]-c[0], d[1]-c[1], 0])
    first, last = _sub([c[0], c[1], 5], _scale(horizontal, 2)), _add([d[0], d[1], 5], _scale(horizontal, 2))
    s = [first, last, [last[0], last[1], 55], [first[0], first[1], 55]]
    bv = [b[0], 0., b[2]]
    lines = [_line("given_CD", [c, d], "given", "已知直线CD", "子问c要求铅垂面包含这条线。"),
             _line("trace_P_H", [[-68, a[1], 0], [-42, a[1], 0]], "construction", "子问a：作P_H平行X", "过A的H投影作正平面在H上的积聚线。"),
             _line("trace_Q_V", [_sub(bv, [14, 0, 14]), _add(bv, [14, 0, 14])], "construction", "子问b：+45°分支", "过b′作与X成+45°的正垂面Q的积聚线。"),
             _line("trace_R_V", [_sub(bv, [14, 0, -14]), _add(bv, [14, 0, -14])], "construction", "子问b：-45°分支", "保留第二条积聚线，得到另一正垂面R。"),
             _line("trace_S_H", [[first[0], first[1], 0], [last[0], last[1], 0]], "construction", "子问c：延长cd作S_H", "包含CD的铅垂面在H中的积聚线与cd一致。")]
    faces = [_face("plane_P", p, "solution", "子问a：正平面P", "P经过A且平行V；此子问唯一。"),
             _face("plane_Q", q, "solution", "子问b：正垂面Q分支", "Q经过B、垂直V且对H倾角45°。"),
             _face("plane_R", r, "solution", "子问b：正垂面R分支", "R是另一45°解，不能遗漏或与Q合并。"),
             _face("plane_S", s, "solution", "子问c：铅垂面S", "S包含CD且垂直H；CD不铅垂，故此面唯一。")]
    checks = [_near("A_on_P_mm", _plane_residual(a, p)), _near("P_parallel_V", abs(_normal(p)[1]), 1),
              _near("B_on_Q_mm", _plane_residual(b, q)), _near("B_on_R_mm", _plane_residual(b, r)),
              _near("Q_perpendicular_V", _normal(q)[1]), _near("R_perpendicular_V", _normal(r)[1]),
              _near("Q_alpha_degrees", math.degrees(math.acos(abs(_normal(q)[2]))), 45),
              _near("R_alpha_degrees", math.degrees(math.acos(abs(_normal(r)[2]))), 45),
              _equal("Q_R_are_distinct", _norm(_cross(_normal(q), _normal(r))) > .9, True),
              _near("C_on_S_mm", _plane_residual(c, s)), _near("D_on_S_mm", _plane_residual(d, s)), _near("S_vertical", _normal(s)[2])]
    sequence = []
    for plane, view in (("P", "H"), ("Q", "V"), ("R", "V"), ("S", "H")):
        sequence += [{"kind": "line", "id": f"trace_{plane}_{view}"}, {"kind": "face", "id": f"plane_{plane}"}]
    return _finish(10, dict(zip("ABCD", (a, b, c, d))), "ABCD", [], lines, faces, checks, {},
                   "子问a得P；子问b有Q、R两个45°正垂面；子问c得S，共保留四个解平面。", sequence=sequence,
                   note="各平面用自拟有限凸面片显示，题目约束按其支持平面检验；积聚迹线可位于显示面片之外。")


def _case_11():
    a, b, c = [-52., -25., 27.], [-58., -48., 10.], [-24., -35., 45.]
    d, e, f, g = [-35., -52., 8.], [-15., -25., 8.], [-15., -25., 48.], [-35., -52., 48.]
    bc = _sub(c, b)
    p = _patch(a, [bc[0], 0, bc[2]], [0, 1, 0], 15, 10)
    edge = _sub(e, d)
    q = _patch(a, edge, [0, 0, 1], 15, 15)
    av, ah = [a[0], 0, a[2]], [a[0], a[1], 0]
    vp, hq = _scale(_unit([bc[0], 0, bc[2]]), 17), _scale(_unit(edge), 18)
    lines = [_line("given_BC", [b, c], "given", "已知BC", "子问a要求新平面与此线平行。"),
             _line("trace_P_V", [_sub(av, vp), _add(av, vp)], "construction", "子问a：作P_V平行b′c′", "过a′作平行线，确定过A的正垂面P。"),
             _line("trace_Q_H", [_sub(ah, hq), _add(ah, hq)], "construction", "子问b：作Q_H平行defg", "过a作平行于已知铅垂面积聚线的Q_H。")]
    polygon = [d, e, f, g]
    faces = [_face("plane_DEFG", polygon, "given", "已知铅垂面DEFG", "其H投影积聚为直线。"),
             _face("plane_P", p, "solution", "子问a：P经过A且平行BC", "P同时满足正垂面条件；BC与P分离而非包含。"),
             _face("plane_Q", q, "solution", "子问b：Q经过A且平行DEFG", "Q也是铅垂面，并与DEFG分离。")]
    np, nq, nd = _normal(p), _normal(q), _normal(polygon)
    checks = [_near("A_on_P_mm", _plane_residual(a, p)), _near("P_perpendicular_V", np[1]),
              _near("P_parallel_BC_dot", _dot(np, bc)), _equal("BC_separated_from_P", _plane_residual(b, p) > 1, True),
              _near("A_on_Q_mm", _plane_residual(a, q)), _near("Q_parallel_DEFG", abs(_dot(nq, nd)), 1),
              _near("Q_vertical", nq[2]), _equal("Q_separated_from_DEFG", _plane_residual(a, polygon) > 1, True)]
    sequence = [{"kind": "line", "id": "trace_P_V"}, {"kind": "face", "id": "plane_P"},
                {"kind": "line", "id": "trace_Q_H"}, {"kind": "face", "id": "plane_Q"}]
    return _finish(11, dict(zip("ABCDEFG", (a, b, c, d, e, f, g))), "ABCDEFG", [], lines, faces, checks, {},
                   "已分别求得正垂面P∥BC，以及铅垂面Q∥DEFG，两面都通过给定A。", sequence=sequence,
                   note="新平面用有限凸面片显示，平行与入面条件依据支持平面实算。")


def _case_12():
    a = [-41., -32., 15.]
    b, c, d, e = [-55., -50., 37.], [-15., -50., 13.], [-15., -15., 13.], [-55., -15., 37.]
    polygon = [b, c, d, e]
    n = _normal(polygon)
    f = list(orthogonal_project(a, b, n))
    af = _sub(f, a)
    lines = [_line("normal_AF", [a, f], "solution", "作正平法线AF并求F", "俯图af平行X；前图a′f′垂直平面积聚线，同一对应点给出F。")]
    faces = [_face("given_BCDE", polygon, "given", "已知正垂面BCDE", "V投影积聚为斜线，但平面具有真实前后宽度。")]
    checks = [_near("plane_perpendicular_V", n[1]), _near("F_on_plane_mm", _plane_residual(f, polygon)),
              _near("AF_parallel_normal_cross", _norm(_cross(af, n))), _near("AF_parallel_V", af[1]),
              _near("true_front_distance_mm", math.hypot(af[0], af[2]), _norm(af)),
              _near("analytic_point_plane_distance_mm", _norm(af), abs(_dot(_sub(a, b), n))),
              _equal("F_inside_finite_quad", _inside(f, polygon), True)]
    case = _finish(12, dict(zip("ABCDEF", (a, b, c, d, e, f))), "ABCDE", "F", lines, faces, checks,
                   {"F": _method("AF须平行V；前图垂线与积聚边相交，再按同一点对应求F。", "ABCDE", "normal_AF")},
                   f"F=({f[0]:.6g},{f[1]:.6g},{f[2]:.6g})；AF为正平线，前图真距{_norm(af):.6g} mm。")
    case['lines'][0]['orthographic_feet'] = dict(source='front', points=[dict(name='F', level='A')])
    return case


_BUILDERS = (_case_01, _case_02, _case_03, _case_04, _case_05, _case_06,
             _case_07, _case_08, _case_09, _case_10, _case_11, _case_12)


def build_basic_case(identifier: str) -> dict:
    """Return one freshly solved fixture; reject absent or malformed IDs."""
    if not isinstance(identifier, str) or identifier not in CASE_IDS:
        raise ValueError(f"Unknown basic textbook case {identifier!r}; choose one of {', '.join(CASE_IDS)}")
    return _BUILDERS[CASE_IDS.index(identifier)]()


def basic_cases() -> list[dict]:
    """Build the twelve solved examples in textbook order, including branches."""
    return [build_basic_case(identifier) for identifier in CASE_IDS]
