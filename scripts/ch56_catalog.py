"""Derive both axonometric answers for every installed case."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
from copy import deepcopy
import json
import math
import re
from pathlib import Path

from builtin_projection import BUILTIN_FILES, DEFAULT_ASSET_ROOT, _embedded_json, decode_case_document
from ch56_regression import source_shape
from ch56_dimensions import dimension_sheets,validate_sheet
from cad_projection import project_shape

K=1/math.sqrt(8)
EMPTY={"visible":[],"hidden":[],"points":[]}


def cartesian(p,view):
    x,y,z=p
    return {"front":(x,z),"top":(x,y),"left":(-y,z),
            "iso":((x+y)/math.sqrt(2),(-x+y+2*z)/math.sqrt(6)),
            "cabinet":(x-K*y,z+K*y)}[view]


def solid_view(shape,view):
    key="cabinet_normal" if view=="cabinet" else view
    data=project_shape(shape,key,.12,include_sources=True)
    result={}
    for kind in ("visible","hidden"):
        paths=[]
        for idx,rec in enumerate(data["source_paths"][kind]):
            points=[cartesian(p,view) for p in rec["points"]]
            if view!="cabinet":
                if max(math.dist(a,b) for a,b in zip(points,data[kind][idx]))>1e-5:raise ValueError("3D source mismatch")
            else:
                # Independent optical frame -> oblique paper map. Visibility
                # was solved in this ray direction before moving paper points.
                ux=(1,-K,0);normal=(-K,-1,K)
                unit=lambda v:[t/math.hypot(*v) for t in v]
                e=unit(ux);n=unit(normal);f=[n[1]*e[2]-n[2]*e[1],n[2]*e[0]-n[0]*e[2],n[0]*e[1]-n[1]*e[0]]
                for p,(u,v) in zip(points,data[kind][idx]):
                    flat=[u*e[i]+v*f[i] for i in range(3)]
                    if math.dist(p,cartesian(flat,view))>1e-5:raise ValueError("Oblique projection incorrect")
            if view=="iso":points=[(u*math.sqrt(1.5),v*math.sqrt(1.5)) for u,v in points]
            paths.append(points)
        result[kind]=paths
    result["points"]=[]
    return result


def primitive_view(model,view):
    from projection_teaching import _visible_paths,_occluded
    toward={"iso":(1,-1,1),"cabinet":(-K,-1,K),"front":(0,-1,0),"top":(0,0,1),"left":(-1,0,0)}[view]
    def into(p):
        u,v=cartesian(p,view)
        if view=="iso":u*=math.sqrt(1.5);v*=math.sqrt(1.5)
        return (u,-sum(a*b for a,b in zip(p,toward)),v)
    faces=[{"points":[into(p) for p in f["points"]]} for f in model["faces"] if f["role"]=="object"]
    lines=[[into(p) for p in r["points"]] for r in model["lines"] if r["role"]=="object"]
    lines.extend(f["points"]+[f["points"][0]] for f in faces)
    out=deepcopy(EMPTY)
    for line in lines:
        for kind,path in _visible_paths(line,"front",faces):
            out[kind].append(path)
    for r in model["points"]:
        if r["role"]=="object":
            p=into(r["at"]);out["points"].append([p[0],p[2],r.get("label",""),_occluded(p,"front",faces)])
    if not any(out.values()):raise ValueError("Empty primitive projection")
    return out


def case_scope(key,kind,structures):
    from drawing_capabilities import complex_family,resolve_problem
    features=structures[key] if kind=="solid" else []
    family=complex_family(kind,features)
    goals=["axonometric"]+(["complex-regression"] if family else [])
    return dict(family=family,features=features,kind=kind,route=resolve_problem({"kind":kind,"goals":goals,"features":features}))


def dimension_mutations(shape,sheets):
    checks={}
    def reject(name,edit):
        bad=deepcopy(sheets)
        edit(bad)
        try:validate_sheet(shape,bad)
        except ValueError:checks[name]=True;return
        raise ValueError("Corrupt dimension sheet accepted: "+name)
    def first(s):return s[0]["dimensions"][0]
    reject("漏标",lambda s:s[0]["dimensions"].pop(0))
    reject("重标",lambda s:s[0]["dimensions"].append(deepcopy(first(s))))
    reject("错值",lambda s:first(s).update(label="999999"))
    reject("符号",lambda s:first(s).update(label="ØØ8"))
    reject("界线锚点",lambda s:first(s).update(anchor=[-999,0]))
    reject("布局越界",lambda s:first(s).update(label_box=[-10,-10,50,30]))
    def bad_datum(s):
        dim=next(d for sheet in s for d in sheet["dimensions"] if d.get("datum"))
        dim["datum"]=[dim["datum"][0]+4,dim["datum"][1]+4]
    reject("基准漂移",bad_datum)
    def overlap(s):
        sheet=next(x for x in s if len(x["dimensions"])>1)
        sheet["dimensions"][1]["label_box"]=sheet["dimensions"][0]["label_box"]
    if any(len(x["dimensions"])>1 for x in sheets):
        reject("文字重叠",overlap)
    return list(checks)


def build_catalog():
    structures=json.loads((Path(__file__).resolve().parents[1]/"references/solid-features.json").read_text())
    result=[]
    for fn,ed,count in BUILTIN_FILES:
        for case in _embedded_json((DEFAULT_ASSET_ROOT/fn).read_text(),"course-data")["cases"]:
            lesson=_embedded_json(decode_case_document(case),"lesson-data")
            model=lesson["model3d"]
            key=case["id"];scope=case_scope(ed+"/"+key,"primitive" if model["version"]==2 else "solid",structures);group=scope["family"]
            row=dict(id=ed+"/"+key,title=case["title"],**scope,mode=model["source_mode"],
                     goal=case["goal"],origin=ed)
            if model["version"]==2:
                row["views"]={v:primitive_view(model,v) for v in ("front","top","left","iso","cabinet")}
            else:
                shape=source_shape(ed,key)
                row["views"]={v:solid_view(shape,v) for v in ("front","top","left","iso","cabinet")}
            result.append(row)
    if len(result)!=124 or len({r["id"] for r in result})!=124:raise ValueError("Missing legacy cases")
    return result


if __name__=="__main__":
    import sys
    Path(sys.argv[1]).write_text(json.dumps(build_catalog(),ensure_ascii=False,separators=(",",":")))
