"""Build a declarative solid, run hidden-line removal, and retain its world-space strokes."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import math

VIEWS = ("front", "top", "left", "iso", "cabinet")
AXIS = {"x": (1,0,0), "y": (0,1,0), "z": (0,0,1)}


def coordinates(plane, t, uv):
    u,v = uv
    return {"XY": (u,v,t), "YZ": (t,u,v), "XZ": (u,t,v)}[plane]


def profile(plane, offset, depth, contour):
    import cadquery as cq
    def point(uv):
        return cq.Vector(*coordinates(plane, offset, uv))
    first = last = point(contour[0])
    edges = []
    for entry in contour[1:]:
        if entry[0] == "arc":
            end = point(entry[2])
            edges.append(cq.Edge.makeThreePointArc(last, point(entry[1]), end))
        else:
            end = point(entry)
            edges.append(cq.Edge.makeLine(last,end))
        last = end
    edges.append(cq.Edge.makeLine(last,first))
    return cq.Solid.extrudeLinear(cq.Wire.assembleEdges(edges), [], coordinates(plane,depth,(0,0)))


def primitive(kind, *args):
    import cadquery as cq
    if kind == "box":
        lo,hi = args
        return cq.Solid.makeBox(*(b-a for a,b in zip(lo,hi)),lo)
    if kind in ("cylinder","cone"):
        *radii,axis,point,length = args
        make = cq.Solid.makeCylinder if kind == "cylinder" else cq.Solid.makeCone
        return make(*radii,length,point,AXIS[axis])
    if kind == "regular":
        n,r,h = args
        return profile("XY",0,h,[(r*math.cos(2*math.pi*i/n),r*math.sin(2*math.pi*i/n)) for i in range(n)])
    if kind == "profile":
        return profile(*args)
    if kind == "tangent-head":
        y,thickness,base,foot,center,r = args
        # Project the foot onto the tangent chord and add the perpendicular offset.
        dx,dz = foot,base-center
        d2 = dx*dx+dz*dz
        k = r*math.sqrt(d2-r*r)/d2
        tx,tz = r*r*dx/d2-k*dz, center+r*r*dz/d2+k*dx
        return profile("XZ",y,thickness,[[-foot,base],[foot,base],[tx,tz],["arc",[0,center+r],[-tx,tz]]])
    raise ValueError(f"Unsupported solid primitive {kind}")


def resolve(value, parameter):
    if isinstance(value,list):
        return [resolve(item,parameter) for item in value]
    if value == "$": return parameter
    if value == "-$": return -parameter
    return value


def build_shape(model, parameter):
    shape = None
    for operation,recipe in model["features"]:
        tool = primitive(*resolve(recipe,parameter))
        previous = shape.Volume() if shape is not None else 0
        if operation == "add":
            shape = tool if shape is None else shape.fuse(tool)
        elif operation == "cut" and shape is not None:
            shape = shape.cut(tool)
        else:
            raise ValueError("Expected a base solid before a cut")
        shape = shape.clean()
        if abs(shape.Volume()-previous)<1e-5:
            raise ValueError(f"Ineffective {operation}: {recipe}")
    if not shape.isValid() or len(shape.Solids()) != 1:
        raise ValueError("Recipe must produce one valid solid")
    for point,material in model["probes"]:
        if shape.isInside(point) != material:
            raise ValueError(f"Incorrect material at {point}")
    return shape


def outer_strokes(shape,view,strokes):
    """Select only supplied silhouette edges for a missing-lines exercise."""
    from ch56_catalog import cartesian
    verts,tris = shape.tessellate(.05)
    uv = [cartesian(p.toTuple(),view) for p in verts]
    def side(p,a,b):
        return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
    faces = [[uv[i] for i in tri] for tri in tris]
    faces = [tri for tri in faces if abs(side(*tri))>1e-7]
    def covered(p):
        for a,b,c in faces:
            signs = (side(p,a,b),side(p,b,c),side(p,c,a))
            if min(signs)>=-1e-8 or max(signs)<=1e-8:
                return True
        return False
    def exterior(path):
        for u,v in zip(path,path[1:]):
            a,b = cartesian(u,view),cartesian(v,view)
            length = math.dist(a,b)
            if length<1e-5: continue
            dx,dy = (b[0]-a[0])/length,(b[1]-a[1])/length
            for t in (.15,.5,.85):
                x,y = a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])
                if covered((x-dy*.01,y+dx*.01))==covered((x+dy*.01,y-dx*.01)):
                    return False
        return True
    return [i for i,(style,path) in enumerate(strokes) if style=="visible" and exterior(path)]


def compute(model, parameter):
    from cad_projection import project_shape
    shape = build_shape(model,parameter)
    bounds = shape.BoundingBox()
    result = {"value":parameter,"bounds":[round(x,5) for x in (bounds.xmin,bounds.ymin,bounds.zmin,bounds.xmax,bounds.ymax,bounds.zmax)],"strokes":{},"givenOutline":{}}
    for view in dict.fromkeys(model["given"]+model["targets"]+["front","top","left"]):
        hlr = project_shape(shape, "cabinet_normal" if view=="cabinet" else view,.07,include_sources=True)
        strokes = [[style,[[round(v,5) for v in p] for p in record["points"]]]
                   for style in ("visible","hidden") for record in hlr["source_paths"][style]]
        if not strokes:
            raise ValueError(f"Empty {view} projection")
        result["strokes"][view] = strokes
        if model["partial"]:
            outline = outer_strokes(shape,view,strokes)
            if not 0<len(outline)<len(strokes):
                raise ValueError(f"No missing interior strokes in {view}")
            result["givenOutline"][view]=outline
    from drawing_capabilities import complex_family,resolve_problem,axonometric_only
    evidence=[(op,name) for (op,_),name in zip(model["features"][1:],model["featureNames"][1:])]
    family=complex_family("solid",evidence)
    goals=["construct","html","complete"]
    if any(v in ("iso","cabinet") for v in model["targets"]):goals.append("axonometric")
    if family:goals.append("complex-regression")
    result["route"]=resolve_problem(dict(kind="solid",goals=goals,input_views=model["given"],from_views=True,features=evidence))
    result["family"]=family
    from composite_axes import shape_features
    attach_construction(model,result,shape_features(shape))
    return result


def variants(model):
    par = model["parameter"]
    result = [compute(model,par[k]) for k in ("base","variant")]
    validate_variants(model,result)
    return result


def validate_variants(model,sets):
    """Installation-time check. Native release additionally rebuilds both solids."""
    par = model["parameter"]
    if [s["value"] for s in sets] != [par["base"],par["variant"]] or par["base"]==par["variant"]:
        raise ValueError("Two independent parameter values required")
    from drawing_capabilities import complex_family,resolve_problem,axonometric_only
    from projection_constraints import CANONICAL,required_support_indices
    from ch56_catalog import cartesian
    evidence=list(zip([op for op,_ in model["features"][1:]],model["featureNames"][1:]))
    family=complex_family("solid",evidence)
    axon=set(model["targets"])-set(CANONICAL)
    goals=["construct","html","complete"]+(["axonometric"] if axon else [])+(["complex-regression"] if family else [])
    route=resolve_problem(dict(kind="solid",goals=goals,input_views=model["given"],from_views=True,features=evidence))
    expected_targets=set(model["targets"])&set(CANONICAL) or {"left"}
    if axonometric_only(model["given"]):expected_targets={"three"}
    for result in sets:
        if result["family"]!=family or result["route"]!=route or set(result["construction"])!=expected_targets:
            raise ValueError("Geometry does not meet the selected problem rules")
        if set(result["axisSupports"])!=axon:raise ValueError("Axonometric support missing")
        for v in axon:
            expected=[required_support_indices([cartesian(p,v) for p in path]) for _,path in result["strokes"][v]]
            if result["axisSupports"][v]!=expected:raise ValueError("Altered axonometric support")
        if set(result)!={"value","bounds","strokes","givenOutline","construction","axisSupports","route","family"} or set(result["strokes"])!=set(model["given"]+model["targets"]+["front","top","left"]):
            raise ValueError("Unexpected geometry payload")
        from projection_constraints import validate_projection_contract
        for v,lesson in result["construction"].items():
            checked=validate_projection_contract(lesson,require=True)
            expected={k+"-"+str(i) for k in (CANONICAL if v=="three" else [v]) for i in range(len(result["strokes"][k])) if i not in result["givenOutline"].get(k,[])}
            byid={e["id"]:e for e in lesson["scene"]["elements"]}
            records=lesson["projection_contract"]["strokes"]
            if {r["target"] for r in records}!=expected or not checked["strokes"]:raise ValueError("Missing constructed strokes")
            for r in records:
                e=byid[r["target"]];style,path=result["strokes"][e["view"]][int(e["id"].split("-")[-1])]
                if r["source_geometry"]["points"]!=path or e["line_type"]!=style:raise ValueError("Stroke source or visibility mismatch")
        for view,strokes in result["strokes"].items():
            if not strokes or any(style not in ("visible","hidden") or len(points)<2 or
                    any(len(p)!=3 or not all(type(x) in (int,float) and math.isfinite(x) for x in p) for p in points)
                    for style,points in strokes):
                raise ValueError("Each stroke requires a visibility class and finite 3D sources")
            if model["partial"]:
                ids=result["givenOutline"][view]
                if not ids or len(set(ids))!=len(ids) or any(i<0 or i>=len(strokes) or strokes[i][0]!="visible" for i in ids):
                    raise ValueError("Invalid given silhouette")
    for view in model["targets"]:
        if sets[0]["strokes"][view]==sets[1]["strokes"][view]:
            raise ValueError(f"Parameter change left the target unchanged: {view}")


def orthographic_lesson(model,geometry,target,features):
    """Adapt the declarative solid to the existing chapter 3–4 construction engine."""
    from projection_constraints import CANONICAL,constrain_projection_lesson
    b=geometry["bounds"]
    x,y,z=[(u+v)/2 for u,v in zip(b[:3],b[3:])]
    scale=110/max(1,*(v-u for u,v in zip(b[:3],b[3:])))
    origins={"front":[115-x*scale,97+z*scale],"top":[115-x*scale,274+y*scale],"left":[342+y*scale,97+z*scale]}
    from projection_geometry import project_point
    def paper(p,v):
        return list(project_point(p,v,origins[v],scale))
    scene={"width":458,"height":355,"elements":[]}
    actions=[];sources={}
    lesson={"views":{v:{} for v in CANONICAL},"scene":scene,"timeline":{"actions":actions}}
    if target=="three":
        from ch56_catalog import cartesian
        lesson["views"]["iso"]={}
        pictorial=model["given"][0]
        paths=[[list(cartesian(p,pictorial)) for p in path] for style,path in geometry["strokes"][pictorial] if style=="visible"]
        for i,path in enumerate(paths):
            scene["elements"].append(dict(id=f"axon-{i}",type="polyline",layer="given",view="iso",stage=0,points=path))
    for v in CANONICAL:
        if target!="three" and v!=target and v not in model["given"]:
            # The pictorial problem supplies a solid. Its measured envelope establishes
            # coordinate extents only; no target contour is admitted as a given.
            a,h=b[:3],b[3:]
            p,q=paper(a,v),paper(h,v)
            scene["elements"].append(dict(id="frame-"+v,type="polyline",layer="given",view=v,points=[p,[p[0],q[1]],q,[q[0],p[1]],p],stage=0))
            continue
        for i,(kind,path) in enumerate(geometry["strokes"][v]):
            known=v!=target and v in model["given"] and not model["partial"] or i in geometry["givenOutline"].get(v,[])
            if not known and target!="three" and v!=target:continue
            key=v+"-"+str(i)
            scene["elements"].append(dict(id=key,type="polyline",layer="given" if known else "solution",stage=0 if known else 1,
                                          view=v,line_type=kind,points=[paper(p,v) for p in path]))
            if not known:
                sources[key]={"points":path}
                actions.append(dict(id="draw-"+key,targets=[key],sources=[],kind="draw",stage=1,disclosure="solution",
                                    title="连接已定位的点，画"+("可见轮廓" if kind=="visible" else "被遮挡的细虚线"),duration_ms=700))
    constrain_projection_lesson(lesson,origins,scale,source_paths=sources,input_views=model["given"] if target=="three" else None)
    given=set(model['given'])
    if not model["partial"] and (target=="three" or given==set(CANONICAL)-{target}):
        from composite_workflow import compile_lesson,validate_workflow
        lesson.update(title="组合体投影",drawing_workflow={"axis_features":features},model3d={"bounds":b})
        lesson=compile_lesson(lesson,given_views=[] if target=="three" else given)
        validate_workflow(lesson)
    return lesson


def attach_construction(model,geometry,features):
    from projection_constraints import CANONICAL,required_support_indices
    from ch56_catalog import cartesian
    modes=model["targets"]
    targets=[v for v in modes if v in CANONICAL] or ["left"]
    from drawing_capabilities import axonometric_only
    if axonometric_only(model["given"]):targets=["three"]
    if "orthographic" not in geometry["route"]:raise ValueError("Missing construction prerequisite")
    geometry["construction"]={v:orthographic_lesson(model,geometry,v,features) for v in targets}
    geometry["axisSupports"]={v:[required_support_indices([cartesian(p,v) for p in path]) for _,path in geometry["strokes"][v]] for v in modes if v not in CANONICAL}
