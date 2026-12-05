"""Build three standalone chapter courses from installed sources; verify them offline."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from builtin_projection import BUILTIN_FILES,_embedded_json
from ch56_contract import self_check
from html_style import base_style, chapter_components, validate_html
from portable_resources import read_resource_bytes

ASSETS=ROOT/"assets"
OUT=ASSETS/"builtin"
FILES={"teaching":"projection_teaching_ch5_ch6.html","examples":"projection_textbook_cases_ch5_ch6.html","catalog":"projection_tests_ch5_ch6.html"}
TITLES={"teaching":"组合体与轴测图 · 原理和建模","examples":"教材例题 · 第 5、6 章","catalog":"轴测图与组合体投影测试"}


def read_json(path):
    return json.loads(path.read_text())


def compress(data):
    raw=json.dumps(data,ensure_ascii=False,separators=(",",":")).encode()
    return base64.b64encode(gzip.compress(raw,compresslevel=9,mtime=0)).decode()


def export(kind,payload,root):
    files={"__COURSE_STYLE__":base_style("course"), "__COMPONENT_STYLE__":chapter_components(), "__TITLE__":TITLES[kind],"__INFLATE__":(ASSETS/"vendor/pako_inflate.min.js").read_text()+"\n/* "+read_resource_bytes("assets/vendor/pako.LICENSE").decode().replace("*/","* /")+" */",
           "__VIEWER__":(ASSETS/"cad-viewer.js").read_text() if kind=="teaching" else "",
           "__PLAYER__":(ASSETS/"ch56-player.js").read_text().replace("/* CONSTRUCTION */",(ASSETS/"ch56-construction.js").read_text() if kind=="examples" else ""),"__DATA__":json.dumps({"payload":compress(dict(type=kind,**payload))})}
    html=(ASSETS/"ch56-course.html").read_text()
    for key,value in files.items():html=html.replace(key,value)
    if len(html.encode())>=10_000_000:raise ValueError("Course exceeds file limit: "+kind)
    validate_html(html,"chapter")
    (root/FILES[kind]).write_text(html)


def build(root,stage_cache=None,catalog_cache=None,example_cache=None):
    self_check()
    root.mkdir(parents=True,exist_ok=True)
    rules=read_json(ROOT/"references/ch56_principles.json")
    examples=read_json(ROOT/"references/ch56_examples.json")
    from ch56_projection import variants
    from drawing_capabilities import graph
    if example_cache:examples=read_json(example_cache)
    else:
        for row in examples:row["geometry"]=variants(row["model"])
    export("examples",dict(cases=examples,rules=rules),root)
    if stage_cache:stages=read_json(stage_cache)
    else:
        from ch56_model import pack_models
        stages=pack_models()
    from ch56_model import dimension_models
    from drawing_section_tests import section_results
    dimensions=dimension_models()
    sections=read_json(ROOT/"references/ch5-sections.json")
    results=section_results(examples,stages)
    for section,result in zip(sections,results):section["test"]=result
    from ch56_catalog import cartesian,case_scope
    import math
    def view(key,mode):
        g=next(r["geometry"][0] for r in examples if r["id"]==key)
        result={"visible":[],"hidden":[]}
        scale=math.sqrt(1.5) if mode=="iso" else 1
        for kind,path in g["strokes"][mode]:result[kind].append([[x*scale for x in cartesian(p,mode)] for p in path])
        return result
    figures={id:[section,view(section,mode)] for id,section,mode in [
        ("P1","5-2","top"),("P2","5-1","iso"),("P3","5-3","left"),("P5","5-3","front"),
        ("A1","6-1","iso"),("A2","6-3","iso"),("A3","6-5","cabinet")]}
    figures.update(P4=["5-25",dimensions["5-25"]["views"]["top"]],M1=["5-46",dimensions["5-46"]["views"]["iso"]])
    export("teaching",dict(rules=rules,stages=stages,ruleFigures=figures,
                           sections=sections,graph=graph()),root)
    if catalog_cache:catalog=read_json(catalog_cache)
    else:
        from ch56_catalog import build_catalog
        catalog=build_catalog()
    originals={}
    structures=read_json(ROOT/"references/solid-features.json")
    for row in catalog:
        key=row["id"];scope=case_scope(key,"solid" if key in structures else "primitive",structures)
        row.update(scope)
        for name in ("original","dimension_count","sheets","negative_checks"):row.pop(name,None)
    for file,edition,_ in BUILTIN_FILES:
        originals.update({edition+"/"+r["id"]:r["document"] for r in _embedded_json((OUT/file).read_text(),"course-data")["cases"]})
    report=OUT/"ch56_regression.json"
    if report.is_file():
        legacy=read_json(report)["cases"]
        for r in catalog:
            r["step_review"]=list(legacy[r["id"]].get("step_hlr_review",{}))
    for r in catalog:
        if r["family"]:r["original"]=originals[r["id"]]
    export("catalog",dict(cases=catalog),root)
    verify(root)


def verify(root=OUT):
    self_check()
    checked={}
    for kind,filename in FILES.items():
        b=(root/filename).read_bytes()
        if len(b)>=10_000_000:raise ValueError("Oversize "+filename)
        validate_html(b.decode(),"chapter")
        raw=_embedded_json(b.decode(),"chapter-data")["payload"]
        data=json.loads(gzip.decompress(base64.b64decode(raw,validate=True)))
        if any(t in b.decode().lower() for t in ("data:image/","<img ","<image ")):raise ValueError("禁止以截图输出课程图形")
        if data["type"]!=kind:raise ValueError(filename)
        if kind=="examples":
            from ch56_projection import validate_variants
            expected={r["id"]:r for r in read_json(ROOT/"references/ch56_examples.json")}
            if len(data["cases"])!=len(expected) or {r["id"] for r in data["cases"]}!=set(expected):raise ValueError("Examples incomplete")
            for r in data["cases"]:
                if {k:v for k,v in r.items() if k!="geometry"}!=expected[r["id"]]:raise ValueError("Recipe differs from source")
                validate_variants(r["model"],r["geometry"])
        if kind=="teaching":
            if len(data["rules"])!=9 or len(data["stages"])!=7 or any(set(x["views"])!={"front","top","left","iso"} for x in data["stages"]):raise ValueError("Incomplete modeling course")
        if kind=="catalog":
            rows=data["cases"];source={}
            for f,ed,n in BUILTIN_FILES:
                source.update({ed+"/"+r["id"]:r for r in _embedded_json((OUT/f).read_text(),"course-data")["cases"]})
            if len(rows)!=len(source) or {x["id"] for x in rows}!=set(source):raise ValueError("Legacy coverage mismatch")
            composite=[r for r in rows if r["family"]]
            from ch56_catalog import case_scope
            features=read_json(ROOT/"references/solid-features.json")
            for r in rows:
                scope=case_scope(r["id"],"solid" if r["id"] in features else "primitive",features)
                if any(r.get(k)!=v for k,v in scope.items()) or any(k in r for k in ("sheets","negative_checks","dimension_count")):
                    raise ValueError("Case eligibility mismatch: "+r["id"])
            for r in rows:
                if any(not any(r["views"][v].values()) for v in ("front","top","left","iso","cabinet")):raise ValueError("Missing projection: "+r["id"])
            for r in composite:
                encoded=base64.b64decode(r["original"],validate=True)
                if hashlib.sha256(gzip.decompress(encoded)).hexdigest()!=source[r["id"]]["document_sha256"]:raise ValueError("Embedded original lesson changed")
        checked[filename]=len(b)
    return checked


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--build",action="store_true")
    p.add_argument("--out",type=Path,default=OUT)
    args=p.parse_args()
    if args.build:build(args.out)
    print(json.dumps(verify(args.out),ensure_ascii=False))
