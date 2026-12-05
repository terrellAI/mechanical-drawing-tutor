"""Generate model-based dimension sheets, then audit the serialized dimensions.

The datum frame is the minimum-X/Y/Z reference envelope. Axis station values
refer to that frame; complete machining tolerances and design intent require
the originating design. Display limits use mm in model space, px on the sheet.
"""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import math
import re
from itertools import combinations

AXES = "XYZ"
BASIS = {"front":(0,2),"top":(0,1),"left":(1,2)}
DIRECTIONS = {"front":(0,-1,0),"top":(0,0,1),"left":(-1,0,0)}
LABELS = {"level":"定位","extent":"总体","diameter":"圆柱直径","radius":"圆弧半径","sphere":"球半径",
          "major":"环面主半径","minor":"环面截面半径","angle":"圆锥半角","coneR":"圆锥基准半径",
          "planeAngle":"切面倾角"}
SYMBOL = {"diameter":"Ø","radius":"R","sphere":"SR","major":"R","minor":"R","coneR":"R"}
CORNER = ("xmin","ymin","zmin","xmax","ymax","zmax")


def box_of(shape):
    box=shape.BoundingBox()
    return [getattr(box,k) for k in CORNER]


def caliper(shape):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    box=box_of(shape)
    facts={}
    repeated={}
    def record(key,kind,value,point,view,axis=None):
        facts.setdefault(key,dict(key=key,kind=kind,value=round(value,5),point=[round(t,5) for t in point],
                                  view=view,axis=axis))
    for i,label in enumerate(AXES):
        point=box[:3].copy()
        point[i]=box[i+3]
        record("ext-"+label,"extent",box[i+3]-box[i],point,("front","top","front")[i],i)
    def station(i,point):
        v=point[i]-box[i]
        if .002<v<box[i+3]-box[i]-.002:
            record(f"pos-{AXES[i]}-{v:.4f}","level",v,point,("top","top","front")[i],i)
    for face in shape.Faces():
        kind=face.geomType()
        surface=BRepAdaptor_Surface(face.wrapped)
        point=list(face.Center().toTuple())
        if kind=="PLANE":
            n=surface.Plane().Axis().Direction().Coord()
            i=max(range(3),key=lambda a:abs(n[a]))
            if abs(n[i])>1-1e-7:
                station(i,point)
            else:
                # Locate an inclined plane by its normal inclinations and a
                # vertex (not by measuring its projected intersection curve).
                for vertex in face.Vertices()[:1]:
                    q=vertex.Center().toTuple()
                    for j in range(3): station(j,q)
                for j in range(3):
                    angle=math.degrees(math.acos(min(1,abs(n[j]))))
                    if .01<angle<89.99:
                        name=f"plane-{tuple(round(x,4) for x in n)}-{j}"
                        record(name,"planeAngle",angle,point,("front","top","left")[j])
            continue
        if kind not in ("CYLINDER","SPHERE","CONE","TORUS"):
            continue
        geom={"CYLINDER":surface.Cylinder,"SPHERE":surface.Sphere,"CONE":surface.Cone,"TORUS":surface.Torus}[kind]()
        center=geom.Location().Coord()
        direction=geom.Axis().Direction().Coord() if kind!="SPHERE" else (0,0,1)
        axis=max(range(3),key=lambda j:abs(direction[j]))
        view=("left","front","top")[axis]
        # Locate perpendicular coordinates of the axis. Its arbitrary origin
        # along its own axis must never become a positioning dimension.
        if max(abs(x) for x in direction)>.99999:
            for j in range(3):
                if j!=axis or kind=="SPHERE":station(j,center)
        if kind=="CYLINDER":
            full=surface.LastUParameter()-surface.FirstUParameter()>=2*math.pi-1e-6
            metrics=[("diameter",2*geom.Radius())] if full else [("radius",geom.Radius())]
        elif kind=="SPHERE":metrics=[("sphere",geom.Radius())]
        elif kind=="CONE":metrics=[("angle",abs(math.degrees(geom.SemiAngle())))]
        else:metrics=[("major",geom.MajorRadius()),("minor",geom.MinorRadius())]
        # Place leaders on an actual point of this trimmed surface, choosing
        # a real trimming edge (surface centroids can lie in free space).
        anchor=max(face.Edges(),key=lambda e:e.Length()).positionAt(.31).toTuple()
        for typ,num in metrics:
            # Separate distinct features. Coaxial portions at the same radius
            # share one form dimension; positions are handled independently.
            loc=tuple(round(center[i]-sum(a*b for a,b in zip(center,direction))*direction[i],4) for i in range(3)) if kind!="SPHERE" else tuple(round(v,4) for v in center)
            orient=tuple(round(v*(1 if direction[axis]>=0 else -1),4) for v in direction)
            feature=f"{typ}-{num:.5f}-{orient}-{loc}"
            if typ=="diameter":
                # Group only equal full cylinders with parallel axes, equal
                # axial intervals, and the same internal/external surface sense.
                limits=[sum(a*b for a,b in zip(v.Center().toTuple(),orient)) for v in face.Vertices()]
                span=tuple(round(fn(limits),4) for fn in (min,max)) if limits else ()
                signature=(typ,round(num,5),orient,span,str(face.wrapped.Orientation()))
                group=repeated.setdefault(signature,{"key":feature,"locations":set()})
                group["locations"].add(loc)
                feature=group["key"]
            record(feature,typ,num,anchor,view)
            if typ=="diameter":
                facts[feature]["quantity"]=len(group["locations"])

    return list(facts.values())


