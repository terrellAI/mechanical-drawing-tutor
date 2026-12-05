"""Eight complex, source-traceable BRep examples for the projection course.

All coordinates keep the skill's world convention: x right, y back, z up.
The existing STEP and model factories are used directly.  The two analytical
examples retain their original equations; q1 is explicitly a reconstruction
of its existing views, not a uniquely recovered source solid.
"""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
from dataclasses import asdict
import hashlib
import math
from pathlib import Path

if __package__:
    from . import example_ear_model, example_step_model, projection_geometry
    from .portable_resources import resource_path
else:
    import example_ear_model
    import example_step_model
    import projection_geometry
    from portable_resources import resource_path


CASE_KEYS = (
    "three_rib_bracket", "ear_connected_holes", "semicylinder_d_union",
    "notched_pyramid", "stepped_wing_lug", "dimensioned_bracket",
    "ear_fork_slot", "bracket_feed_slot",
)
_ROOT = Path(__file__).resolve().parents[1]
_THREE_RIB_SHA256 = "0a2866a6cf9d4f903ac6ea3a20083c2d28233e5939fc379402788efa1374a3e5"
_BOUNDARY_TOLERANCE = 2e-6


def _check(name, measured, expected, passed=None):
    return {"name": name, "measured": measured, "expected": expected,
            "passed": measured == expected if passed is None else bool(passed)}


def _close_check(name, measured, expected, *, tolerance=1e-6):
    return _check(name, measured, expected, abs(measured - expected) <= tolerance)


def _witness_checks(shape, samples):
    return [_check(name, bool(shape.isInside(point, tolerance=1e-7)), inside)
            for name, point, inside in samples]


def _simpson(fn, start, end, panels=2048):
    step = (end-start) / panels
    return step / 3 * (fn(start) + fn(end) +
        4 * sum(fn(start+i*step) for i in range(1, panels, 2)) +
        2 * sum(fn(start+i*step) for i in range(2, panels, 2)))


def _bridge_check(cq, shape, name, origin, size):
    """A filled probe straddling an interface verifies positive-area contact."""
    probe = cq.Solid.makeBox(*size, cq.Vector(*origin))
    measured = shape.intersect(probe).Volume(tol=1e-9)
    expected = math.prod(size)
    return _close_check(name + " bridge material volume (mm³)", measured, expected,
                        tolerance=max(1e-6, expected*1e-7))


def _finish(cq, shape, *, points, centerlines, parameters, source, features,
            notes, source_mode, assumptions, checks=(), expected_volume=None):
    if source_mode not in ("proportional", "dimensioned") or not assumptions:
        raise ValueError("Every complex model must declare its dimensional source and assumptions")
    solids = shape.Solids()
    if shape.isNull() or not shape.isValid() or len(solids) != 1:
        raise ValueError("Complex case must contain exactly one valid BRep solid")
    solid = solids[0]
    result_checks = [
        _check("有效 BRep", solid.isValid(), True),
        _check("单一实体数量", len(solids), 1),
        _check("边界壳封闭", all(shell.Closed() for shell in solid.Shells()), True),
    ]
    volume = solid.Volume(tol=1e-9)
    result_checks.append(_check("正体积", volume, "> 0 mm³", volume > 0))
    if expected_volume is not None:
        result_checks.append(_close_check("BRep 与独立截面积分体积 (mm³)", volume,
            expected_volume, tolerance=max(1e-5, abs(expected_volume)*1e-7)))
    normalized_points = {}
    faces = solid.Faces()
    for name, point in points.items():
        point = tuple(float(value) for value in point)
        if len(point) != 3 or not all(math.isfinite(value) for value in point):
            raise ValueError(f"Nonfinite landmark {name}")
        distance = min(cq.Vertex.makeVertex(*point).distance(face) for face in faces)
        result_checks.append(_close_check(f"结构点 {name} 到最终实体边界 (mm)", distance,
                                         0, tolerance=_BOUNDARY_TOLERANCE))
        normalized_points[name] = point
    result_checks.extend(checks)
    failed = [item for item in result_checks if not item["passed"]]
    if failed:
        raise ValueError(f"Complex case verification failed: {failed!r}")
    return {
        "shape": solid, "points": normalized_points,
        "selected_point_names": list(normalized_points),
        "centerlines": centerlines,
        "parameters": {**parameters, "units": "mm", "world_axes": "x右、y后、z上",
                       "source_mode": source_mode},
        "checks": result_checks, "notes": notes, "source": source,
        "complexity_features": features,
        "source_mode": source_mode, "assumptions": assumptions,
    }


