"""Audit the actual embedded lessons against published construction rules.

--native regenerates reference projections from the STEP stored inside each
solid lesson. The default verifies the signed-by-content regression snapshot
and course assets without importing a CAD runtime. Neither path edits lessons.
"""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import argparse
import base64
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from builtin_projection import BUILTIN_FILES, _embedded_json, decode_case_document
from mesh_export import validate_primitives_model
from projection_constraints import validate_projection_contract

BUILTIN = ROOT / "assets" / "builtin"
REPORT = BUILTIN / "ch56_regression.json"
COURSES = ("projection_teaching_ch5_ch6.html","projection_textbook_cases_ch5_ch6.html","projection_tests_ch5_ch6.html")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def primitive_witnesses(lesson):
    model = lesson["model3d"]
    src = {p["id"]: p["at"] for p in model["points"]}
    count = 0
    planes = {"front":1,"V":1,"top":2,"H":2,"left":0,"W":0}
    for key,actual in src.items():
        if not key.startswith("projection-"):
            continue
        fields = key.split("-")
        if fields[1] in planes:
            view, name = fields[1], "-".join(fields[2:])
        elif fields[-1] in planes:
            view, name = fields[-1], "-".join(fields[1:-1])
        else:
            continue
        original = src.get("object-"+name)
        if original is None:
            continue
        expected = list(original)
        expected[planes[view]]=0
        if math.dist(expected,actual)>1e-6:
            raise ValueError("The 3D projected point is off its ray or plane: "+key)
        count += 1
    # Recover the one paper scale and origin permitted per named view.
    # Centering removes the origin; the same scale must fit both coordinates.
    world = {k[6:]:v for k,v in src.items() if k.startswith("world-")}
    for view in ("front","top","left"):
        pairs=[]
        prefix="point-"+view+"-"
        for el in lesson["scene"]["elements"]:
            if el["type"]=="point" and el["id"].startswith(prefix) and el["id"][len(prefix):] in world:
                x,y,z=world[el["id"][len(prefix):]]
                pairs.append(({"front":(x,-z),"top":(x,-y),"left":(-y,-z)}[view],el["at"]))
        if len(pairs)<2:
            continue
        a,b=pairs[0]
        diffs=[([u[i]-a[i] for i in (0,1)],[v[i]-b[i] for i in (0,1)]) for u,v in pairs[1:]]
        norm=sum(x*x for u,v in diffs for x in u)
        if norm<1e-12:
            if any(math.hypot(*v)>1e-6 for _,v in diffs):
                raise ValueError("Coincident projections separated")
        else:
            scale=sum(x*y for u,v in diffs for x,y in zip(u,v))/norm
            if scale<=0 or any(math.dist([x*scale for x in u],v)>1e-5 for u,v in diffs):
                raise ValueError("Named points violate orthographic correspondence: "+view)
        count+=len(pairs)
    if not count:
        raise ValueError("No numerical projected geometry checked")
    return count


def model_check(lesson):
    model = lesson["model3d"]
    result = validate_projection_contract(lesson, require=True)
    row = {"construction": lesson["projection_contract"]["kind"], "transfers": result["transfers"]}
    if model["version"] == 2:
        validate_primitives_model(model)
        row["geometry"] = "primitives"
        row["projected_points"] = primitive_witnesses(lesson)
        row["objects"] = sum(len(model[k]) for k in ("points", "lines", "faces"))
    else:
        row["geometry"] = "solid"
        attachment = model["step_attachment"]
        data = base64.b64decode(attachment["base64"], validate=True)
        if len(data) != attachment["byte_count"] or digest(data) != attachment["sha256"]:
            raise ValueError("Embedded STEP identity changed")
        row["step"] = digest(data)
    return row


def samples(paths):
    import numpy as np
    parts = []
    for path in paths:
        points = np.asarray(path, dtype=float)
        for a,b in zip(points, points[1:]):
            count = max(1, math.ceil(float(np.linalg.norm(b-a)) / .22))
            parts.append(np.linspace(a,b,count+1))
    if not parts:
        raise ValueError("No reference curve samples")
    return np.concatenate(parts)


def discrepancy(actual, expected):
    from scipy.spatial import cKDTree
    a,b = samples(actual), samples(expected)
    return max(cKDTree(a).query(b)[0].max(), cKDTree(b).query(a)[0].max())


