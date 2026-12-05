"""Build four projection exercises per solid using the same verified HLR contours."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from builtin_projection import _embedded_json, decode_case_document
from composite_workflow import compile_lesson, NAMES, VIEWS
from course_packaging import write_course_bundle
from interactive_lesson import write_lesson

BUILTIN = Path(__file__).resolve().parents[1] / "examples/composite-study.html"


def projection_records(lesson, row):
    name = row["section"]
    records = []
    for target in (None, *VIEWS):
        given = [v for v in VIEWS if v != target] if target else []
        doc = compile_lesson(lesson, given_views=given)
        tag = "补" + NAMES[target] if target else "从轴测图画三视图"
        doc["title"] = name + " · " + tag
        doc["subtitle"] = ("已知" + "、".join(NAMES[v] for v in given) + "。先传递外形极限，再逐笔画待补视图。"
                           if given else "从同一实体取得长、宽、高，按同一比例布图，依次画主、俯、左视图。")
        doc["note"] = ("本例的轮廓和遮挡关系按题设参考实体核对。单凭两视图无法判定的结构，可对照模型或补充剖视。"
                       if given else "可用题设实体核对结构及遮挡关系。")
        record = {k:v for k,v in row.items() if not k.startswith("document") and k not in ("part_file","parameters")}
        record.update(id=row["id"].removesuffix("-iso") + "-" + (target or "iso"), title=doc["title"], goal=doc["subtitle"],
                      explanation=[doc["note"], "先定孔轴，先画可见轮廓。每笔收起自己的临时辅助线。"])
        with TemporaryDirectory() as folder:
            path = Path(folder) / "lesson.html"
            write_lesson(doc, path)
            record["document"] = path.read_text(encoding="utf-8")
        records.append(record)
    return records


def study_records(study):
    from cadquery import importers
    from projection_textbook_render import build_solid_textbook_lesson
    from step_export import export_step
    with TemporaryDirectory() as folder:
        step = Path(folder) / (study.key + ".step")
        export_step(study.shape,step,backend="ocp",source_mode="proportional",assumptions=[study.assumptions],expected_solids=1)
        shape = importers.importStep(str(step)).val()
        if any(shape.isInside(point,1e-6) != material for point,material in study.probes):
            raise ValueError(study.key + " STEP 回读后材料探针不一致")
        case = dict(id=study.key,title=study.title,goal="从轴测实体画三视图",points={},lines=[],given_points=[],result_points=[],
                    sequence=[],source_pages=[],parameters={},shape=shape,verified_step=step,source_mode="proportional",
                    given_views=[],input_views=["iso"],known=["题给组合体轴测图。"],solution_steps=["确定长、宽、高。","对长、平高、经 45° 折转传宽。"],
                    parameter_note=study.assumptions,answer_summary="核对三面投影的可见边、遮挡边与孔轴。",checks=study.checks)
        lesson,checks = build_solid_textbook_lesson(case)
        row = dict(id=study.key,section=study.title,source_pages=[],checks=checks,pitfall=study.assumptions,
                   source_label="用户提供的轴测习题图",source_basis="由同一实体投影、消隐并回读 STEP")
        return projection_records(lesson,row)


def variants(row):
    lesson = _embedded_json(decode_case_document(row), "lesson-data")
    return projection_records(lesson, row)


def build(source, output, rebuild_cad=False):
    from concurrent.futures import ProcessPoolExecutor
    course = _embedded_json(source.read_text(encoding="utf-8"),"course-data")
    models = {}
    for row in course["cases"]:
        models.setdefault(row["section"],row)
    if rebuild_cad:
        from composite_study_cases import STUDIES
        groups = {}
        for make in STUDIES:
            study = make()
            groups[study.title] = study_records(study)
        rows = [record for name,row in models.items() for record in (groups[name] if name in groups else variants(row))]
    else:
        with ProcessPoolExecutor(max_workers=4) as pool:
            rows = [record for group in pool.map(variants,models.values()) for record in group]
    course.update(title="组合体投影 · 三视图与补视图",subtitle=f"{len(models)} 个模型，可从轴测图画三视图，或补主、俯、左视图。",cases=rows)
    write_course_bundle(course,output,target_bytes=9_900_000)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--source",type=Path,default=BUILTIN)
    parser.add_argument("--rebuild-cad",action="store_true",help="从参数实体重算九个新题的 HLR，另外两题复用已验证的几何。")
    args = parser.parse_args()
    build(args.source,args.output,args.rebuild_cad)