def sheet_xy(point,view,area):
    i,j=BASIS[view]
    u=-point[i] if view=="left" else point[i]
    return [round(area["x"]+(u-area["u"])*area["scale"],3),
            round(area["y"]-(point[j]-area["v"])*area["scale"],3)]


def dimension_sheets(shape):
    box=box_of(shape)
    facts=caliper(shape)
    # Group only repeated analytic features with identical form & orientation;
    # their independent locations remain in the baseline station dimensions.
    dims=[]
    for fact in facts:
        dim=dict(fact)
        if dim["kind"]=="planeAngle":
            dim["normal_axis"]=AXES[int(dim["key"].split("-")[-1])]
        val=fmt(dim["value"])
        qty=dim.get("quantity",1)
        dim["label"]=(str(qty)+"×" if qty>1 else "")+SYMBOL.get(dim["kind"],"")+val+("°" if dim["kind"] in ("angle","planeAngle") else "")
        dims.append(dim)
    sheets=[]
    for view,(a,b) in BASIS.items():
        u=-box[4] if view=="left" else box[a]
        scale=min(330/max(box[a+3]-box[a],.001),205/max(box[b+3]-box[b],.001))
        area=dict(x=65,y=245,u=u,v=box[b],scale=scale)
        ordered=sorted((d for d in dims if d["view"]==view),key=lambda d:(d["axis"] if d["axis"] is not None else 3,d["value"]))
        for first in range(0,len(ordered),4):
            subset=ordered[first:first+4]
            for i,d in enumerate(subset):
                d["anchor"]=sheet_xy(d["point"],view,area)
                d["label_box"]=[430,40+57*i,120,38]
                if d["axis"] is not None:
                    ref=d["point"][:]
                    ref[d["axis"]]=box[d["axis"]]
                    d["datum"]=sheet_xy(ref,view,area)
            sheets.append(dict(view=view,area=area,dimensions=subset))
    return sheets


def fmt(v):
    return f"{v:.3f}".rstrip("0").rstrip(".") or "0"


def validate_sheet(shape,sheets):
    # Remeasure the exact solid and read the completed sheet records including
    # their visible label, extension points, direction, and placement.
    expected={r["key"]:r for r in caliper(shape)}
    seen=set()
    chains = {i:{} for i in range(3)}
    for sheet in sheets:
        view=sheet["view"];area=sheet["area"];boxes=[]
        for d in sheet["dimensions"]:
            key=d["key"]
            if key in seen or key not in expected:raise ValueError("重复或未知尺寸 "+key)
            seen.add(key);ref=expected[key]
            if d.get("axis")!=ref["axis"]:raise ValueError("尺寸基准方向错误")
            if ref["kind"]!=d["kind"] or ref["view"]!=view or d["view"]!=view:raise ValueError("符号或视图不符")
            qty=ref.get("quantity",1)
            raw=d["label"];sym=(str(qty)+"×" if qty>1 else "")+SYMBOL.get(ref["kind"],"")
            angle=ref["kind"] in ("angle","planeAngle")
            if not re.fullmatch(re.escape(sym)+r"[0-9]+(?:\.[0-9]+)?"+("°" if angle else ""),raw):raise ValueError("标注符号错误")
            number=float(raw[len(sym):(-1 if angle else None)])
            if abs(ref["value"]-number)>.00051 or abs(d["value"]-ref["value"])>1e-5:raise ValueError("标注值与实体不符")
            if math.dist(d["anchor"],sheet_xy(ref["point"],view,area))>.01:raise ValueError("尺寸引出点不在对应特征")
            if d["axis"] is not None:
                if d["axis"]!=ref["axis"] or d["axis"] not in BASIS[view]:raise ValueError("错误的基准方向")
                refpoint=ref["point"][:]
                refpoint[d["axis"]]=box_of(shape)[d["axis"]]
                if math.dist(sheet_xy(refpoint,view,area),d["datum"])>.01:raise ValueError("尺寸界线没有落在指定基准")
                if abs(math.dist(d["datum"],d["anchor"])/area["scale"]-number)>.002:raise ValueError("尺寸界线跨度或基准错误")
                # Use physical coordinates to compare dimension chains spanning
                # different sheets and views, independent of their page origins.
                start=round(refpoint[d["axis"]],3)
                end=round(ref["point"][d["axis"]],3)
                graph=chains[d["axis"]]
                def representative(value):
                    while value in graph:value=graph[value]
                    return value
                a,b=representative(start),representative(end)
                if a==b:raise ValueError("同轴驱动尺寸构成封闭尺寸链")
                graph[b]=a
            x,y,w,h=d["label_box"]
            if x<410 or y<0 or w<6*len(raw) or x+w>570 or y+h>290:raise ValueError("尺寸文字越界或遮住视图")
            if any(x<xx+ww and xx<x+w and y<yy+hh and yy<y+h for xx,yy,ww,hh in boxes):raise ValueError("尺寸文字重叠")
            boxes.append((x,y,w,h))
        for a,b in combinations(sheet["dimensions"],2):
            if a["axis"] is not None and a["axis"]==b["axis"] and a["value"]>b["value"]:raise ValueError("同方向尺寸顺序错误")
    if seen!=set(expected):raise ValueError("漏标定形、定位或总体尺寸")
    return len(seen)