def _three_rib(cq):
    with resource_path("examples/three-rib-bracket.step", root=_ROOT) as path:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != _THREE_RIB_SHA256:
            raise ValueError("The original three-rib STEP changed; revalidate source landmarks and structure")
        shape = cq.importers.importStep(str(path)).val()
    checks = [_check("原 STEP SHA-256", digest, _THREE_RIB_SHA256),
              _close_check("原 STEP 体积 (mm³)", shape.Volume(tol=1e-9),
                           236228.88502189296, tolerance=1e-3)]
    checks += _witness_checks(shape, (
        ("左侧水平顶面筋板", (30,70,50), True),
        ("右侧水平顶面筋板", (94,70,50), True),
        ("中央三角加强筋", (62,60,30), True),
        ("横孔后段肩部材料", (81,80,72), True),
        ("前沉孔空域", (81,70,72), False),
        ("横向通孔空域", (62,80,72), False),
        ("前定位缺口贯通", (62,7,6), False),
        ("安装沉孔肩部", (22,18,4), True),
        ("安装沉孔上部", (22,18,10), False),
        ("安装通孔", (16,18,6), False),
    ))
    for name, origin, size in (
        ("left rib/base", (27,56,11), (6,10,2)),
        ("right rib/base", (91,56,11), (6,10,2)),
        ("central rib/base", (58,56,11), (8,12,2)),
        ("left rib/lug", (33,74,20), (2,8,20)),
        ("right rib/lug", (89,74,20), (2,8,20)),
        ("central rib/lug", (58,67,15), (8,2,25)),
    ):
        checks.append(_bridge_check(cq, shape, name, origin, size))
    return _finish(cq, shape,
        points={"A":(26,54,62), "B":(90,54,62), "C":(58,68,46),
                "D":(58,32,12), "E":(62,68,100), "F":(62,68,93),
                "G":(62,73,89), "H":(23.5,18,12), "I":(51,14,12), "J":(8,0,12)},
        centerlines=[[(62,63,72),(62,93,72)]] +
                    [[(x,y,-4),(x,y,17)] for x,y in ((16,18),(108,18),(16,71),(108,71))],
        parameters={"base_width":124, "base_depth":88, "base_height":12,
            "lug_radius":28, "lug_center_z":72, "lug_depth":20,
            "side_rib_thickness":8, "side_rib_top":62,
            "central_rib_thickness":8, "bore_radius":17, "front_counterbore_radius":21,
            "mounting_hole_radius":4.5, "mounting_counterbore_radius":7.5,
            "model_origin":"existing_step"},
        source={"label":"技能原例：三筋支架", "basis":"直接导入原有 STEP，同一 BRep 几何",
                "reference":"examples/three-rib-bracket.step"},
        features=["两侧水平顶面、斜前缘筋板", "中央三角加强筋", "圆头耳板与横向阶梯孔",
                  "四个安装沉孔", "底板切角与前定位缺口"],
        notes=["直接使用技能内原 STEP；未重新近似筋板、孔或曲面。",
               "原例为自建比例教学模型，名义毫米值不是原题实测尺寸。",
               "六个跨接合面的实心材料探针核验底板、三筋与耳板连接。"],
        source_mode="proportional",
        assumptions=["自建制图教学模型，采用名义毫米统一比例；这些参数不代表实物测量或制造尺寸。"],
        checks=checks)


