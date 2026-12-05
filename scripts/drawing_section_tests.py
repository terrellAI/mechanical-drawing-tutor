"""Chapter study cases exercise reusable rules; textbook figure numbers are source references."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
from copy import deepcopy
import math
from dimension_reasoning import section_schemes,validate_scheme


def ambiguity():
    import cadquery as cq
    from ch56_catalog import solid_view
    from ch56_regression import discrepancy
    a=cq.Solid.makeBox(32,12,18);b=cq.Solid.makeBox(32,21,18)
    def difference(k):return discrepancy(solid_view(a,k)["visible"],solid_view(b,k)["visible"])
    if difference("front")>.12 or difference("left")<8.5:raise ValueError("多解回投失败")
    return "两个实体的主视轮廓重合，左视图的深度相差 9。"


def section_results(examples,models):
    from projection_constraints import validate_projection_contract
    from ch56_catalog import solid_view
    from ch56_regression import discrepancy
    from ch56_model import bracket_stages
    cases={r["id"]:r for r in examples}
    def lesson(key,v):return cases[key]["geometry"][0]["construction"][v]
    original=lesson("5-4","left");metrics=validate_projection_contract(original,require=True)
    bad=deepcopy(original);rule=next(p for p in bad["projection_contract"]["points"] if p["method"]=="transfer")
    byid={e["id"]:e for e in bad["scene"]["elements"]};byid[rule["turn"]]["at"][0]+=1
    def reject(fn):
        try:fn()
        except ValueError:return
        raise ValueError("错误变式未被拦截")
    reject(lambda:validate_projection_contract(bad,require=True))
    # A union of adjacent stock must equal the unsplit box in each view.
    import cadquery as cq
    a=cq.Solid.makeBox(10,8,6);b=cq.Solid.makeBox(10,8,6,(10,0,0))
    merged=a.fuse(b).clean();ref=cq.Solid.makeBox(20,8,6)
    for view in ("front","top","left"):
        if discrepancy(solid_view(merged,view)["visible"],solid_view(ref,view)["visible"])>.12:raise ValueError("共面拼接留缝")
    cut=cases["5-3"]["geometry"][0]
    for v,c in cut["construction"].items():
        report=validate_projection_contract(c,require=True)
        if not report["strokes"] or not cut["givenOutline"][v]:raise ValueError("补线题缺已知/待求")
    schemes=section_schemes()
    for s in schemes:validate_scheme(s)
    bad=deepcopy(schemes[1]);bad["dimensions"][-1]["mode"]="drive";reject(lambda:validate_scheme(bad))
    bad=deepcopy(schemes[0]);bad["dimensions"]=[d for d in bad["dimensions"] if d["key"]!="孔后距"];reject(lambda:validate_scheme(bad))
    alternative=ambiguity()
    shapes=bracket_stages()
    if len(models)!=len(shapes):raise ValueError("缺三维工步")
    from cad_projection import project_shape
    # Compare every emitted solid-stage view with the matching CAD shape, including hidden paths.
    for stage,(shape,*_) in zip(models[1:],shapes[1:]):
        for v in ("front","top","left","iso"):
            actual=stage["views"][v];expected=project_shape(shape,v,.10)
            for kind in ("visible","hidden"):
                if bool(actual[kind])!=bool(expected[kind]) or (expected[kind] and discrepancy(actual[kind],expected[kind])>.13):
                    raise ValueError("工步投影错位")
    return [f"例 5-4 左视图通过 {metrics['transfers']} 次坐标传递校验，转向点横移 1 单位会被拒绝。",
            "两个相邻长方体合并后，三视图与同尺寸整块的轮廓一致，共面接缝消失。",
            "例 5-3 的三个已知外轮廓分别保留，补入的每一笔均通过原有构造校验。",
            "图 5-25、5-26 的两组尺寸方案通过；孔后距漏标、把参考总宽当驱动尺寸均被拒绝。",
            alternative,"图 5-46 的草图与六个后续 CAD 工步已重建，逐步复核实体阶段的四个视向及显隐。"]