def source_shape(edition,case_id):
    from projection_curriculum import regression_specs
    from projection_solid_cases import build_solid_case
    from projection_complex_skill import build_skill_complex_case
    from projection_complex_textbook import build_textbook_complex_case
    from projection_textbook_ch4 import build_textbook_ch4_case
    if edition == "teaching":
        source = build_solid_case(case_id)["shape"]
    elif edition == "textbook":
        source = build_textbook_ch4_case(case_id)["shape"]
    else:
        spec = next(spec for spec in regression_specs() if spec["id"]==case_id)
        builder = build_skill_complex_case if spec["family"]=="skill_complex" else build_textbook_complex_case
        source = builder(spec["recipe"])["shape"]
    return source


def native_check(lesson, row, edition, case_id):
    import cadquery as cq
    from cad_projection import project_shape
    model = lesson["model3d"]
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "model.step"
        path.write_bytes(base64.b64decode(model["step_attachment"]["base64"]))
        shape = cq.importers.importStep(str(path)).val()
    if not shape.isValid() or len(shape.Solids()) != 1:
        raise ValueError("Invalid or disconnected STEP")
    source = source_shape(edition,case_id)
    volume_a,volume_b=shape.Volume(),source.Volume()
    if not math.isclose(volume_a,volume_b,rel_tol=1e-5,abs_tol=.002):
        raise ValueError("STEP volume disagrees with source solid")
    compare_contours(lesson,row,source)
    # Keep interchange-specific visibility disagreements visible. Do not use a
    # round-tripped tangent/seam classification as the textbook answer.
    roundtrip={}
    compare_contours(lesson,roundtrip,shape,enforce=False)
    row["step_hlr_review"]={k:v for k,v in roundtrip["hlr_max_mm"].items() if v>.39}



def compare_contours(lesson, row, shape, enforce=True):
    from cad_projection import project_shape
    els = lesson["scene"]["elements"]
    contract = lesson["projection_contract"]
    by_view = {}
    for view in ("front","top","left"):
        native = project_shape(shape,view,deflection=.12)
        final = [e for e in els if re.fullmatch(rf"(?:final-(?:outline|solid)-)?{view}-(?:visible|hidden)-\d+",e["id"])]
        # A textbook given view can explicitly depict the earlier uncut solid.
        # Only certified final outlines can be compared to the final STEP.
        if not final:
            final = [e for e in els if re.fullmatch(rf"given-outline-{view}-(?:visible|hidden)-\d+",e["id"])]
        if not final:
            continue
        ox,oy = contract["origins"][view]
        scale = contract["scale"]
        errors = []
        for kind in ("visible","hidden"):
            drawn = [[[(x-ox)/scale,(oy-y)/scale] for x,y in e["points"]]
                     for e in final if e["line_type"] == kind]
            expected = native[kind]
            if bool(drawn) != bool(expected):
                raise ValueError(f"{view} {kind}: visibility set differs")
            if drawn:
                errors.append(float(discrepancy(drawn,expected)))
        by_view[view] = round(max(errors),4)
    if not by_view:
        raise ValueError("No final orthographic outlines examined")
    # Rotate the same STEP to the course reference camera. Recover its unknown
    # *uniform* paper scale and translation; an axis-specific stretch must fail.
    outlines = [e["points"] for e in els if re.fullmatch(r"iso-(?:reference|fallback)-\d+",e["id"])]
    if outlines:
        import numpy as np
        iso = project_shape(shape,"iso",deflection=.12)["visible"]
        src,dst = np.concatenate(iso), np.concatenate(outlines)*[1,-1]
        ratio = float(np.ptp(dst,axis=0).max()/np.ptp(src,axis=0).max())
        center = (dst.max(axis=0)+dst.min(axis=0))/2
        origin = (src.max(axis=0)+src.min(axis=0))/2
        norm = [(np.asarray(v)*[1,-1]-center)/ratio+origin for v in outlines]
        by_view["iso"] = round(float(discrepancy(norm,iso)),4)
    # The stored teaching paths use 0.12 mm chord tolerance. The independent
    # import can split a curve differently; samples are at most 0.22 mm apart.
    if enforce and max(by_view.values()) > .39:
        raise ValueError(f"STEP vs drawn contour error (mm): {by_view}")
    row["hlr_max_mm"] = by_view