def _ear_points(p):
    R, r, h, q, c = p.base_radius, p.ear_radius, p.transverse_radius, p.vertical_radius, p.ear_depth/2
    return {
        "A":(-R,0,0), "B":(R,0,p.h1),
        "C":(p.step_edge,-math.sqrt(R*R-p.step_edge**2),p.h2),
        "D":(r,-math.sqrt(R*R-r*r),p.h2), "E":(0,0,p.centre_z+r),
        "F":(h,-p.ear_depth,p.centre_z), "G":(0,-p.ear_depth,p.centre_z-h),
        "H":(q,-c,p.centre_z+math.sqrt(r*r-q*q)),
        "I":(q,-c,p.centre_z+math.sqrt(h*h-q*q)),
        "J":(0,-c-q,p.centre_z+h),
    }


def _ear_axes(p):
    return [[(0,15,p.centre_z),(0,-p.ear_depth-15,p.centre_z)],
            [(0,-p.ear_depth/2,p.centre_z),(0,-p.ear_depth/2,p.centre_z+p.ear_radius+15)]]


def _ear(cq, fork=False):
    p = example_ear_model.DEFAULT_PARAMETERS
    original = example_ear_model.build_model(p)
    report = example_ear_model.validate_model(original, p)
    shape, points, expected = original, _ear_points(p), report["independent_volume"]
    checks = [_check("原建模器的结构见证点数量", report["witness_points_passed"], 15)]
    params = asdict(p)
    source = {"label":"技能原例：圆头耳板与半圆台阶底座", "basis":"直接调用原模型工厂及其独立校验",
              "reference":"scripts/example_ear_model.py::build_model / validate_model"}
    features = ["半圆柱形底座与三级高度", "圆头耳板", "横向通孔", "与横孔连通的冠部竖孔"]
    notes = ["沿用原例全部名义参数；原题未标尺寸，比例模型不代表测得的实际尺寸。",
             "竖孔只从横孔内部向上开通，不贯穿底座。"]
    if fork:
        shape = original.cut(cq.Solid.makeBox(50,70,p.h0+2,cq.Vector(-25,-170,-1))).clean()
        area_to = lambda x: (x*math.sqrt(p.base_radius**2-x*x) + p.base_radius**2*math.asin(x/p.base_radius))/2
        expected -= p.h0 * 2 * (area_to(25)-100*25)
        front = -math.sqrt(p.base_radius**2-25**2)
        points = {"A":(-25,-100,0), "B":(25,-100,p.h0),
            "C":(-25,front,p.h0), "D":(25,front,0), "E":points["E"],
            "F":points["H"], "G":points["I"], "H":points["C"], "I":(-160,0,p.h1)}
        params.update({"fork_width":50, "fork_rear_y":-100, "model_origin":"structural_variant"})
        source = {"label":"结构变体：开叉半圆台阶耳板", "basis":"原耳板增加贯通前 U 槽的结构变体",
                  "reference":"scripts/example_ear_model.py::build_model"}
        features += ["贯通低底座的前 U 槽", "左右叉臂与槽后连续连接带"]
        notes += ["新增槽宽 50，后壁 y=-100；槽穿过低底座全部 40 高度，未碰到耳板和连通孔。",
                  "槽后仍有连续材料连接两叉臂，属于结构改变而非尺寸缩放。"]
        samples = [("槽后连接带",(0,-90,20),True), ("连通竖孔保持",(0,-37.5,185),False)]
        for z in (1,20,39):
            samples += [(f"前槽贯通 z={z}",(0,-130,z),False),
                        (f"左叉臂 z={z}",(-40,-130,z),True),
                        (f"右叉臂 z={z}",(40,-130,z),True)]
        checks += _witness_checks(shape, samples)
    else:
        params["model_origin"] = "original_factory"
        checks += _witness_checks(shape, (
            ("竖孔下方底座材料",(0,-37.5,20),True), ("高台阶",(100,-20,80),True),
            ("外台阶",(140,-20,50),True), ("横孔空域",(0,-37.5,120),False),
            ("竖孔开通",(0,-37.5,185),False), ("外台阶上方空域",(140,-20,70),False),
            ("前低台面上方空域",(0,-120,60),False),
        ))
    return _finish(cq, shape, points=points, centerlines=_ear_axes(p), parameters=params,
        source=source, features=features, notes=notes, checks=checks, expected_volume=expected,
        source_mode="proportional",
        assumptions=["原题未标尺寸；底座半径以 160 mm 为名义尺度作比例重建，仅供学习。"] +
                    (["前 U 槽为本次教学自拟结构，宽 50、后壁 y=-100，沿用原例名义比例。"] if fork else []))


