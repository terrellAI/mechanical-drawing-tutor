"""Compile the existing Python rule source to the syntax supported by browser MicroPython."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import argparse
import ast
from pathlib import Path
import release_numeric_types as primitive_types

ROOT = Path(__file__).resolve().parent
DEFAULT_SCRIPTS = ROOT

# Source-level allowlist for replaying preverified HLR output. CAD and HTML production use the host.
UNITS = {
    "projection_geometry": ["_number","_positive","_vector","project_point"],
    "projection_teaching": ["_sub","_add","_mul","_dot","_cross","_unit","_project","_inside_convex","_face_normal","_occluded","_projected_edge_parameter","_visible_paths"],
    "ch56_catalog": ["K","EMPTY","cartesian","primitive_view"],
    "ch56_projection": ["orthographic_lesson","attach_construction"],
    "drawing_capabilities": ["axonometric_only"],
    "composite_axes": ["dot","unit","canonical","chart","projected_axes"],
    "completion_datums": ["ROUTES","outline","vertices","probes","route_geometry","guides","axis_probes","validate_guides"],
    "projection_guides": ["_crosses","_covered","_guides","reserve_cad_space","validate_auxiliary_guides","validate_paired_transfers"],
    "projection_constraints": ["TOLERANCE","CANONICAL","_close","_distance","_on_element","_anchored","_transverse","required_support_indices","_path","_layout","constrain_projection_lesson","validate_projection_contract"],
    "composite_workflow": ["VIEWS","NAMES","POSE","AXES","FRAME_INK","FINISH_ACTION","FINISH_NOTE","stroke_order","circle_caption","view_box","paper","rectangle","transform","add_finished_sheet","compile_lesson","validate_workflow"],
    "interactive_lesson": ["DISCLOSURES","ELEMENT_FIELDS","COMMON_FIELDS","ACTION_FIELDS","_overlaps","_prepare_lesson"],
}

def expression(text):
    return ast.parse(text,mode="eval").body


class Portable(ast.NodeTransformer):
    def visit_FunctionDef(self,node):
        self.generic_visit(node)
        if node.name in {"_anchored","_transverse"}:
            # A point outside the entire finite path cannot be on a vertex or segment.
            guard = ast.parse("if outside_paper_element(point,element,TOLERANCE): return False").body
            node.body[0:0] = guard
        return node

    def visit_ImportFrom(self,node):
        if node.module in UNITS:
            return None
        return node

    def visit_Call(self,node):
        self.generic_visit(node)
        if ast.unparse(node.func) == "sum":
            node.func = ast.Name("accurate_sum",ast.Load())
        if ast.unparse(node.func) == "dict.fromkeys":
            node.func = ast.Name("ordered_unique", ast.Load())
        if ast.unparse(node.func) in {"math.hypot","math.dist"}:
            node.func = ast.Name(node.func.attr, ast.Load())
        return node

    def visit_DictComp(self,node):
        # The pre-existing element list is traversed in insertion order by compile_lesson.
        self.generic_visit(node)
        if ast.unparse(node) == "{e['id']: e for e in elems}":
            return expression("OrderedDict((e['id'],e) for e in elems)")
        return node

    def visit_Assign(self,node):
        self.generic_visit(node)
        if ast.unparse(node).startswith("elems = {e["):
            node.value = expression("OrderedDict((e['id'],e) for e in doc['scene']['elements'])")
        if isinstance(node.targets[0],ast.Name) and node.targets[0].id == "lengths" and isinstance(node.value,ast.ListComp):
            node.value.elt.func=ast.Name("precise_distance",ast.Load())
        if ast.unparse(node) == "groups = {}":
            node.value = expression("OrderedDict()")
        return node

    def _display(self,node,kind):
        self.generic_visit(node)
        if not any(isinstance(e,ast.Starred) for e in node.elts):
            return node
        # MicroPython accepts *args in calls but not in container literals.
        parts = [("list(" + ast.unparse(x.value) + ")" if isinstance(x,ast.Starred) else "["+ast.unparse(x)+"]") for x in node.elts]
        return expression(kind+"(" + "+".join(parts) + ")")

    def visit_Tuple(self,node):
        return self._display(node,"tuple") if isinstance(node.ctx,ast.Load) else node

    def visit_List(self,node):
        return self._display(node,"list") if isinstance(node.ctx,ast.Load) else node

    def visit_Set(self,node):
        return self._display(node,"set")


def parse(scripts,name):
    return ast.parse((scripts / (name+".py")).read_text())


def selected(scripts,name,requested):
    found = {}
    for item in parse(scripts,name).body:
        if isinstance(item,ast.FunctionDef):
            found[item.name] = item
        elif isinstance(item,ast.Assign) and isinstance(item.targets[0],ast.Name):
            found[item.targets[0].id] = item
    return [found[key] for key in requested]


def main(scripts,dest):
    body = []
    for name,names in UNITS.items():
        body.extend(selected(scripts,name,names))
    # Derive exactly the same public title, subtitle, note and target selection.
    projection_records, = selected(scripts,"composite_study_course",["projection_records"])
    loop = next(x for x in projection_records.body if isinstance(x,ast.For))
    compile_one = ast.parse("def compile_one(lesson,name,target):\n pass").body[0]
    compile_one.body = []
    for statement in loop.body:
        if isinstance(statement,ast.Assign) and ast.unparse(statement.targets[0]) == "record":
            break
        compile_one.body.append(statement)
    compile_one.body.extend(ast.parse("return _prepare_lesson(doc,'full')").body)
    body.append(compile_one)
    module = Portable().visit(ast.Module(body,type_ignores=[]))
    content = (ROOT.parent / 'assets/offline/rule-compat.txt').read_text() + "\n\n" + ast.unparse(ast.fix_missing_locations(module)) + "\n"
    helpers = ast.parse((ROOT/'release_numeric_types.py').read_text())
    exported = [x for x in helpers.body if isinstance(x,ast.FunctionDef) and x.name!="build"]
    data = primitive_types.build(scripts)
    dest.write_text(content + "\nimport hashlib\n" + ast.unparse(ast.Module(exported,type_ignores=[])) +
                    "\nprimitive_masks = " + repr(data) + "\n")

def accelerated(code):
    from release_rule_index import patch
    tree=ast.parse(code)
    generate=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='generate')
    if ast.unparse(generate.body[-1].value)!='json.dumps(encode_value(data))':
        raise ValueError('Browser wire format changed')
    generate.body[-1]=ast.parse('return dump_lesson(data)').body[0]
    files=ROOT.parent/'assets/offline'
    return ((files/'rule-wire.txt').read_text()+'\n'+(files/'rule-index.txt').read_text()+
            '\n_composite_query=False\n'+ast.unparse(patch(tree))+'\n')


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--scripts",type=Path,default=DEFAULT_SCRIPTS)
    p.add_argument("--out",type=Path,default=ROOT / "rules.py")
    args = p.parse_args()
    main(args.scripts,args.out)
