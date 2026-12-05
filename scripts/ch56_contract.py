"""Reusable drawing invariants and textbook-answer feature tests (standard library)."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import argparse
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHEET = ROOT / "references/ch56_examples.json"


def edge_style(join, on_outline, obstructed):
    if join not in ("coplanar","tangent","intersection","boundary"):
        raise ValueError("Unknown boundary relation")
    if join in ("coplanar","tangent") and not on_outline:
        return "omit"
    return "hidden" if obstructed else "visible"


def axes(mode):
    k = 1/(2*math.sqrt(2))
    if mode == "cabinet":
        return ((-1,0),(k,-k),(0,1))
    if mode not in ("iso-drawing","iso-true"):
        raise ValueError("Unknown axonometric projection")
    s = 1 if mode=="iso-drawing" else math.sqrt(2/3)
    return ((-s*math.sqrt(3)/2,-s/2),(s*math.sqrt(3)/2,-s/2),(0,s))


def projected(p, mode):
    x,y,z = p
    if mode in ("front","top","left"):
        return {"front":(x,z),"top":(x,y),"left":(-y,z)}[mode]
    basis=axes(mode)
    return tuple(sum(value*axis[i] for value,axis in zip(p,basis)) for i in range(2))


def check_case(case_id,observed):
    """Compare a measured/identified feature with the printed final figure.

    The answer is feature-level. No unmarked textbook length becomes a
    numerical fixture; ratios and witness lengths may be in arbitrary units.
    """
    fixtures=json.loads((ROOT/"references/ch56_witnesses.json").read_text())
    if case_id not in fixtures:raise ValueError("No registered observations for "+case_id)
    def satisfied(rule):
        op,field,*args=rule
        value=observed[field]
        if op=="equals":return value==args[0]
        if op=="members":return set(value)==set(args[0])
        if op=="positive":return value>0
        if op=="unequal":return not math.isclose(value,observed[args[0]])
        if op=="occlusion":return value==edge_style(*args)
        if op=="axis-length":return math.isclose(value,observed[args[0]]*math.hypot(*axes(args[1])[args[2]]),rel_tol=1e-8)
        raise ValueError("Unknown feature criterion "+op)
    return all(satisfied(r) for r in fixtures[case_id]["criteria"])


def self_check():
    examples = json.loads(SHEET.read_text())
    fixtures = json.loads((ROOT/"references/ch56_witnesses.json").read_text())
    expected = {f"5-{i}" for i in range(1,5)} | {f"6-{i}" for i in range(1,7)}
    if set(fixtures)!=expected or {c["id"] for c in examples}!=expected:
        raise ValueError("Incomplete chapter example catalog")
    for key,fixture in fixtures.items():
        answer,changes=fixture["observed"],fixture["counterexample"]
        if not check_case(key,answer) or check_case(key,{**answer,**changes}):
            raise ValueError(f"Answer or counterexample misclassified: {key}")
    for mode,lengths in [("iso-drawing",(1,1,1)),("iso-true",(math.sqrt(2/3),)*3),("cabinet",(1,.5,1))]:
        a=axes(mode)
        for v,s in zip(a,lengths):
            if not math.isclose(math.hypot(*v),s):
                raise ValueError(mode+" axis scale")
        for i,j,angle in ((0,1,135),(1,2,135),(0,2,90)) if mode=="cabinet" else ((0,1,120),(1,2,120),(0,2,120)):
            cosine=sum(x*y for x,y in zip(a[i],a[j]))/(lengths[i]*lengths[j])
            if not math.isclose(cosine,math.cos(math.radians(angle)),abs_tol=1e-10):
                raise ValueError(mode+" axis angle")
    for join,outline,behind,want in [("coplanar",False,False,"omit"),("tangent",False,False,"omit"),
                                      ("tangent",True,False,"visible"),("intersection",False,True,"hidden")]:
        if edge_style(join,outline,behind)!=want:
            raise ValueError("Edge classification failed")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case")
    parser.add_argument("--answer",type=Path,help="JSON with observed features for one case")
    args=parser.parse_args()
    if bool(args.case)!=bool(args.answer):
        parser.error("--case and --answer must be supplied together")
    self_check()
    if args.case:
        accepted=check_case(args.case,json.loads(args.answer.read_text()))
        print("PASS" if accepted else "FAIL")
        raise SystemExit(0 if accepted else 1)
    print("10 textbook answers and 10 counterexamples verified")