def _semicylinder(cq):
    R, r, length, height, flat = 120, 80, 396, 169, 80
    horizontal = (cq.Workplane("YZ",origin=(-length/2,0,0)).moveTo(-R,0).lineTo(R,0)
                  .threePointArc((0,R),(-R,0)).close().extrude(length).val())
    upright = (cq.Workplane("XY").moveTo(-flat,-r).lineTo(0,-r)
               .threePointArc((r,0),(0,r)).lineTo(-flat,r).close().extrude(height).val())
    shape = horizontal.fuse(upright).clean()
    points = {}
    for name, depth in (("A",0),("B",-40),("C",-60),("D",-80),("F",80)):
        x,z = projection_geometry.semicylinder_d_intersection(R,r,depth)
        points[name] = (x,depth,z)
    points = {**{key:points[key] for key in ("A","B","C","D")},
              "E":(-flat,-r,math.sqrt(R*R-r*r)), "F":points["F"],
              "G":(r,0,height), "H":(-flat,-r,height),
              "I":(length/2,0,R), "J":(-length/2,0,R)}
    overlap = 2*_simpson(lambda t: (flat+r*math.cos(t))*math.sqrt(R*R-r*r*math.sin(t)**2)
                                 *r*math.cos(t), 0, math.pi/2)
    expected = math.pi*R*R*length/2 + (2*r*flat+math.pi*r*r/2)*height-overlap
    residual = max(abs(z*z-x*x-(R*R-r*r)) for name,(x,y,z) in points.items()
                   if name in ("A","B","C","D","F"))
    checks = [_close_check("正面相贯线 z²−x²−(R²−r²) (mm²)",residual,0,tolerance=1e-8),
              _check("实体相交体积为正",overlap,"> 0 mm³",overlap>0)]
    checks += _witness_checks(shape, (("D 柱高处",(-40,0,150),True),
        ("水平半圆柱内部",(150,0,60),True),("半圆柱外上方",(150,0,130),False)))
    return _finish(cq,shape,points=points,
        centerlines=[[(-210,0,0),(210,0,0)],[(0,0,0),(0,0,180)]],
        parameters={"R":R,"r":r,"length":length,"D_height":height,"D_flat_width":flat,
                    "model_origin":"original_analytic_brep"},
        source={"label":"技能原 q2：半圆柱与 D 形柱相贯", "basis":"沿用原 q2 参数与解析曲面，构造对应真实 BRep",
                "reference":"scripts/example_lessons.py::q2; scripts/projection_geometry.py::semicylinder_d_intersection"},
        features=["卧式半圆柱", "立式 D 形截面柱", "平面与圆柱面交接", "两圆柱面空间相贯线"],
        notes=["R=120、r=80、水平长度 396、D 柱高度 169，均来自原 q2 的同一比例坐标。",
               "右侧相贯线正面投影满足 z²−x²=R²−r²，是双曲线段，不能用圆弧代替。",
               "D 柱的左平面、前后平面与曲面分别处理，曲面交线不代表全部轮廓。"],
        checks=checks,expected_volume=expected,source_mode="proportional",
        assumptions=["R=120、r=80、长度 396 和高度 169 是原 q2 页面比例坐标，以名义毫米保持相同几何关系；不是原件实测尺寸。",
                     "D 形柱和半圆柱按原例的解析曲面及有限边界建成实体，不据未标尺寸图推断制造公差。"])


