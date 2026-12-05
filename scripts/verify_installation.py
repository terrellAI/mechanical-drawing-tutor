#!/usr/bin/env python3
"""Verify bundled offline HTML, optionally followed by the native CAD flow.

Run with the installed environment's Python and an output directory, from any
working directory. This checks actual generated data and restricted outputs;
it does not claim to replace real browser, GPU, or phone verification.
"""
from __future__ import annotations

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
from html.parser import HTMLParser
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parent.parent
PROMPT_GUIDE = Path("references/prompt-examples.md")
if __package__:
    from .runtime_support import interpreter_command
    from .projection_complex_catalog import installation_usage_examples
else:
    # Only load our bundled helper, even when -I/-P excludes the script directory.
    _runtime_spec = importlib.util.spec_from_file_location("drawing_runtime_support", ROOT/"scripts/runtime_support.py")
    _runtime_module = importlib.util.module_from_spec(_runtime_spec)
    _runtime_spec.loader.exec_module(_runtime_module)
    interpreter_command = _runtime_module.interpreter_command
    _catalog_spec = importlib.util.spec_from_file_location("drawing_complex_catalog", ROOT/"scripts/projection_complex_catalog.py")
    _catalog_module = importlib.util.module_from_spec(_catalog_spec)
    _catalog_spec.loader.exec_module(_catalog_module)
    installation_usage_examples = _catalog_module.installation_usage_examples


class LessonHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.in_data = False
        self.data = []
        self.external_resources = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "script" and values.get("id") == "lesson-data":
            self.in_data = True
        for key in ("src", "href"):
            value = values.get(key, "")
            if value and not value.startswith(("#", "data:", "blob:")):
                self.external_resources.append([tag, key, value])

    def handle_data(self, data):
        if self.in_data:
            self.data.append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_data = False


def read_embedded_lesson(path):
    text = Path(path).read_text(encoding="utf-8")
    parsed = LessonHTML()
    parsed.feed(text)
    if not parsed.data:
        raise ValueError(f"No embedded lesson JSON: {path}")
    if parsed.external_resources:
        raise ValueError(f"HTML uses other resources: {parsed.external_resources}")
    if re.search(r"\b(?:fetch|XMLHttpRequest|WebSocket|importScripts)\s*\(", text):
        raise ValueError("HTML contains a network-loading call")
    return json.loads("".join(parsed.data)), text


def verify_restricted_payload(payload, raw_html, mode, excluded_step_base64):
    """Reject disclosure through geometry, actions, explanations, or attachments."""
    def contains_model_data(value):
        if isinstance(value, dict):
            return any(key in ("model3d", "step_attachment") or contains_model_data(item)
                       for key, item in value.items())
        if isinstance(value, list):
            return any(contains_model_data(item) for item in value)
        return False
    # Shared fallback code can mention the property name without its data.
    if contains_model_data(payload) or (excluded_step_base64 and excluded_step_base64 in raw_html):
        raise ValueError(f"{mode} output leaks the model/STEP")
    if payload.get("mode") != mode:
        raise ValueError(f"{mode} file has the wrong export mode")
    allowed_layers = {"given", "center", "note"}
    allowed_disclosures = {"given"}
    if mode == "construction":
        allowed_layers.update(("construction", "transfer"))
        allowed_disclosures.add("construction")
    elif mode != "exercise":
        raise ValueError("Only construction or exercise is a restricted export")
    if any(e["layer"] not in allowed_layers for e in payload["scene"]["elements"]):
        raise ValueError(f"{mode} output contains excluded elements")
    if any(a["disclosure"] not in allowed_disclosures for a in payload["timeline"]["actions"]):
        raise ValueError(f"{mode} output contains excluded actions")
    if any(step["disclosure"] not in allowed_disclosures for step in payload["steps"]):
        raise ValueError(f"{mode} output contains excluded step explanations")


