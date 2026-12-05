"""Bind one measured dimension, its witness lines and its label to one teaching step."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import math
import re

VIEWS = {"front": "主视图", "top": "俯视图", "left": "左视图"}
TYPES = {"定形", "定位", "总体", "参考"}


def install_dimension_steps(lesson, dimensions, datums):
    """Start on a clean finished projection. Each step places one annotation."""
    elements = {e["id"]: e for e in lesson["scene"]["elements"]}
    actions = lesson["timeline"]["actions"]
    retained = [a for a in actions if a["kind"] == "observe" and a["disclosure"] == "given"]
    for action in actions:
        if action in retained:
            continue
        for key in action["targets"]:
            if elements[key]["type"] != "text":
                raise ValueError("A dimension lesson requires finished base views")
            lesson["scene"]["elements"].remove(elements[key])
    actions.clear()
    lesson["steps"] = [dict(id="dimension-datums",stage=0,disclosure="given",title="选择标注基准",
                            description="在完成的三视图上辨认基准，点击“下一个尺寸”开始标注。"
                                + "长、宽、高分别取" + "、".join(datums[k] for k in ("length","depth","height")) + "。")]
    stage = max([0] + [a["stage"] for a in actions])
    for index, d in enumerate(dimensions, 1):
        stage += 1
        for key in d["targets"]:
            elements[key].update(layer="note", stage=stage)
        title = f"{VIEWS[d['view']]} · {d['feature']} {d['label']}"
        description = f"{d['category']}尺寸。{d['basis']}。{d['reason']}。"
        entry = dict(stage=stage, title=title, description=description, disclosure="solution")
        actions.append(dict(entry, id=f"dimension-{index}", kind="dimension", targets=d["targets"],
                            sources=d["sources"], duration_ms=350, hold_ms=750))
        lesson["steps"].append(dict(entry, id=f"dimension-step-{index}"))
    lesson["dimension_contract"] = dict(datums=datums, dimensions=dimensions)
    validate_dimension_steps(lesson)


def validate_dimension_steps(lesson):
    contract = lesson["dimension_contract"]
    if set(contract["datums"]) != {"length","depth","height"} or not all(contract["datums"].values()):
        raise ValueError("Dimension playback requires three datums")
    rows = contract["dimensions"]
    elements = {e["id"]:e for e in lesson["scene"]["elements"]}
    actions = [a for a in lesson["timeline"]["actions"] if a["kind"] == "dimension"]
    if not rows or len(actions) != len(rows) or len({r["key"] for r in rows}) != len(rows):
        raise ValueError("Require one distinct dimension per action")
    seen = set()
    for d,a in zip(rows,actions):
        ids=d["targets"]
        if len(ids)!=len(set(ids)) or seen.intersection(ids) or a["targets"]!=ids:
            raise ValueError("Dimension annotations must have exclusive action ownership")
        seen.update(ids)
        parts=[elements[k] for k in ids]
        if (d["category"] not in TYPES or not d["basis"] or not d["reason"] or not d["feature"]
            or not a["sources"] or not all(elements[k].get("view")==d["view"] for k in a["sources"])):
            raise ValueError("Each dimension needs a feature, datum, view and existing drawing sources")
        if any(e.get("view")!=d["view"] or e["stage"]!=a["stage"] or e.get("hide_after_action_id") for e in parts):
            raise ValueError("A dimension must appear together and persist")
        if [e["text"] for e in parts if e["type"]=="text"]!=[d["label"]] or not any(e["type"]=="polyline" for e in parts):
            raise ValueError("Exactly one complete annotation required")
        value=re.search(r"(?:[0-9]+\s*[×x]\s*)?[ØΦ⌀R(]*\s*(\d+(?:\.\d+)?)",d["label"])
        if not value or not math.isclose(float(value[1]),d["measured"],abs_tol=.001):
            raise ValueError("Dimension label does not match geometry")
    extras=[e for e in elements.values() if e.get("view") in VIEWS and e.get("layer")=="note" and e["type"] in ("polyline","text") and e["id"] not in seen]
    if extras:raise ValueError("Unscheduled annotation in a dimension view")
    return len(rows)