def _pyramid(cq):
    a,H,h,b,k = 124,224,62,137,1.875
    base = [(-a,0,0),(0,-a,0),(a,0,0),(0,a,0)]
    apex = (0,0,H)
    def face(vertices):
        return cq.Face.makeFromWires(cq.Wire.makePolygon([cq.Vector(*p) for p in vertices],close=True))
    faces = [face(list(reversed(base)))] + [face([base[i],base[(i+1)%4],apex]) for i in range(4)]
    original = cq.Solid.makeSolid(cq.Shell.makeShell(faces))
    wedge = (cq.Workplane("XZ",origin=(0,2*a,0)).moveTo(-2*a,h).lineTo((b-h)/k,h)
             .lineTo(-2*a,b+2*a*k).close().extrude(4*a).val())
    shape = original.cut(wedge).clean()
    all_points = projection_geometry.cut_pyramid(a,H,h,b,k)
    points = {key:all_points[key] for key in ("S","A","C","E_front","E_back",
             "B_front","B_back","D_front","D_back","base_right")}
    radius = lambda z: a*(1-z/H)
    threshold = lambda z: (b-z)/k
    zA = (b+k*a)/(1+k*a/H)
    expected = (_simpson(lambda z: 2*radius(z)**2,0,h,2) +
        _simpson(lambda z: (radius(z)-threshold(z))**2,h,b,2) +
        _simpson(lambda z: 2*radius(z)**2-(radius(z)+threshold(z))**2,b,zA,2) +
        _simpson(lambda z: 2*radius(z)**2,zA,H,2))
    residual = max(abs(z+k*x-b) for name,(x,y,z) in points.items()
                   if name in ("A","E_front","E_back","B_front","B_back"))
    checks = [_close_check("斜切面 z+kx=b 关联残差 (mm)",residual,0)]
    checks += _witness_checks(shape,(("切口下方基体",(0,0,30),True),
        ("切口空域",(0,0,90),False),("右侧保留连接体",(60,0,90),True),
        ("锥顶保留材料",(0,0,180),True)))
    return _finish(cq,shape,points=points,centerlines=[[(0,0,-10),(0,0,H+10)]],
        parameters={"a":a,"H":H,"h":h,"b":b,"k":k,"model_origin":"original_analytic_brep"},
        source={"label":"技能原 q3：切口四棱锥", "basis":"原 q3 解析参数及命名点的真实 BRep 复现",
                "reference":"scripts/example_lessons.py::q3; scripts/projection_geometry.py::cut_pyramid"},
        features=["菱形底四棱锥", "水平切口底面", "斜切口顶面", "沿深度贯通的楔形缺口", "右侧连续连接体"],
        notes=["保持原参数 a=124、H=224、h=62、b=137、k=1.875。",
               "删除区域为 h<z<b−kx，沿 y 贯通；上部锥体通过右侧材料与底部相连。",
               "使用原 cut_pyramid 的点名与坐标，不用包围盒角点替代真实切口交点。"],
        checks=checks,expected_volume=expected,source_mode="proportional",
        assumptions=["a=124、H=224、h=62、b=137、k=1.875 来自原 q3 解析示意坐标；长度用名义毫米统一比例，不代表原件测量值。"])


def _q1_tangent(page_point, sign):
    vx,vy = page_point[0]-408,page_point[1]-158
    d2 = vx*vx+vy*vy
    factor = sign*76*math.sqrt(d2-76**2)/d2
    return (76**2/d2*vx-factor*vy, 172-(76**2/d2*vy+factor*vx))