def audit(native=False):
    report = {"cases": {}, "course_sha256": {f:digest((BUILTIN/f).read_bytes()) for f in COURSES if (BUILTIN/f).is_file()}}
    for filename, edition, count in BUILTIN_FILES:
        catalog = _embedded_json((BUILTIN / filename).read_text(), "course-data")["cases"]
        if len(catalog) != count:
            raise ValueError(f"{edition}: expected {count} lessons")
        for case in catalog:
            key = edition + "/" + case["id"]
            raw = decode_case_document(case)
            lesson = _embedded_json(raw,"lesson-data")
            row = model_check(lesson)
            row["lesson_sha256"] = digest(raw.encode())
            if key in report["cases"]:
                raise ValueError(f"Duplicate lesson {key}")
            if native and row["geometry"] == "solid":
                try:
                    native_check(lesson,row,edition,case["id"])
                except Exception as exc:
                    raise ValueError(f"{key}: {exc}") from exc
            report["cases"][key] = row
    return report


def verify_published_cases():
    """Independently rebuild the geometry and verify the emitted projection data."""
    import gzip
    from ch56_catalog import solid_view,primitive_view
    data=_embedded_json((BUILTIN/COURSES[-1]).read_text(),"chapter-data")["payload"]
    cases=json.loads(gzip.decompress(base64.b64decode(data)))["cases"]
    from ch56_projection import compute,build_shape
    book=_embedded_json((BUILTIN/COURSES[1]).read_text(),"chapter-data")["payload"]
    examples=json.loads(gzip.decompress(base64.b64decode(book)))["cases"]
    for row in examples:
        model=row["model"];par=model["parameter"]
        for published in row["geometry"]:
            rebuilt=compute(model,published["value"])
            if rebuilt!=published:raise ValueError("Published construction differs after regeneration: "+row["id"])
        # A third, unpublished value exercises the same recipe independently of both display presets.
        middle=build_shape(model,(par["base"]+par["variant"])/2)
        volume=middle.Volume()
        extremes=[build_shape(model,par[key]).Volume() for key in ("base","variant")]
        if not min(extremes)<volume<max(extremes):raise ValueError("Parameter is disconnected from solid: "+row["id"])
    print(f"Rebuilt {len(examples)} example pairs and tested an unpublished parameter for each",flush=True)
    rows={r["id"]:r for r in cases}
    counts=[0,0,0]
    for fn,ed,_ in BUILTIN_FILES:
        for c in _embedded_json((BUILTIN/fn).read_text(),"course-data")["cases"]:
            key=c["id"];r=rows[ed+"/"+key]
            model=_embedded_json(decode_case_document(c),"lesson-data")["model3d"]
            if model["version"]==1:
                shape=source_shape(ed,key)
                for v in ("iso","cabinet"):
                    reference=solid_view(shape,v)
                    for k in ("visible","hidden"):
                        if bool(reference[k])!=bool(r["views"][v][k]) or (reference[k] and discrepancy(r["views"][v][k],reference[k])>.15):
                            raise ValueError("Published axonometric contours disagree: "+key)
            else:
                for v in ("iso","cabinet"):
                    ref=json.loads(json.dumps(primitive_view(model,v)))
                    if ref!=r["views"][v]:raise ValueError("Published axonometric points/edges disagree: "+key)
            counts[0]+=1
            if any(k in r for k in ("sheets","dimension_count","negative_checks")):
                raise ValueError("当前版本不输出尺寸标注 "+key)
            counts[1]+=bool(r["family"])
    print(f"Published HTML checked: {counts[0]} axonometric pairs, {counts[1]} composites")
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--write-report", type=Path)
    args = parser.parse_args()
    if args.write_report and not args.native:
        parser.error("Writing the reference report requires --native")
    actual = audit(args.native)
    from ch56_course import verify
    verify()
    if args.native:
        verify_published_cases()
    if set(actual["course_sha256"]) != set(COURSES):
        raise ValueError("Missing chapter 5–6 offline course")
    if args.write_report:
        args.write_report.write_text(json.dumps(actual,ensure_ascii=False,indent=2)+"\n")
    else:
        expected = json.loads(REPORT.read_text())
        if not args.native:
            for item in expected["cases"].values():
                if item["geometry"] == "solid":
                    if not item.pop("hlr_max_mm",None):
                        raise ValueError("Missing native HLR reference result")
                    item.pop("step_hlr_review")
        if expected != actual:
            raise ValueError("Regression reference differs; run --native and review the affected cases.")
    print(f'{len(actual["cases"])} existing lessons verified')

if __name__ == "__main__":
    main()
