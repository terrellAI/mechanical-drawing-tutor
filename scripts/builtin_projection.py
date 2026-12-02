"""Verify and copy the installed projection HTML files using only Python's stdlib.

This module never imports the CAD generator, calls AI, opens a browser, or uses
the network. Missing or damaged resources are reported, never regenerated.
Only the explicit maintainer command --refresh-manifest writes the manifest.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shlex
import sys
import tempfile


SKILL_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ASSET_ROOT = SKILL_ROOT / "assets" / "builtin"
BUILTIN_FILES = (
    ("projection_teaching_ch3_ch4.html", "teaching", 36),
    ("projection_test_cases_20.html", "regression", 20),
    ("projection_textbook_cases_ch3_ch4.html", "textbook", 68),
)
TEXTBOOK_NUMBERS = {f"3-{number}" for number in range(1, 24)} | {f"4-{number}" for number in range(1, 18)}
EDITIONS = ("both", "all", "teaching", "regression", "textbook")
MANIFEST_NAME = "manifest.json"


class BuiltinAssetsError(RuntimeError):
    """A read-only validation failed; report contains missing/damaged filenames."""

    def __init__(self, report):
        self.report = report
        super().__init__(report["message"])


class _JSONScriptParser(HTMLParser):
    def __init__(self, element_id):
        super().__init__()
        self.element_id = element_id
        self.blocks = []
        self.active = False
        self.closed = 0

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.active = dict(attrs).get("id") == self.element_id
            if self.active:
                self.blocks.append([])

    def handle_endtag(self, tag):
        if tag == "script":
            if self.active:
                self.closed += 1
            self.active = False

    def handle_data(self, data):
        if self.active:
            self.blocks[-1].append(data)


def _embedded_json(document, element_id):
    parser = _JSONScriptParser(element_id)
    parser.feed(document)
    parser.close()
    if len(parser.blocks) != 1 or parser.closed != 1:
        raise ValueError("必须有且只有一个完整的 " + element_id + " JSON 脚本")
    payload = json.loads("".join(parser.blocks[0]))
    if not isinstance(payload, dict):
        raise ValueError(element_id + " 必须是 JSON 对象")
    return payload


def _nonempty_text(value):
    return isinstance(value, str) and bool(value.strip())


def _embedded_model_present(model, edition):
    if not isinstance(model, dict):
        return False
    if model.get("version") == 1:
        positions = model.get("positions")
        return isinstance(positions, list) and len(positions) >= 9 and len(positions) % 9 == 0
    if edition in ("teaching", "textbook") and model.get("version") == 2 and model.get("kind") == "primitives":
        return any(isinstance(model.get(kind), list) and model[kind] for kind in ("points", "lines", "faces"))
    return False


def _inspect_course(raw, record, expected_count):
    errors = record["errors"]
    try:
        course = _embedded_json(raw.decode("utf-8-sig"), "course-data")
    except (UnicodeError, ValueError) as error:
        errors.append("HTML 课程数据无效：" + str(error))
        return
    edition = record["edition"]
    if course.get("edition") != edition:
        errors.append("course-data.edition 应为 " + edition)
    cases = course.get("cases")
    if not isinstance(cases, list):
        errors.append("course-data.cases 必须是案例列表")
        return
    record["case_count"] = len(cases)
    if len(cases) != expected_count:
        errors.append("实际案例数应为 " + str(expected_count) + "，得到 " + str(len(cases)))
    ids = set()
    groups = Counter()
    textbook_numbers = []
    for number, case in enumerate(cases, 1):
        label = "案例 " + str(number) + "："
        if not isinstance(case, dict):
            errors.append(label + "必须是对象")
            continue
        case_id = case.get("id")
        if not _nonempty_text(case_id) or case_id in ids:
            errors.append(label + "id 缺失或重复")
        else:
            ids.add(case_id)
        document = case.get("document")
        try:
            if not _nonempty_text(document):
                raise ValueError("缺少内嵌 document")
            lesson = _embedded_json(document, "lesson-data")
            if not _embedded_model_present(lesson.get("model3d"), edition):
                raise ValueError("缺少有效的内嵌 model3d 数据")
            record["model3d_count"] += 1
        except ValueError as error:
            errors.append(label + str(error))
        if edition == "textbook":
            example_number = case.get("example_number")
            if _nonempty_text(example_number):
                textbook_numbers.append(example_number)
                if example_number not in TEXTBOOK_NUMBERS:
                    errors.append(label + "编号例题必须属于第3章3-1至3-23或第4章4-1至4-17")
            elif example_number is not None:
                errors.append(label + "example_number 应为教材题号，补充方法用 null")
            pages = case.get("source_pages")
            if not isinstance(pages, list) or not pages or any(type(page) is not int or not 67 <= page <= 175 for page in pages):
                errors.append(label + "缺少有效的第3—4章印刷页 source_pages")
            figures = case.get("source_figures")
            if not isinstance(figures, list) or not figures or any(not _nonempty_text(figure) for figure in figures):
                errors.append(label + "缺少教材图号 source_figures")
        if edition == "regression":
            group = case.get("source_group")
            if _nonempty_text(group):
                record["source_group_count"] += 1
                groups[group] += 1
            else:
                errors.append(label + "缺少 source_group")
            examples = case.get("usage_examples")
            if isinstance(examples, list):
                record["usage_example_count"] += len(examples)
            if not isinstance(examples, list) or len(examples) != 6:
                errors.append(label + "必须提供六条用法示例")
            elif any(not isinstance(item, dict) or not _nonempty_text(item.get("label"))
                     or not _nonempty_text(item.get("prompt")) for item in examples):
                errors.append(label + "用法示例必须含非空 label 和 prompt")
    record["source_groups"] = dict(groups)
    if edition == "regression" and record["usage_example_count"] != 120:
        errors.append("20 个复杂模型必须共含 120 条用法示例")
    if edition == "textbook":
        record["numbered_example_count"] = len(textbook_numbers)
        record["supplemental_family_count"] = len(cases)-len(textbook_numbers)
        if len(textbook_numbers) != 40 or set(textbook_numbers) != TEXTBOOK_NUMBERS:
            errors.append("教材例题必须完整且不重复地覆盖3-1至3-23及4-1至4-17，共40题")
        if record["supplemental_family_count"] != 28:
            errors.append("教材补充构造与方法必须为28组，不能与编号例题混计")
        coverage = course.get("coverage")
        if not isinstance(coverage, dict):
            errors.append("教材课程缺少 coverage 覆盖记录")
        else:
            for field, count in (("numbered_examples", 40), ("supplemental_families", 28)):
                if type(coverage.get(field)) is not int or coverage[field] != count:
                    errors.append("coverage." + field + " 应为 " + str(count))
            for chapter, count in ((3, 23), (4, 17)):
                field = f"chapter{chapter}_numbers"
                numbers = coverage.get(field)
                expected = {f"{chapter}-{number}" for number in range(1, count+1)}
                if not isinstance(numbers, list) or len(numbers) != count or not all(isinstance(n, str) for n in numbers) or set(numbers) != expected:
                    errors.append("coverage." + field + " 未完整记录相应章节编号例题")


def _read_manifest(root, missing, errors):
    path = root / MANIFEST_NAME
    try:
        manifest = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        missing.append(MANIFEST_NAME)
        return None
    except (OSError, UnicodeError, ValueError) as error:
        errors[MANIFEST_NAME] = ["清单不可读取或 JSON 无效：" + str(error)]
        return None
    problems = []
    if not isinstance(manifest, dict) or type(manifest.get("schema_version")) is not int or manifest["schema_version"] != 1:
        problems.append("清单 schema_version 必须为 1")
    files = manifest.get("files") if isinstance(manifest, dict) else None
    if not isinstance(files, dict) or set(files) != {name for name, _, _ in BUILTIN_FILES}:
        problems.append("清单必须且只能记录固定的三份 HTML 文件")
    else:
        for name, edition, count in BUILTIN_FILES:
            entry = files[name]
            if not isinstance(entry, dict):
                problems.append(name + " 的清单记录必须是对象")
                continue
            digest = entry.get("sha256")
            if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
                problems.append(name + " 的 SHA-256 无效")
            if type(entry.get("bytes")) is not int or entry["bytes"] <= 0:
                problems.append(name + " 的字节数无效")
            if entry.get("edition") != edition or type(entry.get("case_count")) is not int or entry["case_count"] != count:
                problems.append(name + " 的 edition 或 case_count 无效")
    if problems:
        errors[MANIFEST_NAME] = problems
        return None
    return manifest


def _commands(root, affected_files):
    editions = [edition for name, edition, _ in BUILTIN_FILES if name in affected_files]
    if len(editions) == 3:
        selected = ["all"]
    elif set(editions) == {"teaching", "regression"}:
        selected = ["both"]
    else:
        selected = editions
    commands = [shlex.join(["python", str(SKILL_ROOT / "scripts" / "projection_teaching.py"),
                            "--out", str(root), "--edition", edition]) for edition in selected]
    return {
        "generation_command": "\n".join(commands) if commands else None,
        "generation_commands": commands,
        "refresh_command": shlex.join(["python", "-S", str(Path(__file__).resolve()), "--asset-root", str(root), "--refresh-manifest"]),
    }


def _inspect_assets(asset_root=None, check_manifest=True):
    root = Path(asset_root).resolve() if asset_root is not None else DEFAULT_ASSET_ROOT
    missing, errors, files, contents = [], {}, [], {}
    manifest = _read_manifest(root, missing, errors) if check_manifest else None
    for name, edition, count in BUILTIN_FILES:
        path = root / name
        record = dict(file=name, path=str(path), edition=edition, status="missing", sha256=None,
                      bytes=None, case_count=None, model3d_count=0, source_group_count=0,
                      usage_example_count=0, source_groups={}, numbered_example_count=0,
                      supplemental_family_count=0, errors=[])
        files.append(record)
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            missing.append(name)
            continue
        except OSError as error:
            record["errors"].append("文件不可读取：" + str(error))
        else:
            contents[name] = raw
            record["bytes"] = len(raw)
            record["sha256"] = hashlib.sha256(raw).hexdigest()
            _inspect_course(raw, record, count)
            if manifest is not None:
                expected = manifest["files"][name]
                if record["sha256"] != expected["sha256"].lower():
                    record["errors"].append("SHA-256 与 manifest.json 不一致")
                if record["bytes"] != expected["bytes"]:
                    record["errors"].append("字节数与 manifest.json 不一致")
        if record["errors"]:
            record["status"] = "invalid"
            errors[name] = record["errors"]
        else:
            record["status"] = "ready" if manifest is not None or not check_manifest else "unverified"
    status = "invalid" if errors else "missing" if missing else "ready"
    message = {
        "ready": "三份内置 HTML 已完整，可直接打开；正常使用无需调用 AI、CAD 或联网。",
        "missing": "内置 HTML 资源不完整，是否先生成缺失的 HTML？",
        "invalid": "内置 HTML 或校验清单存在破损，是否先修复？",
    }[status]
    affected_files = set(missing) | set(errors)
    commands = _commands(root, affected_files)
    if status != "ready" and commands["generation_command"] is None:
        message = ("三份内置 HTML 均已存在且内容有效，缺少校验清单；请补齐校验清单后直接打开。"
                   if MANIFEST_NAME in missing else
                   "三份内置 HTML 均已存在且内容有效，但校验清单损坏，是否先修复校验清单？")
    report = dict(ready=status == "ready", status=status, asset_root=str(root), missing=missing,
                  invalid=list(errors), errors=errors, files=files, message=message,
                  manifest_path=str(root / MANIFEST_NAME), **commands)
    if manifest is not None:
        report["skill_version"] = manifest.get("skill_version", "")
    index = root / "index.html"
    if index.is_file():
        report["entry_path"] = str(index)
    return report, contents


def verify_builtin_assets(asset_root=None):
    """Return a read-only report with ready/status, missing/invalid and files.

    ``files`` always lists all three fixed documents with measured sha256, bytes and
    case_count (None when unavailable). ``invalid`` contains filenames; details
    are in ``errors`` and each file's ``errors``. Invalid takes precedence over
    missing if the installation has both kinds of problems.
    """
    return _inspect_assets(asset_root)[0]


def _stage_bytes(path, data):
    with tempfile.NamedTemporaryFile(prefix=".builtin-", suffix=".tmp", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(data)
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    return temporary


def copy_builtin_assets(out, edition="both", asset_root=None):
    """Validate the entire bundle, then copy selected original bytes.

    The verified in-memory bytes are the bytes written, so a source file change
    after validation cannot silently introduce an unverified copy. Validation
    failure occurs before the destination directory is created or modified.
    """
    if edition not in EDITIONS:
        raise ValueError("edition must be both, all, teaching, regression, or textbook")
    report, contents = _inspect_assets(asset_root)
    if not report["ready"]:
        raise BuiltinAssetsError(report)
    destination = Path(out).resolve()
    selected = [name for name, kind, _ in BUILTIN_FILES
                if edition == "all" or edition == kind or edition == "both" and kind in ("teaching", "regression")]
    destination.mkdir(parents=True, exist_ok=True)
    staged = []
    try:
        for name in selected:
            target = destination / name
            if target.is_dir():
                raise IsADirectoryError(str(target))
        for name in selected:
            target = destination / name
            staged.append((_stage_bytes(target, contents[name]), target))
        for temporary, target in staged:
            temporary.replace(target)
    finally:
        for temporary, _ in staged:
            temporary.unlink(missing_ok=True)
    return [str(destination / name) for name in selected]


def refresh_builtin_manifest(asset_root=None):
    """Explicit maintainer action after generating all three static HTML files."""
    report, _ = _inspect_assets(asset_root, check_manifest=False)
    if not report["ready"]:
        raise BuiltinAssetsError(report)
    try:
        instructions = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        version = re.search(r"当前更新[：:]\s*`([^`]+)`", instructions)
    except OSError:
        version = None
    manifest = dict(schema_version=1, skill_version=version.group(1) if version else "unversioned",
                    generated_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    files={record["file"]: {key: record[key] for key in ("edition", "sha256", "bytes", "case_count")}
                           for record in report["files"]})
    target = Path(report["manifest_path"])
    temporary = _stage_bytes(target, (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    try:
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return verify_builtin_assets(asset_root)


def _print_status(report):
    print(report["message"])
    if report["ready"]:
        if "entry_path" in report:
            print("打开入口：" + report["entry_path"])
        for record in report["files"]:
            print("打开文件：" + record["path"] + "（" + str(record["case_count"]) + " 个案例）")
        return
    if report["missing"]:
        print("缺失文件：" + "、".join(report["missing"]))
    for name in report["invalid"]:
        print("损坏或校验失败：" + name + "；" + "；".join(report["errors"][name]))
    if report["generation_command"] is not None:
        print("生成命令（需可用的 CAD 生成环境；本命令不会自动执行）：")
        print(report["generation_command"])
        print("生成完成后，由维护者记录清单：")
    else:
        print("补齐或修复校验清单命令（不会自动执行）：")
    print(report["refresh_command"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--status", action="store_true", help="显示现成 HTML 的状态与打开/生成/修复提示")
    action.add_argument("--verify", action="store_true", help="只读校验并输出 JSON 报告")
    action.add_argument("--out", type=Path, help="验证后逐字节复制选中的内置 HTML")
    action.add_argument("--refresh-manifest", action="store_true", help="维护者：检查静态文件后明确更新清单")
    parser.add_argument("--edition", choices=EDITIONS, default="both",
                        help="both 保留原两份；all 复制三份；textbook 仅复制68组教材完整例题与方法")
    parser.add_argument("--asset-root", type=Path, help="指定内置资源目录；默认相对本脚本定位 assets/builtin")
    args = parser.parse_args(argv)
    try:
        if args.out is not None:
            paths = copy_builtin_assets(args.out, args.edition, args.asset_root)
            print(json.dumps(dict(status="copied", paths=paths), ensure_ascii=False, indent=2))
            return 0
        report = refresh_builtin_manifest(args.asset_root) if args.refresh_manifest else verify_builtin_assets(args.asset_root)
        if args.verify or args.refresh_manifest:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            _print_status(report)
        return 0 if report["ready"] else 2
    except BuiltinAssetsError as error:
        print(json.dumps(error.report, ensure_ascii=False, indent=2))
        return 2
    except (OSError, ValueError) as error:
        print("内置 HTML 操作失败：" + str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