def _stepped_lug(cq):
    tl,tr = _q1_tangent((270,226),1),_q1_tangent((545,226),-1)
    base = cq.Solid.makeBox(393,197,58,cq.Vector(-197,-197,0))
    rails = [cq.Solid.makeBox(59,197,46,cq.Vector(x,-197,58)) for x in (-197,137)]
    lug = (cq.Workplane("XZ").moveTo(-138,58).lineTo(137,58).lineTo(137,104)
           .lineTo(*tr).threePointArc((0,248),tl).lineTo(-138,104).close().extrude(74).val())
    bore = cq.Solid.makeCylinder(52.5,76,cq.Vector(0,1,172),cq.Vector(0,-1,0))
    notch = cq.Solid.makeBox(191,45,60,cq.Vector(-96,-198,-1))
    shape = base.fuse(*rails,lug).cut(bore).cut(notch).clean()
    polygon = [(-138,58),(137,58),(137,104),tr,tl,(-138,104)]
    polygon_area = sum(p[0]*q[1]-q[0]*p[1] for p,q in zip(polygon,polygon[1:]+polygon[:1]))/2
    delta = (math.atan2(tl[1]-172,tl[0])-math.atan2(tr[1]-172,tr[0])) % (2*math.pi)
    ear_area = polygon_area+76**2/2*(delta-math.sin(delta))
    expected = 393*197*58+2*59*197*46+ear_area*74-math.pi*52.5**2*74-191*44*58
    checks = _witness_checks(shape, (("左高侧翼",(-165,-180,80),True),
        ("右高侧翼",(165,-180,80),True),("中间低底座",(0,-120,25),True),
        ("圆头顶部材料",(0,-20,235),True),("前缺口贯通",(0,-180,25),False),
        ("低底座上方",(0,-120,80),False),("横向通孔",(0,-20,172),False)))
    tangent_residual = max(abs(x*(sx-x)+(z-172)*(sz-z))
                          for (x,z),(sx,sz) in ((tl,(-138,104)),(tr,(137,104))))
    checks.append(_close_check("圆头与斜侧边切向残差 (mm²)",tangent_residual,0,tolerance=1e-8))
    return _finish(cq,shape,
        points={"A":(-197,0,0),"B":(-138,-197,104),"C":(-96,-153,58),
                "D":(95,-197,0),"E":(0,0,248),"F":(tl[0],0,tl[1]),
                "G":(-52.5,-74,172),"H":(0,-74,224.5),"I":(0,-74,119.5),"J":(137,-74,104)},
        centerlines=[[(0,10,172),(0,-84,172)]],
        parameters={"base_width":393,"base_depth":197,"low_height":58,"rail_height":104,
            "rail_width":59,"lug_depth":74,"lug_radius":76,"bore_radius":52.5,
            "lug_center_z":172,"notch_width":191,"notch_depth":44,
            "model_origin":"q1_view_reconstruction"},
        source={"label":"技能原 q1 视图重建：侧翼圆头台阶座", "basis":"按原 q1 三视图关系作比例重建，非原有 BRep",
                "reference":"scripts/example_lessons.py::q1"},
        features=["两侧高侧翼与低台面", "圆头与直侧边相切", "耳板横向通孔", "前端贯通缺口", "不同深度形成遮挡"],
        notes=["原例只保存二维作图场景；本体为非唯一的视图重建，未声称从未标尺寸的图中得到唯一实物。",
               "假设耳板等厚 74、底座深 197、前槽深 44，取自原视图对应线位置；前槽贯通低台面。",
               "未表示的区域采用平直表面，不添加原视图未给出的圆角、凹腔或背面细节。",
               "绘图坐标按 1 单位对应 1 名义毫米统一建模，仅用于保持原例比例关系。"],
        checks=checks,expected_volume=expected,source_mode="proportional",
        assumptions=["原 q1 只有二维作图场景，本体是非唯一的比例视图重建，不声称唯一逆向解。",
                     "假设耳板等厚 74、底座深 197、前槽深 44；从原对应线位置取名义比例，前槽贯通低台面。",
                     "未约束区域采用平面，不新增未表示的圆角、内腔或背面细节；绘图 1 单位按 1 名义毫米统一建模。"])