def verify_generated_data(directory):
    """Check the real sample's content, file identity, and disclosure boundary."""
    directory = Path(directory)
    full, text = read_embedded_lesson(directory / "lesson.html")
    actions = full["timeline"]["actions"]
    if len(actions) != 180:
        raise ValueError(f"The sample must retain all 180 pen actions, got {len(actions)}")
    if full.get("initial_stage") != 0 or full.get("auxiliary_visible") is not True:
        raise ValueError("The lesson must start at the beginning with auxiliary lines enabled")
    if not {"front", "top", "left", "iso"}.issubset(full["views"]):
        raise ValueError("The complete four-view sheet is missing a view")
    model = full["model3d"]
    if model["triangle_count"] <= 0 or not model["positions"]:
        raise ValueError("The 3D model has no triangles")
    attachment = model["step_attachment"]
    embedded = base64.b64decode(attachment["base64"], validate=True)
    step_path = directory / "lesson.step"
    if embedded != step_path.read_bytes():
        raise ValueError("The HTML STEP bytes differ from the exported model")
    digest = hashlib.sha256(embedded).hexdigest()
    if attachment["sha256"] != digest or attachment["byte_count"] != len(embedded):
        raise ValueError("The embedded STEP identity is inconsistent")
    report = json.loads((directory / "lesson.step.validation.json").read_text(encoding="utf-8"))
    if report["status"] != "passed" or report["after"]["solid_count"] != 1:
        raise ValueError("The native STEP export/readback has not passed")
    if report["sha256"] != digest or report["byte_count"] != len(embedded):
        raise ValueError("The STEP verification report belongs to different file bytes")
    required_checks = {"valid_solid_brep", "solid_count_preserved", "volume_preserved", "bounds_preserved", "millimetre_file_units"}
    if any(report.get("checks", {}).get(name) is not True for name in required_checks):
        raise ValueError("The STEP report is missing a required successful check")
    if attachment["source_mode"] != "proportional" or not attachment["assumptions"]:
        raise ValueError("The undimensioned example must declare its proportional assumptions")
    restricted = {}
    for mode in ("construction", "exercise"):
        payload, restricted_text = read_embedded_lesson(directory / f"lesson-{mode}.html")
        verify_restricted_payload(payload, restricted_text, mode, attachment["base64"])
        restricted[mode] = len(payload["timeline"]["actions"])
    return {"actions": len(actions), "four_views": True,
            "triangle_count": model["triangle_count"],
            "step_sha256": digest, "step_bytes": len(embedded),
            "step_readback": "passed", "restricted_action_counts": restricted,
            "offline_resources": "all embedded"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="Directory for actual sample outputs and verification report")
    parser.add_argument("--with-raster", action="store_true", help="Also exercise Chinese PNG/PDF export and the three analytic lessons")
    parser.add_argument("--builtin-only", action="store_true", help="Verify the installed offline HTML using only the Python standard library; do not load CAD or regenerate files")
    args = parser.parse_args(argv)
    if args.builtin_only and args.with_raster:
        parser.error("--builtin-only cannot be combined with --with-raster")
    output = args.out.expanduser().resolve()
    output.mkdir(parents=True, exist_ok=True)
    report_path = output / "verification.json"
    checks = []
    summary = {"schema_version": 1, "status": "running", "python": sys.version,
               "python_executable": sys.executable, "skill_directory": str(ROOT),
               "scope": "portable resources, platform distribution format, bundled offline HTML and complete installation size" if args.builtin_only else "portable resources, platform distribution format, bundled offline HTML, complete installation size, native CAD, generated projections, lesson data, STEP and disclosure filtering",
               "browser": {"status": "not_run", "reason": "Run the real-browser checklist separately; this command does not start a browser."},
               "checks": checks}

    def run(name, script, *arguments):
        start = time.monotonic()
        command = interpreter_command(str(ROOT / "scripts" / script), *map(str, arguments))
        result = subprocess.run(command, cwd=output, capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=300,
                                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"})
        log = output / f"{name}.log"
        log.write_text(result.stdout + result.stderr, encoding="utf-8")
        checks.append({"name": name, "status": "passed" if result.returncode == 0 else "failed",
                       "exit_code": result.returncode, "seconds": round(time.monotonic()-start, 3),
                       "log": str(log), "command": command})
        if result.returncode:
            raise RuntimeError(f"{name} failed; inspect {log}\n{result.stderr[-1800:]}")
        print(f"PASS {name}", flush=True)

    try:
        guide = (ROOT / PROMPT_GUIDE).read_text(encoding="utf-8")
        examples = re.findall(r"^\*\*([A-I]\d+)　[^\n]+\*\*\n\n> \S", guide, re.MULTILINE)
        if (len(set(examples)) < 64 or len(examples) != len(set(examples))
                or {key[0] for key in examples} != set("ABCDEFGHI")):
            raise ValueError(f"{PROMPT_GUIDE} 缺少提示词分类、独立案例或可复制的正文")
        checks.append({"name": "00-prompt-guide", "status": "passed",
                       "path": PROMPT_GUIDE.as_posix(), "examples": len(examples)})
        run("00-platform-resources", "portable_resources.py", "--check")
        builtin_spec = importlib.util.spec_from_file_location("drawing_builtin_projection", ROOT/"scripts/builtin_projection.py")
        builtin_module = importlib.util.module_from_spec(builtin_spec)
        builtin_spec.loader.exec_module(builtin_module)
        builtin = builtin_module.verify_builtin_assets()
        summary["builtin"] = builtin
        checks.append({"name": "00-builtin-html", "status": "passed" if builtin["ready"] else "failed", "details": builtin})
        if not builtin["ready"]:
            summary["status"] = "needs_builtin_assets"
            missing_html = [name for name in builtin["missing"] if str(name).endswith(".html")]
            budget = builtin.get("project_size_budget", {})
            if budget and not budget.get("ready"):
                summary["status"] = "needs_size_optimization"
                print("项目体积未通过约束：单文件必须严格小于10MB，整个安装项目不得超过30MB。")
                for error in budget.get("errors", []):
                    print(error)
                print("请先无损优化HTML和重复资源，保留全部案例、三维和教学步骤；仅拆分文件不会减少总量。")
            elif missing_html:
                print("安装文件已就位，缺少内置HTML：" + "、".join(missing_html))
                print("是否先补齐上面列出的内置HTML？已有文件可直接打开；本轮已授权补齐时直接执行。")
            else:
                print("内置HTML或校验清单未通过完整性检查：" + "、".join(builtin["invalid"] + builtin["missing"]))
                print("是否先修复对应文件或校验清单？现有文件未被覆盖。")
            return 2
        print("PASS 00-builtin-html：36个教学单元、68组教材完整例题与方法、20个复杂模型；可直接离线打开，无需AI。", flush=True)
        budget = builtin["project_size_budget"]
        print("PASS 00-project-size：完整安装项目 " + str(budget["total_bytes"]) + " 字节，"
              + str(budget["file_count"]) + " 个文件；总量不超过30MB、单文件严格小于10MB。", flush=True)
        run("00-html-style", "html_style.py")
        run("00-ch56-drawing-rules", "ch56_regression.py")
        run("00-composite-study", "test_teaching_sequence.py")
        if not args.builtin_only:
            run("01-environment", "check_environment.py", "--require", "cad", "--require", "step",
                "--json", output / "environment.json")
            run("02-full-lesson", "example_interactive_lesson.py", "--out", output / "lesson.html",
                "--json", output / "lesson.json")
            for mode in ("construction", "exercise"):
                run(f"03-{mode}", "interactive_lesson.py", output / "lesson.json", "--out",
                    output / f"lesson-{mode}.html", "--mode", mode)
            run("04-step-to-views", "four_view_sheet.py", "--step", output / "lesson.step", "--out",
                output / "four-views", "--formats", "svg,png,pdf" if args.with_raster else "svg")
            details = verify_generated_data(output)
            checks.append({"name": "05-output-integrity", "status": "passed", "details": details})
            print("PASS 05-output-integrity", flush=True)
            if args.with_raster:
                run("06-analytic-lessons", "example_lessons.py", "--case", "all", "--mode", "full",
                    "--out", output / "analytic-lessons", "--formats", "svg,png,pdf")
        summary["status"] = "passed"
    except (ValueError, KeyError, TypeError, RuntimeError, OSError, subprocess.TimeoutExpired) as error:
        summary["status"] = "failed"
        summary["error"] = str(error)
        print(f"FAIL {error}", file=sys.stderr)
    finally:
        summary["generated_files"] = [str(p.relative_to(output)) for p in sorted(output.rglob("*")) if p.is_file() and p != report_path]
        report_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Report: {report_path}")
    if summary["status"] == "passed":
        print("内置离线入口：" + str(ROOT/"assets/builtin/index.html"))
        print("课程入口已齐全：第3—4章的36个单元、68组教材任务和20个复杂模型；第5—6章的原理与建模、10道教材例题、124组轴测图与按构造特征筛选的复杂组合体投影测试。")
        print("机械制图学习助手安装成功！\n")
        print("我的小红书 ID：95685656998。欢迎关注我，及时获取机械专业相关的 AI Skill，提升专业课学习体验。")
        print("安装后的用法示例（均对应20案例下拉列表中的真实模型）：")
        for item in installation_usage_examples():
            print(item['label']+'：'+item['prompt'])
        print("需要我给出全部提示词案例吗？")
    return 0 if summary["status"] == "passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
