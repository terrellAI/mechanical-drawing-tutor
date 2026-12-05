"""Build the dimensioned part in book figures 5-46 to 5-52 in model units (mm)."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import math
import cadquery as cq
from cad_projection import project_shape
from mesh_export import mesh_from_shape


def bracket_stages():
    # X runs across the plates, the rear face is Y=0, Z=0 is the lowest face.
    s = math.sqrt(12**2-8**2)
    wall = (cq.Workplane("XZ").moveTo(-12,8).lineTo(-12,27)
            .threePointArc((0,39),(12,27)).lineTo(12,8).lineTo(s,8)
            .threePointArc((0,12),(-s,8)).close().val())
    ear_hole = cq.Workplane("XZ").center(0,27).circle(5).val()
    ring = (cq.Workplane("XZ").moveTo(-12,0).threePointArc((0,12),(12,0))
            .lineTo(5,0).threePointArc((0,5),(-5,0)).close().val())
    angle = math.asin(8/12)/2
    foot = (cq.Workplane("XZ").moveTo(s,8).lineTo(30,8).lineTo(30,2)
            .lineTo(15,2).lineTo(15,0).lineTo(12,0)
            .threePointArc((12*math.cos(angle),12*math.sin(angle)),(s,8)).close().val())
    other = foot.mirror("YZ")
    wires = [wall,ear_hole,foot,other,ring]
    sketch = cq.Compound.makeCompound(wires)
    def extrude(wire, depth):
        return cq.Solid.extrudeLinear(wire,[],(0,-depth,0))
    upright = extrude(wall,6)
    small = extrude(ear_hole,6)
    feet = [extrude(w,16) for w in (foot,other)]
    tube = extrude(ring,30)
    stack = lambda shapes: cq.Compound.makeCompound(shapes)
    combined = upright.cut(small).fuse(*feet,tube).clean()
    cutters = [cq.Solid.makeCylinder(4,10,(x,-8,10),(0,0,-1)) for x in (-20.5,20.5)]
    drilled = combined.cut(*cutters).clean()
    end = [e for e in drilled.Edges() if e.geomType()=="CIRCLE" and
           abs(e.Center().y+30)<.001 and abs(e.radius()-12)<.001]
    if len(end)!=1:
        raise ValueError("Expected a single outer semicircle for the front chamfer")
    final = drilled.chamfer(3,3,end).clean()
    if not final.isValid() or len(final.Solids())!=1:
        raise ValueError("Invalid final bracket")
    if not math.isclose(combined.Volume()-drilled.Volume(), 2*math.pi*4**2*6, abs_tol=.001):
        raise ValueError("Foot bores must pass through the full 6 mm local stock")
    box = final.BoundingBox()
    if any(abs(a-b)>1e-5 for a,b in zip((box.xlen,box.ylen,box.zlen),(60,30,39))):
        raise ValueError("Unexpected final extents")
    for point,inside in [((0,-3,27),False),((0,-3,35),True),((0,-15,3),False),
                         ((0,-15,10),True),((0,-29.5,11),False),((0,-29.5,8),True),
                         ((20.5,-8,5),False),((-20.5,-8,5),False),((28,-8,5),True)]:
        if final.isInside(point) != inside:
            raise ValueError(f"Material probe failed at {point}")
    return [(sketch,"端面草图","PLINE · ARC · CIRCLE · BOUNDARY","在 XZ 面建立五个闭合边界。耳孔中心高 27，孔径 10。半圆筒外半径 12、内半径 5。"),
            (stack([upright,small]),"拉伸竖板与孔刀体","EXTRUDE  6","朝 −Y 方向分别拉伸竖板和小圆。此时两者是独立体，孔位仍有材料。"),
            (stack([upright,small,*feet]),"拉伸左右水平板","EXTRUDE  16","同一草图平面起算，左右水平板各深 16，总宽 60。外侧板底比中部基面高 2。"),
            (stack([upright,small,*feet,tube]),"拉伸空心半圆柱","EXTRUDE  30","将半环截面沿相同方向拉伸 30。前端比两块水平板多伸出 14。"),
            (combined,"开耳孔并合为一体","SUBTRACT · UNION","从竖板减去小圆柱，再合并左右板和空心半圆柱。共面拼接缝随合并消失。"),
            (drilled,"钻两侧安装通孔","CIRCLE · EXTRUDE · MIRROR3D · SUBTRACT","两孔均为 Ø8，轴线沿 Z，中心距 41，各距外端 9.5，位于板深中点。刀体贯穿板厚。"),
            (final,"半圆筒前缘倒角","CHAMFER  3 × 45°","只选自由端的外半圆边。沿轴退 3、沿半径收 3，内孔边和水平板边保持原几何。")]


def pack_models():
    stages = bracket_stages()
    bounds = [-30,-30,0,30,0,39]
    result = []
    for i,(shape,title,command,note) in enumerate(stages):
        if i:
            mesh = mesh_from_shape(shape,.12)
        else:
            lines = []
            for edge in shape.Edges():
                points,_ = edge.sample(.07)
                for a,b in zip(points,points[1:]):
                    lines.extend([*a.toTuple(),*b.toTuple()])
            mesh = dict(positions=[],normals=[],edge_positions=lines,triangle_count=0,version=1)
        mesh = {k:mesh[k] for k in ("positions","normals","edge_positions","triangle_count","version")}
        for key in ("positions","normals","edge_positions"):
            mesh[key] = [round(v,4) for v in mesh[key]]
        mesh["bounds"] = bounds
        views = {}
        for view in ("front","top","left","iso"):
            if i:
                projected = project_shape(shape,view,.10)
                views[view] = {k:projected[k] for k in ("visible","hidden")}
            else:
                def to_view(point):
                    x,y,z = point
                    return {"front":(x,z),"top":(x,y),"left":(-y,z),
                            "iso":((x+y)/math.sqrt(2),(-x+y+2*z)/math.sqrt(6))}[view]
                views[view] = {"visible":[[to_view(p.toTuple()) for p in edge.sample(.07)[0]]
                                           for edge in shape.Edges()],"hidden":[]}
        result.append(dict(title=title,command=command,note=note,mesh=mesh,views=views))
    return result


def dimension_models():
    """Measured sections 5-25/26 and the complete 5-46 solid, all in book millimetres."""
    from ch56_projection import profile,primitive
    from ch56_catalog import solid_view
    from ch56_dimensions import dimension_sheets,validate_sheet
    def plate(length,depth,height,rear,r,pitch,d,hole_depth):
        x=length/2;front=rear-depth;t=r/math.sqrt(2)
        stock=profile("XY",0,height,[[-x,rear],[-x,front+r],["arc",[-x+r-t,front+r-t],[-x+r,front]],
                                     [x-r,front],["arc",[x-r+t,front+r-t],[x,front+r]],[x,rear]])
        for u in (-pitch/2,pitch/2):
            stock=stock.cut(cq.Solid.makeCylinder(d/2,height,(u,rear-hole_depth,0)))
        return stock
    base=plate(42,23,6,0,7,28,7,16)
    wall=profile("XZ",-8,5,[[-11,6],[11,6],[11,17],["arc",[0,28],[-11,17]]])
    bracket=base.fuse(wall).cut(cq.Solid.makeCylinder(5.5,5,(0,-8,17),(0,1,0))).clean()
    base=plate(90,60,14,-7,16,58,18,44)
    support=primitive("tangent-head",-19,12,14,45,60,25)
    barrel=cq.Solid.makeCylinder(25,50,(0,-50,60),(0,1,0))
    boss=cq.Solid.makeCylinder(13,30,(0,-26,60))
    rib=profile("YZ",-6,12,[[-67,14],[-19,14],[-19,60],[-41,60],[-41,34]])
    bearing=base.fuse(support,barrel,boss,rib).cut(cq.Solid.makeCylinder(13,50,(0,-50,60),(0,1,0)),
        cq.Solid.makeCylinder(7,30,(0,-26,60))).clean()
    def pack(shape):
        if not shape.isValid() or len(shape.Solids())!=1:raise ValueError("Invalid dimension study solid")
        sheets=dimension_sheets(shape)
        return dict(views={k:solid_view(shape,k) for k in ("front","top","left","iso")},sheets=sheets,
                    count=validate_sheet(shape,sheets))
    result={k:pack(s) for k,s in zip(("5-25","5-26d","5-46"),(bracket,bearing,bracket_stages()[-1][0]))}
    from dimension_reasoning import section_schemes,functional_dimensions
    for key,shape,scheme,h,d in zip(("5-25","5-26d"),(bracket,bearing),section_schemes(),(6,14),(23,60)):
        result[key]["functional"]=functional_dimensions(shape,scheme,h,d)
    return result