def _bracket(cq, feed_slot=False):
    native,backend = example_step_model.build_model("ocp")
    shape = cq.Shape.cast(native).Solids()[0]
    expected = 100*70*12+60*20*60-math.pi*14**2*20-2*math.pi*4**2*12
    points = {"A":(0,0,0),"B":(100,70,12),"C":(20,50,72),"D":(80,70,72),
              "E":(64,50,48),"F":(50,70,62),"G":(20,18,12),"H":(84,14,0),"I":(20,50,12)}
    axes = [[(50,45,48),(50,75,48)]] + [[(x,18,-5),(x,18,17)] for x in (16,84)]
    params = {"base_width":100,"base_depth":70,"base_height":12,"plate_width":60,
        "plate_depth":20,"plate_height":60,"bore_radius":14,"mounting_radius":4,
        "source_backend":backend,"model_origin":"original_factory"}
    source = {"label":"技能原例：带安装孔的直角耳座", "basis":"直接调用原有有尺寸教学模型工厂",
              "reference":"scripts/example_step_model.py::build_model"}
    features = ["矩形底板与直角立板", "立板横向通孔", "两处贯通安装孔", "底板和立板阶差遮挡"]
    notes = ["直接调用原 example_step_model 的 OCP 建模路径，保留全部坐标与尺寸。",
             "尺寸属于原教学例题参数，不代表从用户照片量取。"]
    samples = [("左安装孔贯通",(16,18,6),False),("横孔贯通",(50,60,48),False),
               ("孔下方连接材料",(50,60,20),True)]
    if feed_slot:
        feed = cq.Solid.makeCylinder(6,25,cq.Vector(50,60,48),cq.Vector(0,0,1))
        caps = [cq.Solid.makeCylinder(4,14,cq.Vector(x,18,-1),cq.Vector(0,0,1)) for x in (76,92)]
        slot = cq.Solid.makeBox(16,8,14,cq.Vector(76,14,-1)).fuse(*caps)
        shape = shape.cut(feed).cut(slot).clean()
        removed_feed = 4*6**2*_simpson(lambda t: math.cos(t)**2*(24-math.sqrt(14**2-6**2*math.sin(t)**2)),0,math.pi/2)
        expected -= 16*8*12+removed_feed
        points = {"A":(0,0,0),"B":(20,50,72),"C":(64,50,48),"D":(56,60,72),
            "E":(56,60,48+math.sqrt(14**2-6**2)),"F":(72,18,12),"G":(96,18,12),
            "H":(76,14,0),"I":(20,18,12),"J":(80,70,72)}
        axes = [axes[0],axes[1],[(68,18,6),(100,18,6)],[(50,60,48),(50,60,78)]]
        params.update({"feed_radius":6,"slot_radius":4,"slot_center_spacing":16,
                       "slot_overall_length":24,"model_origin":"structural_variant"})
        source = {"label":"结构变体：连通进油孔与长圆安装槽耳座", "basis":"原直角耳座增加连通孔并改造安装孔的结构变体",
                  "reference":"scripts/example_step_model.py::build_model"}
        features += ["顶面进油孔连通横孔", "右侧长圆贯通安装槽"]
        notes += ["直径 12 的竖孔从横孔内部开至顶面，底板未钻穿。",
                  "右安装圆孔改为两端半径 4、总长 24 的长圆槽；左安装圆孔保留。"]
        samples += [("新增顶部孔开通",(50,60,70),False),("顶部孔侧壁材料",(58,60,70),True),
                    ("槽侧保留材料",(76,24,6),True)]
        for z in (1,6,11):
            samples += [(f"长圆槽左端贯通 z={z}",(76,18,z),False),
                        (f"长圆槽右端贯通 z={z}",(92,18,z),False)]
    else:
        samples += [("右安装孔贯通",(84,18,6),False),("横孔上方原材料",(50,60,70),True)]
    return _finish(cq,shape,points=points,centerlines=axes,parameters=params,source=source,
        features=features,notes=notes,checks=_witness_checks(shape,samples),expected_volume=expected,
        source_mode="dimensioned",
        assumptions=["原 example_step_model 是给定尺寸的教学模型，单位 mm；尺寸不是从原件照片量取。"] +
                    (["本变体自拟直径 12 的顶部连通孔和右侧总长 24、宽 8 的长圆槽，其余沿用原参数。"] if feed_slot else []))


def build_skill_complex_case(key):
    """Build one approved complex example, including executable checks.

    ``points`` contains only final-boundary landmarks. ``centerlines`` contains
    world-coordinate 3D polylines, not projected coordinates. Unknown keys are
    rejected; callers must not silently replace a requested example.
    """
    if not isinstance(key,str) or key not in CASE_KEYS:
        raise ValueError(f"Unknown complex skill case: {key!r}")
    import cadquery as cq
    builders = {"three_rib_bracket":_three_rib,"ear_connected_holes":_ear,
        "semicylinder_d_union":_semicylinder,"notched_pyramid":_pyramid,
        "stepped_wing_lug":_stepped_lug,"dimensioned_bracket":_bracket,
        "ear_fork_slot":lambda module:_ear(module,fork=True),
        "bracket_feed_slot":lambda module:_bracket(module,feed_slot=True)}
    return builders[key](cq)
