#!/usr/bin/env python3
"""Twelve genuinely composite solids from 机械制图 第7版, chapter four.

``build_textbook_complex_case(key)`` returns the same source-solid contract as
``projection_solid_cases`` plus source/complexity metadata.  Every view must be
derived from this one BRep.  World axes remain x right, y back, z up (mm).

Eleven examples preserve the textbook's structural constraints with explicitly
authored dimensions.  Only the final cone/cylinder example uses dimensions
printed in table 4-3.  No sampled outline or bounding-box corner defines any
solid or teaching point.  Selected points are on actual, nonsmooth BRep edges;
periodic surface seams and smooth face junctions are excluded from selection.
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

from projection_solid_cases import _check, _finish, _small_residual, build_solid_case


CASE_KEYS = (
    "hex_prism_triangular_bore",
    "slotted_cylindrical_connector",
    "dual_cut_triangular_bore_cylinder",
    "three_plane_cut_cone",
    "sphere_valve_core",
    "double_flat_toroidal_flange",
    "hemisphere_rectangular_lug",
    "offset_bored_hemisphere",
    "offset_frustum_sphere_union",
    "oblique_cylinder_union",
    "hemisphere_cylinder_three_body",
    "dimensioned_cone_cylinder_union",
)

_CATALOG = {
    CASE_KEYS[0]: ("三棱柱通孔六棱柱", "图4-20，印刷页134–135", ("跨三个棱面的孔口折线", "前后贯通三棱柱孔", "孔壁隐藏棱")),
    CASE_KEYS[1]: ("叉槽与凸榫圆柱接头", "图4-23、图4-24，印刷页137–139", ("端部矩形叉槽", "另一端上下切除的凸榫", "圆柱与多个切平面相交")),
    CASE_KEYS[2]: ("三棱柱通孔圆柱的双平面截切", "图4-25，印刷页139–140", ("三棱柱通孔", "水平与正垂斜面组合截切", "外柱面及孔壁同时截切")),
    CASE_KEYS[3]: ("三平面组合截切圆锥", "图4-28，印刷页143–145（图在144页）", ("过顶截平面的两素线", "侧平截面的圆弧", "非过顶平行素线截面的抛物线", "切平面之间的实际交棱")),
    CASE_KEYS[4]: ("带通孔和贯通槽的球阀芯", "图4-31，印刷页146–148（图在147页）", ("球体两侧切平面", "侧向圆柱通孔", "顶部前后贯通矩形槽")),
    CASE_KEYS[5]: ("双侧切平面的环面过渡法兰", "图4-32、图4-33，印刷页149–150", ("圆柱与凹环面相切", "凹环面与法兰顶面相切", "前后双平面切环面曲线")),
    CASE_KEYS[6]: ("四棱柱与半球相贯体", "图4-34，印刷页150–152", ("四个平面分别与球面相交", "非平面闭合相贯边", "并集内部棱裁除")),
    CASE_KEYS[7]: ("偏轴圆柱通孔半球", "图4-38，印刷页154–156（图在155页）", ("偏轴圆柱通孔", "上孔口空间曲线", "底部平面圆孔口及内孔壁")),
    CASE_KEYS[8]: ("偏轴圆台与球相贯体", "图4-42、图4-43，印刷页159–161", ("锥轴不穿球心", "球面与锥面相交的空间曲线", "有限圆台单侧并入球体")),
    CASE_KEYS[9]: ("斜轴两圆柱相贯体", "图4-44，印刷页161–163", ("正平斜轴圆柱", "侧垂轴主圆柱", "非正交单侧相贯与斜端圆面")),
    CASE_KEYS[10]: ("半球与两圆柱的组合相贯体", "图4-47，印刷页164–165", ("半球与大圆柱相切", "小圆柱分段与两曲面相交", "前后两个三面共点")),
    CASE_KEYS[11]: ("教材实尺寸圆锥圆柱相贯体", "图4-39，印刷页156–159；表4-3，印刷页174–175", ("有限侧向圆柱并入圆锥", "非平面相贯曲线", "教材给定实体尺寸")),
}


def _box(cq, minimum, maximum):
    return cq.Solid.makeBox(*(b-a for a, b in zip(minimum, maximum)), pnt=minimum)


def _xz_prism(cq, polygon, y_front=-75.0, y_back=5.0):
    """Extrude an x/z profile across the entire teaching y envelope."""
    plane = cq.Plane(origin=(0, y_back, 0), xDir=(1, 0, 0), normal=(0, -1, 0))
    return cq.Workplane(plane).polyline(polygon).close().extrude(y_back-y_front).val()


def _yz_prism(cq, polygon, x_start=-75.0, length=80.0, cy=-35.0, cz=30.0):
    plane = cq.Plane(origin=(x_start, cy, cz), xDir=(0, 1, 0), normal=(1, 0, 0))
    return cq.Workplane(plane).polyline(polygon).close().extrude(length).val()


def _physical_edges(shape):
    """Exclude periodic seams and C1 face junctions from teaching marks.

    Adjacent outward normals agree along a smooth sphere/cylinder or
    torus/cylinder junction. A seam only bounds one distinct face. Both may be
    stored in BRep topology without being a physical object crease.
    """
    faces = shape.Faces()
    result = []
    for edge in shape.Edges():
        if edge.Length() <= 1e-7:
            continue
        adjacent = [face for face in faces if any(edge.isSame(other) for other in face.Edges())]
        if len(adjacent) < 2:
            continue
        point = edge.positionAt(.5)
        normals = [face.normalAt(point) for face in adjacent]
        if all(abs(normals[0].dot(normal)) > 1-1e-8 for normal in normals[1:]):
            continue
        result.append(edge)
    return result


def _boundary_points(shape, priority=(), count=8):
    """Select spread-out points from actual edge parametrizations only."""
    edges = _physical_edges(shape)
    if not edges:
        raise RuntimeError("No physical boundary edges available for this complex case")
    selected = []

    def append_unique(target, raw):
        point = [float(value) for value in raw]
        if not any(math.dist(point, old) < 1e-6 for old in target):
            target.append(point)

    for point in priority:
        append_unique(selected, point)
    pool = []
    # Only a fallback pool: the builders seed significant endpoints/extrema
    # explicitly, so distant end circles cannot displace small bore rims.
    ordered = sorted(edges, key=lambda edge: (edge.geomType() == "LINE", -edge.Length()))
    for edge in ordered:
        for fraction in (.5, 0, 1, .25, .75):
            append_unique(pool, edge.positionAt(fraction).toTuple())
    while len(selected) < count:
        candidates = [point for point in pool if not any(math.dist(point, old) < 1e-6 for old in selected)]
        if not candidates:
            raise RuntimeError("Not enough distinct physical boundary points")
        choice = candidates[0] if not selected else max(candidates, key=lambda p: min(math.dist(p, old) for old in selected))
        selected.append(choice)
    return {chr(65+i): point for i, point in enumerate(selected[:count])}


def _edges_between(shape, first_type, second_type):
    """Physical intersection segments shared by the requested face types."""
    expected = sorted((first_type, second_type))
    result = []
    faces = shape.Faces()
    for edge in _physical_edges(shape):
        adjacent = [face.geomType() for face in faces
                    if any(edge.isSame(other) for other in face.Edges())]
        if sorted(adjacent) == expected:
            result.append(edge)
    return result


def _operation_check(name, before, after, operation):
    first, last = before.Volume(tol=1e-9), after.Volume(tol=1e-9)
    passed = 0 < last < first-1e-5 if operation == "cut" else last > first+1e-5
    return _check(name, {"before_mm3": first, "after_mm3": last}, "strict physical "+operation, passed)


def _probes(shape, material=(), void=()):
    result = []
    for expected, points in ((True, material), (False, void)):
        for index, point in enumerate(points):
            measured = shape.isInside(tuple(point), 1e-7)
            result.append(_check(("material_" if expected else "void_")+str(index),
                                 {"point": list(point), "inside": measured}, expected, measured == expected))
    return result


def _complete(cq, key, shape, parameters, axes=(), *, checks=(), notes=(), priority=(), count=8, coverage=()):
    shape = shape.clean()
    points = _boundary_points(shape, priority, count)
    physical_edges = _physical_edges(shape)
    point_residual = max(min(cq.Vertex.makeVertex(*p).distance(e) for e in physical_edges) for p in points.values())
    label, reference, features = _CATALOG[key]
    dimensioned = key == CASE_KEYS[-1]
    basis = "textbook_dimensions" if dimensioned else "textbook_structure_dimensions_self_authored"
    source = {"label": "机械制图 第7版 · "+label, "basis": basis, "reference": reference}
    source_note = ("采用教材表4-3明确给出的尺寸；整体平移不改变尺寸或轴线相对位置。" if dimensioned else
                   "依据教材图形的结构与相交条件建模；尺寸为教学自拟值，不是对无尺寸扫描图的尺寸复刻。")
    parameters = {**parameters, "kind": key,
                  "boundary_point_method": "actual BRep edge samples; no seam, smooth junction, or bounding-box corner"}
    coverage_checks = []
    for name, edges, minimum in coverage:
        if not edges:
            raise RuntimeError(f"Required structural curve missing: {name}")
        for index, edge in enumerate(edges):
            hits = sum(cq.Vertex.makeVertex(*point).distance(edge) < 2e-6 for point in points.values())
            coverage_checks.append(_check(f"{name}_{index}_selected_point_count", hits,
                                          f">= {minimum}", hits >= minimum))
    result = _finish(cq, shape, points, list(axes), parameters, [source_note, *notes],
                     extra_checks=[*checks, *coverage_checks,
                                   _small_residual("physical_edge_point_distance_mm", point_residual)], edge_points=True)
    result.update(source=source, complexity_features=list(features), selected_point_names=list(points),
                  source_mode="dimensioned", assumptions=[source_note])
    return result


def _hex_bore(cq, key):
    cx, cy, radius, z0, height = -35., -35., 26., 5., 53.
    vertices = [(cx+radius*math.cos(i*math.pi/3), cy+radius*math.sin(i*math.pi/3)) for i in range(6)]
    body = cq.Workplane("XY", origin=(0, 0, z0)).polyline(vertices).close().extrude(height).val()
    triangle = [(-55., 16.), (-15., 16.), (-35., 48.)]
    cutter = _xz_prism(cq, triangle)
    shape = body.cut(cutter).clean()
    # All seven front-lip vertices, including its lower crease points, plus
    # three corresponding rear corners come before generic extent fillers.
    front_y = lambda x: cy-math.sqrt(3)*(radius/2 if abs(x-cx)<=radius/2 else radius-abs(x-cx))
    lip_xz = [(-55.,16.),(-48.,27.2),(-35.,48.),(-22.,27.2),(-15.,16.),(-22.,16.),(-48.,16.)]
    priority = [[x,front_y(x),z] for x,z in lip_xz]
    priority += [[x,2*cy-front_y(x),z] for x,z in (lip_xz[0],lip_xz[2],lip_xz[4])]
    checks = [_operation_check("triangular_through_bore_removes_material", body, shape, "cut")]
    checks += _probes(shape, [(-35, -35, 10)], [(-35, y, 30) for y in (-55, -35, -15)])
    return _complete(cq, key, shape, {"hex_prism": {"center": [cx, cy, z0], "radius": radius, "height": height},
                                     "bore": {"axis": [0, 1, 0], "triangle_xz": triangle}},
                     [[[cx, cy, z0-3], [cx, cy, z0+height+3]]], checks=checks, priority=priority, count=12,
                     notes=["三棱柱孔横贯六棱柱，前后孔口各跨三个棱面；孔内真实棱线必须另行判断显隐。"])


def _connector(cq, key):
    body = cq.Solid.makeCylinder(19, 58, (-64, -35, 31), (1, 0, 0))
    fork = body.cut(_box(cq, (-65, -42, 0), (-40, -28, 70)))
    shape = fork.cut(_box(cq, (-25, -70, 38), (0, 0, 70))).cut(_box(cq, (-25, -70, 0), (0, 0, 24))).clean()
    checks = [_operation_check("left_fork_cut", body, fork, "cut"), _operation_check("right_tongue_cuts", fork, shape, "cut")]
    checks += _probes(shape, [(-55, -47, 31), (-12, -35, 31)], [(-55, -35, 31), (-12, -35, 45), (-12, -35, 17)])
    return _complete(cq, key, shape, {"cylinder": {"origin": [-64, -35, 31], "axis": [1, 0, 0], "radius": 19, "length": 58},
                                     "fork": {"end_x": -40, "width_y": 14}, "tongue": {"start_x": -25, "z_range": [24, 38]}},
                     [[[-67, -35, 31], [-3, -35, 31]]], checks=checks,
                     notes=["图4-23与图4-24是同一接头的分析与完成过程，本例只计一个模型；叉槽侧壁与凸榫上下平面方向不同。"])


def _dual_cut_bored_cylinder(cq, key):
    body = cq.Solid.makeCylinder(21, 58, (-64, -35, 30), (1, 0, 0))
    triangle = [(-11., -7.), (11., -7.), (0., 12.)]
    bored = body.cut(_yz_prism(cq, triangle))
    # One connected cutter has a horizontal bottom followed by a sloping
    # bottom: retained z <= max(17, 17 + (34/47)*(x+53)). Intersecting two
    # independent "below" half-spaces would incorrectly erase the high end.
    # Fig.4-25's plane reaches the right end circle's highest point. Rounding
    # this slope to .7 would clip an extra 1.1 mm off the end circle.
    slope = 34/47
    cutter = _xz_prism(cq, [(-75, 17), (-53, 17), (5, 17+slope*58), (5, 80), (-75, 80)])
    shape = bored.cut(cutter).clean()
    checks = [_operation_check("triangular_bore_cut", body, bored, "cut"), _operation_check("joined_two_plane_cut", bored, shape, "cut")]
    checks += _probes(shape, [(-60, -35, 12), (-10, -35, 45)], [(-60, -35, 20), (-10, -35, 30)])
    checks += [_small_residual("right_end_top_on_sloping_plane_mm", abs(51-(17+slope*47))),
               _small_residual("right_end_top_on_final_boundary_mm",
                               min(cq.Vertex.makeVertex(-6,-35,51).distance(face) for face in shape.Faces()))]
    priority = [[-53+(30+z-17)/slope,-35+y,30+z] for y,z in triangle]
    priority += [[-6,-35+y,30+z] for y,z in triangle]
    priority += [[-53,-35+sign*math.sqrt(21**2-13**2),17] for sign in (-1,1)]
    priority += [[-6,-35,51],[-53,-35,17],[-64,-35,9]]
    ellipse_edges = [edge for edge in _physical_edges(shape) if edge.geomType()=="ELLIPSE"]
    return _complete(cq, key, shape, {"cylinder": {"origin": [-64, -35, 30], "axis": [1, 0, 0], "radius": 21, "length": 58},
                                     "bore": {"triangle_yz_relative_to_axis": triangle},
                                     "cutting_planes": [{"normal": [0, 0, 1], "height": 17, "x_domain": [-64, -53]},
                                                        {"normal": [-slope, 0, 1], "point": [-53, -35, 17], "x_domain": [-53, -6]}]},
                     [[[-67, -35, 30], [-3, -35, 30]]], checks=checks, priority=priority, count=12,
                     coverage=[("slanted_outer_ellipse",ellipse_edges,2)],
                     notes=["先建立三棱柱通孔，再以相接的水平/正垂斜面削去上部；斜面同时切到外柱面和三面孔壁。",
                            "斜面在右端通过圆柱最高点，保留完整右端圆周；优先点包括三棱孔截口、右端孔口和两切面的交棱。"])


def _three_plane_cone(cq, key):
    apex, height, radius, tq, slope_p = [-64., -35., 30.], 56., 24., 40., .18
    k = radius/height
    qx = apex[0]+tq
    cone = cq.Solid.makeCone(0, radius, height, apex, (1, 0, 0))
    p_polygon = [(-75, apex[2]+slope_p*(-75-apex[0])), (5, apex[2]+slope_p*(5-apex[0])), (5, 90), (-75, 90)]
    under_p = cone.cut(_xz_prism(cq, p_polygon))
    # P limits the upper right part. The second cutter lies on the LEFT of
    # Q and ABOVE R. This makes the physical P-Q-R step shown in fig.4-28.
    r_polygon = [(-75, apex[2]+k*(-75-qx)), (qx, apex[2]), (qx, 90), (-75, 90)]
    shape = under_p.cut(_xz_prism(cq, r_polygon)).clean()
    r_point, r_normal, generator = [qx, apex[1], apex[2]], [-k, 0., 1.], [1., 0., k]
    parallel = abs(sum(a*b for a, b in zip(r_normal, generator)))
    apex_offset = abs(sum(n*(a-b) for n, a, b in zip(r_normal, apex, r_point)))/math.sqrt(1+k*k)
    parabolas = [edge for edge in shape.Edges() if edge.geomType() == "PARABOLA"]
    parabola_samples = [edge.positionAt(t).toTuple() for edge in parabolas for t in (0, .25, .5, .75, 1)]
    checks = [_operation_check("over_apex_plane_P_cut", cone, under_p, "cut"),
              _operation_check("joined_planes_Q_R_cut", under_p, shape, "cut"),
              _check("R_parallel_to_a_cone_generator_dot", parallel, "absolute dot <= 1e-12", parallel <= 1e-12),
              _check("R_does_not_pass_through_apex_mm", apex_offset, "> 1", apex_offset > 1),
              _check("actual_parabola_edge_count", len(parabolas), ">= 1", bool(parabolas))]
    if parabola_samples:
        checks += [_small_residual("parabola_on_R_plane_mm", max(abs(sum(n*(a-b) for n, a, b in zip(r_normal, p, r_point))) for p in parabola_samples)),
                   _small_residual("parabola_on_cone_mm", max(abs(math.hypot(p[1]-apex[1], p[2]-apex[2])-k*(p[0]-apex[0])) for p in parabola_samples))]
    # Two Q/R/cone endpoints and the lowest parabola point are real edges,
    # before adding the two P/Q/cone endpoints and the base P-line endpoints.
    priority = [[qx, apex[1]-k*tq, apex[2]], [qx, apex[1]+k*tq, apex[2]],
                [apex[0]+tq/2, apex[1], apex[2]-k*tq/2]]
    for t in (tq, height):
        for sign in (-1, 1):
            priority.append([apex[0]+t, apex[1]+sign*t*math.sqrt(k*k-slope_p*slope_p), apex[2]+slope_p*t])
    params = {"cone": {"apex": apex, "axis": [1, 0, 0], "radius": radius, "height": height},
              "cutting_planes": {"P": {"point": apex, "normal": [-slope_p, 0, 1], "passes_apex": True},
                                  "Q": {"point": r_point, "normal": [1, 0, 0]},
                                  "R": {"point": r_point, "normal": r_normal, "parallel_generator": generator, "passes_apex": False}}}
    return _complete(cq, key, shape, params, [[[-67, -35, 30], [-5, -35, 30]]], checks=checks, priority=priority, count=9,
                     notes=["P的延长面通过锥顶，Q垂直锥轴；R与素线(1,0,R/H)平行但不通过锥顶，实际保留抛物线型截边。",
                            "三截面按P-Q-R折阶相接；不能把三个无限保留半空间简单求交替代该组合截切。"])


def _valve(cq, key):
    center, radius = [-35., -35., 32.], 27.
    sphere = cq.Solid.makeSphere(radius, center, angleDegrees1=-90, angleDegrees2=90)
    flats = sphere.intersect(_box(cq, (-57, -75, 0), (-13, 5, 70)))
    bored = flats.cut(cq.Solid.makeCylinder(7, 80, (-75, -35, 32), (1, 0, 0)))
    shape = bored.cut(_box(cq, (-39, -75, 48), (-31, 5, 75))).clean()
    priority = [[x,-35+dy,32+dz] for x in (-57,-13)
                for dy,dz in ((-7,0),(7,0),(0,-7),(0,7))]
    front_back = math.sqrt(radius**2-4**2-16**2)
    priority += [[-39,-35+sign*front_back,48] for sign in (-1,1)]
    priority += [[x,-35,32+math.sqrt(radius**2-4**2)] for x in (-39,-31)]
    checks = [_operation_check("two_side_flats", sphere, flats, "cut"), _operation_check("side_round_bore", flats, bored, "cut"),
              _operation_check("top_through_slot", bored, shape, "cut")]
    checks += _probes(shape, [(-35, -35, 44)], [(-35, -35, 32), (-35, -35, 53), (-60, -35, 32)])
    return _complete(cq, key, shape, {"sphere": {"center": center, "radius": radius}, "side_flat_x": [-57, -13],
                                     "bore": {"origin": [-75, -35, 32], "axis": [1, 0, 0], "radius": 7},
                                     "slot": {"x_range": [-39, -31], "floor_z": 48, "axis": [0, 1, 0]}},
                     [[[-65, -35, 32], [-5, -35, 32]], [[-35, -65, 32], [-35, -5, 32]]], checks=checks,
                     priority=priority, count=12,
                     coverage=[("valve_bore_rim",_edges_between(shape,"CYLINDER","PLANE"),4)],
                     notes=["球体两侧削平，横向圆孔贯穿；顶部凹槽前后贯通，包含两侧壁和水平槽底，三种去料分别执行。"])


def _toroidal_flange(cq, key):
    cx, cy, neck_radius, minor, major, zc = -35., -35., 11., 9., 20., 22.
    # Circle centre (r,z)=(20,22); its lower-left quarter gives a concave
    # toroidal transition, tangent to z=13 and r=11, not a straight chamfer.
    profile = (cq.Workplane("XZ", origin=(cx, cy, 0)).moveTo(0, 5).lineTo(27, 5).lineTo(27, 13).lineTo(20, 13)
               .threePointArc((major-minor/math.sqrt(2), zc-minor/math.sqrt(2)), (neck_radius, zc))
               .lineTo(neck_radius, 55).lineTo(0, 55).close())
    body = profile.revolve(360, (0, 0), (0, 1)).val()
    shape = body.intersect(_box(cq, (-70, -53, 0), (0, -17, 70))).clean()
    tori = [face for face in shape.Faces() if face.geomType() == "TORUS"]
    checks = [_operation_check("front_and_back_flat_cuts", body, shape, "cut"),
              _check("real_torus_face_count", len(tori), ">= 1", bool(tori))]
    if tori:
        for label, point, direction in (("neck", [-24, -35, 22], [1, 0, 0]), ("flange", [-15, -35, 13], [0, 0, 1])):
            face = min(tori, key=lambda f: cq.Vertex.makeVertex(*point).distance(f))
            normal_error = abs(1-abs(sum(a*b for a, b in zip(face.normalAt(tuple(point)).toTuple(), direction))))
            checks += [_small_residual(label+"_tangent_point_on_torus_mm", cq.Vertex.makeVertex(*point).distance(face)),
                       _check(label+"_tangent_normal_error", normal_error, "dimensionless <= 1e-9", normal_error <= 1e-9)]
    priority=[]
    for y in (-53,-17):
        offset=abs(y-cy)
        half_width=math.sqrt(major**2-offset**2)
        peak_z=zc-math.sqrt(minor**2-(major-offset)**2)
        priority += [[cx-half_width,y,13],[cx,y,peak_z],[cx+half_width,y,13]]
    return _complete(cq, key, shape, {"axis": [0, 0, 1], "center_xy": [cx, cy],
                                     "neck": {"radius": neck_radius, "z_range": [22, 55]},
                                     "flange": {"radius": 27, "z_range": [5, 13]},
                                     "torus": {"major_radius": major, "minor_radius": minor, "center": [cx, cy, zc], "concave": True},
                                     "cutting_planes_y": [-53, -17]},
                     [[[cx, cy, 2], [cx, cy, 58]]], checks=checks, priority=priority, count=10,
                     coverage=[("torus_flat_cut",_edges_between(shape,"TORUS","PLANE"),3)],
                     notes=["用精确圆弧回转生成凹环面；其上端与小圆柱、下端与法兰顶平面相切。前后切平面穿过环面与法兰。",
                            "光滑相切接缝只是曲面分界，不能画成实体折棱；保留真实截面边和轮廓线。"])


def _hemisphere_lug(cq, key):
    center, radius = [-30., -35., 5.], 26.
    hemisphere = cq.Solid.makeSphere(radius, center, angleDegrees1=0, angleDegrees2=90)
    lug = _box(cq, (-66, -44, 10), (-30, -26, 23))
    shape = hemisphere.fuse(lug).clean()
    priority = []
    for y in (-44., -26.):
        for z in (10., 23.):
            priority.append([center[0]-math.sqrt(radius*radius-(y-center[1])**2-(z-center[2])**2), y, z])
    checks = [_operation_check("rectangular_lug_union", hemisphere, shape, "union"),
              _small_residual("four_wall_junctions_on_sphere_mm", max(abs(math.dist(p, center)-radius) for p in priority))]
    return _complete(cq, key, shape, {"hemisphere": {"center": center, "radius": radius},
                                     "lug": {"minimum": [-66, -44, 10], "maximum": [-30, -26, 23]}},
                     [[[center[0], center[1], 2], [center[0], center[1], 34]], [[-69, -35, 16.5], [-27, -35, 16.5]]],
                     checks=checks, priority=priority,
                     notes=["图4-34实际画四棱柱并入半球形成凸出部；本例忠于该并集，不把它误称为图中已有的方孔。",
                            "四面各产生球面圆弧，并集后原先埋入另一实体的面与棱不再属于外边界。"])


def _bored_hemisphere(cq, key):
    center, radius, bore_center, bore_radius = [-31., -35., 5.], 27., [-41., -35., 4.], 11.
    hemisphere = cq.Solid.makeSphere(radius, center, angleDegrees1=0, angleDegrees2=90)
    bore = cq.Solid.makeCylinder(bore_radius, 40, bore_center, (0, 0, 1))
    shape = hemisphere.cut(bore).clean()
    rim = []
    for i in range(8):
        angle = i*math.pi/4
        x, y = bore_center[0]+bore_radius*math.cos(angle), bore_center[1]+bore_radius*math.sin(angle)
        rim.append([x, y, center[2]+math.sqrt(radius*radius-(x-center[0])**2-(y-center[1])**2)])
    priority = rim+[[-30, -35, 5], [-52, -35, 5]]
    checks = [_operation_check("offset_vertical_through_bore", hemisphere, shape, "cut"),
              _small_residual("upper_rim_on_sphere_mm", max(abs(math.dist(p, center)-radius) for p in rim)),
              _small_residual("upper_rim_on_bore_mm", max(abs(math.hypot(p[0]-bore_center[0], p[1]-bore_center[1])-bore_radius) for p in rim)),
              _check("upper_rim_height_range_mm", max(p[2] for p in rim)-min(p[2] for p in rim), "> 5", max(p[2] for p in rim)-min(p[2] for p in rim) > 5)]
    return _complete(cq, key, shape, {"hemisphere": {"center": center, "radius": radius},
                                     "bore": {"origin": bore_center, "axis": [0, 0, 1], "radius": bore_radius, "length": 40},
                                     "upper_rim_points": rim},
                     [[[-31, -35, 2], [-31, -35, 35]], [[-41, -35, 2], [-41, -35, 35]]],
                     checks=checks, priority=priority, count=10,
                     notes=["偏轴通孔上口同时落在球面与圆柱孔壁上，是空间闭合曲线；底口位于半球底平面，是圆。"])


def _offset_frustum_sphere(cq, key):
    center, sphere_radius, origin = [-30., -35., 28.], 25., [-40., -35., 20.]
    sphere = cq.Solid.makeSphere(sphere_radius, center, angleDegrees1=-90, angleDegrees2=90)
    frustum = cq.Solid.makeCone(12, 7, 44, origin, (0, 0, 1))
    # OCCT 7.8 can miss this sphere/cone intersection when both periodic
    # seams occupy their shared symmetry plane. Move only the frustum's
    # parameter seam by 90 degrees about its OWN axis. The rotationally
    # symmetric geometric set, dimensions and world placement are identical.
    frustum = frustum.rotate(origin, [origin[0], origin[1], origin[2]+1], 90)
    shape = sphere.fuse(frustum).clean()
    radial_offset = math.dist(center[:2], origin[:2])
    checks = [_operation_check("offset_frustum_union", sphere, shape, "union"),
              _check("cone_axis_offset_from_sphere_center_mm", radial_offset, 10., abs(radial_offset-10) < 1e-12),
              _check("frustum_base_fully_inside_sphere", math.hypot(radial_offset+12, origin[2]-center[2]),
                     f"< {sphere_radius}", math.hypot(radial_offset+12, origin[2]-center[2]) < sphere_radius),
              _check("sphere_frustum_positive_overlap_mm3", sphere.Volume()+frustum.Volume()-shape.Volume(),
                     "> 0", sphere.Volume()+frustum.Volume()-shape.Volume() > 1e-5)]
    # Solve the upper intersection on eight generators, preserving the four
    # special symmetry/front/back points specified by fig.4-42.
    radial_slope=(7-12)/44
    intercept=12-radial_slope*origin[2]
    dx,dy=origin[0]-center[0],origin[1]-center[1]
    priority=[]
    for index in range(8):
        theta=index*math.pi/4
        dot=dx*math.cos(theta)+dy*math.sin(theta)
        aa=1+radial_slope**2
        bb=2*radial_slope*(intercept+dot)-2*center[2]
        cc=intercept**2+2*intercept*dot+dx*dx+dy*dy+center[2]**2-sphere_radius**2
        z=(-bb+math.sqrt(bb*bb-4*aa*cc))/(2*aa)
        local_r=intercept+radial_slope*z
        priority.append([origin[0]+local_r*math.cos(theta),origin[1]+local_r*math.sin(theta),z])
    checks += [_small_residual("selected_generators_on_sphere_mm",
                               max(abs(math.dist(p,center)-sphere_radius) for p in priority)),
               _small_residual("selected_generators_on_frustum_mm",
                               max(abs(math.hypot(p[0]-origin[0],p[1]-origin[1])-(intercept+radial_slope*p[2])) for p in priority))]
    return _complete(cq, key, shape, {"sphere": {"center": center, "radius": sphere_radius},
                                     "frustum": {"origin": origin, "axis": [0, 0, 1], "bottom_radius": 12, "top_radius": 7, "height": 44}},
                     [[[-30, -35, 0], [-30, -35, 56]], [[-40, -35, 17], [-40, -35, 67]]], checks=checks,
                     priority=priority, count=10,
                     coverage=[("frustum_sphere_intersection",_edges_between(shape,"CONE","SPHERE"),8)],
                     notes=["圆台轴距球心10 mm，圆台下底全部埋入球中，上端伸出；不能用同轴相交圆替代其空间相贯线。"])


def _oblique_cylinders(cq, key):
    main_origin, main_radius, main_length = [-64., -35., 24.], 17., 56.
    branch_origin, branch_axis, branch_radius, branch_length = [-56., -35., 57.], [.8, 0., -.6], 9., 43.
    main = cq.Solid.makeCylinder(main_radius, main_length, main_origin, (1, 0, 0))
    branch = cq.Solid.makeCylinder(branch_radius, branch_length, branch_origin, branch_axis)
    shape = main.fuse(branch).clean()
    end = [a+branch_length*b for a, b in zip(branch_origin, branch_axis)]
    # Entire end disk is embedded: its radial z/y distance from the main
    # axis is bounded by centre distance plus branch radius.
    embedded_bound = abs(end[2]-main_origin[2])+branch_radius
    checks = [_operation_check("oblique_side_branch_union", main, shape, "union"),
              _check("axis_angle_degrees", math.degrees(math.acos(.8)), "0 < angle < 90", 0 < math.degrees(math.acos(.8)) < 90),
              _check("inner_branch_end_embedded_radius_bound_mm", embedded_bound, f"< {main_radius}", embedded_bound < main_radius)]
    intersection_edges=_edges_between(shape,"CYLINDER","CYLINDER")
    priority=[edge.positionAt(fraction).toTuple() for edge in intersection_edges
              for fraction in (0,.25,.5,.75,1)]
    return _complete(cq, key, shape, {"main_cylinder": {"origin": main_origin, "axis": [1, 0, 0], "radius": main_radius, "length": main_length},
                                     "oblique_cylinder": {"origin": branch_origin, "axis": branch_axis, "radius": branch_radius, "length": branch_length}},
                     [[[-67, -35, 24], [-5, -35, 24]], [[a-3*b for a, b in zip(branch_origin, branch_axis)], [a+3*b for a, b in zip(end, branch_axis)]]],
                     checks=checks, priority=priority, count=10,
                     coverage=[("oblique_cylinder_intersection_segment",intersection_edges,5)],
                     notes=["支柱轴位于正平面内，与主柱轴夹角约36.87°；内端完全埋入主柱，只从一侧进入，避免产生教材未画的第二出口。",
                            "一条封闭空间相贯线在 BRep 中分成两段；两段都保留端点与一般点，不用远端圆周点替代。"])


def _three_body(cq, key):
    center, radius, small_radius = [-30., -35., 30.], 24., 17.
    main = cq.Solid.makeCylinder(radius, 25, (-30, -35, 5), (0, 0, 1))
    hemisphere = cq.Solid.makeSphere(radius, center, angleDegrees1=0, angleDegrees2=90)
    tangent_body = main.fuse(hemisphere).clean()
    branch = cq.Solid.makeCylinder(small_radius, 36, (-66, -35, 30), (1, 0, 0))
    shape = tangent_body.fuse(branch).clean()
    x = center[0]-math.sqrt(radius*radius-small_radius*small_radius)
    triple = [[x, center[1]-small_radius, center[2]], [x, center[1]+small_radius, center[2]]]
    priority = triple+[[x, center[1], center[2]+small_radius], [center[0]-radius, center[1], center[2]-small_radius]]
    checks = [_operation_check("hemisphere_added_to_main_cylinder", main, tangent_body, "union"),
              _operation_check("small_side_cylinder_union", tangent_body, shape, "union"),
              _small_residual("triple_points_on_sphere_mm", max(abs(math.dist(p, center)-radius) for p in triple)),
              _small_residual("triple_points_on_main_cylinder_mm", max(abs(math.hypot(p[0]-center[0], p[1]-center[1])-radius) for p in triple)),
              _small_residual("triple_points_on_small_cylinder_mm", max(abs(math.hypot(p[1]-center[1], p[2]-center[2])-small_radius) for p in triple))]
    return _complete(cq, key, shape, {"hemisphere": {"center": center, "radius": radius},
                                     "main_cylinder": {"origin": [-30, -35, 5], "axis": [0, 0, 1], "radius": radius, "height": 25},
                                     "side_cylinder": {"origin": [-66, -35, 30], "axis": [1, 0, 0], "radius": small_radius, "length": 36},
                                     "triple_points": triple},
                     [[[-30, -35, 2], [-30, -35, 57]], [[-69, -35, 30], [-27, -35, 30]]], checks=checks, priority=priority,
                     notes=["半球与大圆柱在赤道处相切，不能把光滑曲面分界画成实体边。小圆柱上半与球相交，下半与大圆柱相交。",
                            "前后两连接点同时满足球、大圆柱、小圆柱方程；各段相贯线按最终并集保留，不能叠加完整两两交线。"])


def _dimensioned(cq, key):
    original = build_solid_case("cone_cylinder_union")
    candidates = list(original["points"].values())
    priority = [candidates[i*len(candidates)//8] for i in range(8)]
    return _complete(cq, key, original["shape"], original["parameters"], original["centerlines"],
                     checks=original["checks"], notes=original["notes"], priority=priority)


_BUILDERS = dict(zip(CASE_KEYS, (_hex_bore, _connector, _dual_cut_bored_cylinder, _three_plane_cone, _valve,
                               _toroidal_flange, _hemisphere_lug, _bored_hemisphere, _offset_frustum_sphere,
                               _oblique_cylinders, _three_body, _dimensioned)))


def build_textbook_complex_case(key: str) -> dict:
    """Build one verified solid with 6–12 actual boundary teaching points.

    Additional keys are ``source`` (label/basis/reference),
    ``complexity_features`` and ``selected_point_names``.  Shape construction,
    boolean geometry, real-edge incidence and the important textbook
    constraints are calculated on every call. Invalid keys raise ValueError;
    a missing CadQuery/OCP backend raises RuntimeError, without a proxy solid.
    """
    if not isinstance(key, str) or key not in _BUILDERS:
        raise ValueError(f"Unknown complex textbook case {key!r}; choose one of {', '.join(CASE_KEYS)}")
    try:
        import cadquery as cq
    except ImportError as error:
        raise RuntimeError("CadQuery and OCP are required to build textbook complex solids") from error
    return _BUILDERS[key](cq, key)
