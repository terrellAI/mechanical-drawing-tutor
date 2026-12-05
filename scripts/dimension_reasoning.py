"""Distinguish independently driving dimensions, justified readings and reference dimensions."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
from math import isclose

def validate_scheme(s):
    axes=s["datums"]
    if set(axes)!={"length","depth","height"} or not all(axes.values()):raise ValueError("缺三向基准")
    dims=s["dimensions"]
    if len({d["key"] for d in dims})!=len(dims):raise ValueError("重复标注")
    actual={d["key"]:d for d in dims}
    for key in s["required"]:
        if key not in actual:raise ValueError("遗漏定形或定位尺寸 "+key)
    for group in s.get("exclusive",[]):
        if sum(actual[k]["mode"]=="drive" for k in group if k in actual)!=1:
            raise ValueError("等价定形量须选一个驱动")
    for r in s["relations"]:
        expected=sum(actual[k]["value"]*factor for k,factor in r["terms"])
        d=actual.get(r["result"])
        if not d:continue
        if not isclose(d["value"],expected,abs_tol=.001):raise ValueError("尺寸链不闭合")
        if d["mode"]=="drive" and not (r.get("retained") and d.get("reason")):
            raise ValueError("派生尺寸重复驱动")
        if d["mode"]=="reference" and d.get("label")!=f'({d["value"]})':
            raise ValueError("参考尺寸缺括号")
    for d in dims:
        if d["mode"] not in ("drive","reference"):raise ValueError("未知尺寸用途")
    return True


def section_schemes():
    def dims(pairs):return [dict(key=k,value=v,mode="drive") for k,v in pairs]
    base=dims([("孔距",28),("孔后距",16),("底圆角",7),("底板长",42),("底板深",23),("板厚",6),("耳孔高",17),("圆头R",11),("耳孔直径",11),("底孔直径",7),("竖板厚",5),("后壁距",3)])
    for d in base:
        if d["key"] in ("底板长","底板深"):d["reason"]="独立表达底板加工外形，便于读图和加工"
    rules=[dict(result="底板长",terms=[["孔距",1],["底圆角",2]],retained=True),
           dict(result="底板深",terms=[["孔后距",1],["底圆角",1]],retained=True),
           dict(result="竖板高",terms=[["耳孔高",1],["板厚",-1],["圆头R",1]]),
           dict(result="总高",terms=[["耳孔高",1],["圆头R",1]])]
    datums=dict(length="左右对称面",depth="底板后壁",height="底面")
    bracket=dict(datums=datums,dimensions=base,required=[d["key"] for d in base],relations=rules)
    bearing=dims([("后端到板",7),("底板深",60),("孔距",58),("孔后距",44),("底孔直径",18),("总长",90),("总高",90)])
    bearing.append(dict(key="总深",value=67,mode="reference",label="(67)"))
    return [bracket,dict(datums={**datums,"depth":"轴承后端面"},dimensions=bearing,required=[d["key"] for d in bearing[:-1]],
                         relations=[dict(result="总深",terms=[["后端到板",1],["底板深",1]])])]


def functional_dimensions(shape,scheme,plate_height,plate_depth):
    """Measure the mounting-hole pair, envelope and datum chain of a textbook assembly."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from ch56_dimensions import box_of
    from math import dist
    bounds=box_of(shape)
    # Matching internal, through cylindrical faces on the base; axis location is
    # normalized at Z=0 so a different surface parametrization has no effect.
    axes=[]
    for face in shape.Faces():
        if face.geomType()!="CYLINDER":continue
        surf=BRepAdaptor_Surface(face.wrapped);c=surf.Cylinder()
        bb=face.BoundingBox()
        if (abs(c.Axis().Direction().Z())>.999 and abs(bb.zmin)<1e-5 and abs(bb.zlen-plate_height)<1e-5
                and surf.LastUParameter()-surf.FirstUParameter()>6.28):
            p=c.Location();axes.append(([p.X(),p.Y(),0],c.Radius()))
    if len(axes)!=2:raise ValueError("Expected two cylindrical base holes")
    (a,ra),(b,rb)=sorted(axes)
    if not isclose(ra,rb) or not isclose(a[1],b[1],abs_tol=1e-5):raise ValueError("Hole grouping requires aligned, equal bores")
    back=bounds[1]+plate_depth
    labels={d["key"]:d for d in scheme["dimensions"]}
    def span(key,p,q,axis,view):
        value=dist(p,q)
        if not isclose(labels[key]["value"],value,abs_tol=.001):raise ValueError("Functional dimension mismatch: "+key)
        return dict(key=key,points=[p,q],axis=axis,view=view,label=labels[key].get("label",f"{value:g}"))
    dims=[span("孔距",a,b,0,"top"),span("孔后距",b,[b[0],back,0],1,"top")]
    if not isclose(2*ra,labels["底孔直径"]["value"]):raise ValueError("Measured hole diameter differs")
    dims.append(dict(key="底板孔组",points=[[a[0]+ra,a[1],0]],axis=None,view="top",label=f"2×Ø{2*ra:g}"))
    low=[bounds[0],bounds[1],0]
    dims.append(span("底板长" if "底板长" in labels else "总长",low,[bounds[3],low[1],0],0,"top"))
    dims.append(span("底板深",low,[low[0],back,0],1,"top"))
    if "总深" in labels:
        dims.append(span("总深",low,[low[0],bounds[4],0],1,"top"))
    return dims
