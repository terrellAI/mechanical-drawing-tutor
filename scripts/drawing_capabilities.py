"""Resolve a geometric problem's goals and evidence to prerequisite capabilities."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import argparse
import ast
import json
from functools import lru_cache
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

@lru_cache(maxsize=1)
def graph():
    catalog=json.loads((ROOT/"references/drawing-knowledge-graph.json").read_text())
    nodes=catalog["nodes"]
    for n in nodes.values():
        module,_,function=n["implementation"].partition(":")
        path=ROOT/"scripts"/(module+".py")
        if not path.is_file() or not (ROOT/"scripts"/n["test"]).is_file():
            raise ValueError("Knowledge graph implementation/test missing: "+n["label"])
        if function and not any(isinstance(stmt,ast.FunctionDef) and stmt.name==function for stmt in ast.parse(path.read_text()).body):
            raise ValueError("Unknown capability implementation: "+n["implementation"])
    ordered(nodes,nodes)
    for refs in [*catalog["goals"].values(),catalog["legacy"].values()]:
        if set(refs)-nodes.keys():raise ValueError("Unregistered rule")
    return catalog


def ordered(nodes,requested):
    order=[];visiting=set()
    def visit(key):
        if key in visiting: raise ValueError("Cycle at "+key)
        if key in order:return
        if key not in nodes: raise ValueError("Unknown rule: "+key)
        visiting.add(key)
        for dep in nodes[key]["requires"]:visit(dep)
        visiting.remove(key);order.append(key)
    for key in requested:visit(key)
    return order


def complex_family(kind,features):
    """Positive admission requires at least two independent solid modifications."""
    if kind!="solid":return ""
    modifications={name:operation for operation,name in features}
    if len(modifications)<2:return ""
    operations=set(modifications.values())
    if operations=={"add"}:return "叠加型"
    if operations=={"cut"}:return "切割型"
    if operations=={"add","cut"}:return "综合型"
    raise ValueError("Unknown feature operation")


def axonometric_only(views):
    return bool(views) and set(views)<= {'iso','cabinet'}


def resolve_problem(problem):
    g=graph();kind=problem["kind"];goals=set(problem["goals"])
    if kind not in ("primitive","solid"):raise ValueError("Unknown geometry kind")
    if "dimension" in goals:raise ValueError("本版仅支持作投影视图，§5-4 提供尺寸标注原理阅读。")
    if goals-g["goals"].keys():raise ValueError("Unknown problem goal")
    if "complex-regression" in goals and kind=="primitive":
        raise ValueError("组合体尺寸测试要求实体")
    if "complex-regression" in goals and not complex_family(kind,problem.get("features",[])):
        raise ValueError("复杂组合体需要可辨识的独立实体特征")
    need=[]
    if goals & {"complete","axonometric","alternatives","intersect","sheet"}:
        need.append("solid-visible" if kind=="solid" else "primitives-visible")
    if problem.get("from_views") and "axonometric" in goals:need.append("orthographic")
    if kind=="solid" and axonometric_only(problem.get("input_views")) and goals & {"complete","construct","sheet"}:need.append("three-from-axon")
    supplied=set(problem.get("input_views",[]))
    if kind=="solid" and len(supplied)==2 and supplied<={"front","top","left"} and "complete" in goals:
        need.append("complete-from-two")
    for name in sorted(goals):need.extend(g["goals"][name])
    return ordered(g["nodes"],need)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--problem",type=Path)
    args=parser.parse_args()
    print(json.dumps(resolve_problem(json.loads(args.problem.read_text())) if args.problem else graph(),ensure_ascii=False,indent=2))
