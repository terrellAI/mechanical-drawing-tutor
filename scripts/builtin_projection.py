"""Verify and copy the installed projection HTML files using only Python's stdlib.

This module never imports the CAD generator, calls AI, opens a browser, or uses
the network. Missing or damaged resources are reported, never regenerated.
Only the explicit maintainer command --refresh-manifest writes the manifest.
"""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import importlib.util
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
EDITION_SPECS = {edition: (name, count) for name, edition, count in BUILTIN_FILES}
PROJECT_BUDGET_KEY = "project_size_budget"

# Also support direct file loading and isolated Python (-I/-P): do not import
# an unrelated module from the current working directory by accident.
if __package__:
    from .lesson_codec import decode_case_document
    from .size_budget import MAX_FILE_BYTES, MAX_PROJECT_BYTES, SizeBudgetError, measure_project, validate_planned_writes
else:
    def _bundled_helper(name):
        spec = importlib.util.spec_from_file_location("drawing_builtin_" + name, SKILL_ROOT / "scripts" / (name + ".py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    _codec = _bundled_helper("lesson_codec")
    decode_case_document = _codec.decode_case_document
    _budget = _bundled_helper("size_budget")
    MAX_FILE_BYTES, MAX_PROJECT_BYTES = _budget.MAX_FILE_BYTES, _budget.MAX_PROJECT_BYTES
    SizeBudgetError = _budget.SizeBudgetError
    measure_project, validate_planned_writes = _budget.measure_project, _budget.validate_planned_writes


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


def _safe_html_filename(value):
    """Accept only a same-directory ASCII HTML basename, never a URL or path."""
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*\.html", value) is not None


def _declared_files(course):
    packaging = course.get("packaging") if isinstance(course, dict) else None
    parts = packaging.get("parts") if isinstance(packaging, dict) else None
    if not isinstance(parts, list):
        return []
    return [part["file"] for part in parts
            if isinstance(part, dict) and _safe_html_filename(part.get("file"))]


def _inspect_packaging(course, record, cases):
    errors, owners = record["errors"], {}
    packaging = course.get("packaging")
    if not isinstance(packaging, dict):
        errors.append("课程缺少 packaging 分册声明")
        return owners
    entry = EDITION_SPECS[record["edition"]][0]
    if type(packaging.get("schema_version")) is not int or packaging["schema_version"] != 1:
        errors.append("packaging.schema_version 必须为 1")
    if packaging.get("entry") != entry:
        errors.append("packaging.entry 必须为本课程入口 " + entry)
    if packaging.get("current") != record["file"]:
        errors.append("packaging.current 必须与当前文件名一致")
    if type(packaging.get("max_file_bytes")) is not int or packaging["max_file_bytes"] != MAX_FILE_BYTES:
        errors.append("packaging.max_file_bytes 必须为 10000000")
    parts = packaging.get("parts")
    if not isinstance(parts, list) or not parts:
        errors.append("packaging.parts 必须是非空分册列表")
        return owners
    record["entry"] = entry
    record["part_count"] = len(parts)
    if type(packaging.get("part_count")) is not int or packaging["part_count"] != len(parts):
        errors.append("packaging.part_count 与 parts 数量不一致")
    filenames, flattened = [], []
    for position, part in enumerate(parts, 1):
        label = "分册 " + str(position) + "："
        if not isinstance(part, dict):
            errors.append(label + "必须是对象")
            continue
        filename = part.get("file")
        if not _safe_html_filename(filename):
            errors.append(label + "file 必须是安全的同目录 ASCII HTML 文件名")
        elif filename in filenames:
            errors.append(label + "文件名重复")
        else:
            filenames.append(filename)
        if position == 1 and filename != entry:
            errors.append("首册必须使用原课程入口文件名 " + entry)
        if filename == record["file"]:
            record["part_index"] = position
        if not _nonempty_text(part.get("title")):
            errors.append(label + "title 必须为非空文本")
        ids = part.get("case_ids")
        if not isinstance(ids, list) or not ids or any(not _nonempty_text(value) for value in ids):
            errors.append(label + "case_ids 必须为非空案例 ID 列表")
            continue
        start, end = len(flattened)+1, len(flattened)+len(ids)
        if type(part.get("case_start")) is not int or part["case_start"] != start:
            errors.append(label + "case_start 必须延续上一册的全局顺序")
        if type(part.get("case_end")) is not int or part["case_end"] != end:
            errors.append(label + "case_end 与连续案例范围不一致")
        for case_id in ids:
            if case_id in owners:
                errors.append(label + "案例 ID 重复分配：" + case_id)
            elif _safe_html_filename(filename):
                owners[case_id] = filename
        flattened.extend(ids)
    expected_ids = [case.get("id") if isinstance(case, dict) else None for case in cases]
    if flattened != expected_ids:
        errors.append("packaging.parts 必须按完整目录顺序唯一覆盖每个案例")
    if record["file"] not in filenames:
        errors.append("packaging.parts 未记录当前文件")
    if type(packaging.get("part_index")) is not int or packaging["part_index"] != record["part_index"]:
        errors.append("packaging.part_index 与当前分册位置不一致")
    return owners


def _embedded_model_present(model, edition):
    if not isinstance(model, dict):
        return False
    if model.get("version") == 1:
        positions = model.get("positions")
        return isinstance(positions, list) and len(positions) >= 9 and len(positions) % 9 == 0
    if edition in ("teaching", "textbook") and model.get("version") == 2 and model.get("kind") == "primitives":
        return any(isinstance(model.get(kind), list) and model[kind] for kind in ("points", "lines", "faces"))
    return False


_projection_validator = None


def _validate_projection_contract(lesson, required):
    """Load only the adjacent standard-library validator, including under -I."""
    global _projection_validator
    if required and 'projection_contract' not in lesson:
        raise ValueError('projection_contract is required for this course')
    if _projection_validator is None:
        if __package__:
            from .projection_constraints import validate_projection_contract
            _projection_validator = validate_projection_contract
        else:
            _projection_validator = _bundled_helper('projection_constraints').validate_projection_contract
    return _projection_validator(lesson, require=required)


def _inspect_course(raw, record, expected_count, require_contract=False):
    errors = record["errors"]
    try:
        course = _embedded_json(raw.decode("utf-8-sig"), "course-data")
    except (UnicodeError, ValueError) as error:
        errors.append("HTML 课程数据无效：" + str(error))
        return None
    edition = record["edition"]
    if course.get("edition") != edition:
        errors.append("course-data.edition 应为 " + edition)
    cases = course.get("cases")
    if not isinstance(cases, list):
        errors.append("course-data.cases 必须是案例列表")
        return course
    record["catalog_case_count"] = len(cases)
    record["case_count"] = record["local_case_count"] = 0
    if len(cases) != expected_count:
        errors.append("实际案例数应为 " + str(expected_count) + "，得到 " + str(len(cases)))
    owners = _inspect_packaging(course, record, cases)
    packaging = course.get('packaging', {})
    construction_version = (packaging.get('construction_contract_version')
                            if isinstance(packaging, dict) else None)
    record['construction_contract_version'] = construction_version
    if isinstance(packaging, dict) and 'construction_contract_version' in packaging and (
            type(construction_version) is not int or construction_version != 1):
        errors.append('packaging.construction_contract_version 必须为 1')
    if require_contract and construction_version != 1:
        errors.append('当前内置课程必须声明 packaging.construction_contract_version=1')
    require_contract = require_contract or construction_version is not None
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
        if not _nonempty_text(case.get("title")):
            errors.append(label + "title 缺失")
        part_file = case.get("part_file")
        if not _safe_html_filename(part_file):
            errors.append(label + "part_file 必须是安全的同目录 ASCII HTML 文件名")
        elif not isinstance(case_id, str) or owners.get(case_id) != part_file:
            errors.append(label + "part_file 与分册声明不一致")
        encoding = case.get("document_encoding")
        if encoding is not None:
            if encoding != "gzip-base64":
                errors.append(label + "document_encoding 必须为 gzip-base64，旧版原始HTML省略该字段")
            size, digest = case.get("document_bytes"), case.get("document_sha256")
            if type(size) is not int or not 0 < size < MAX_FILE_BYTES:
                errors.append(label + "document_bytes 必须记录严格小于10MB的原始UTF-8字节数")
            if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
                errors.append(label + "document_sha256 必须记录原始课件的SHA-256")
        if part_file == record["file"]:
            record["case_count"] += 1
            record["local_case_count"] += 1
            try:
                if not _nonempty_text(case.get("document")):
                    raise ValueError("本册案例缺少内嵌 document")
                document = decode_case_document(case)
                lesson = _embedded_json(document, "lesson-data")
                if require_contract or 'projection_contract' in lesson:
                    proof = _validate_projection_contract(lesson, require_contract)
                    record['projection_contract_count'] += 1
                    for source, field in (('points', 'constructed_point_count'),
                                          ('strokes', 'constrained_stroke_count'),
                                          ('transfers', 'miter_transfer_count')):
                        record[field] += proof[source]
                if not _embedded_model_present(lesson.get("model3d"), edition):
                    raise ValueError("缺少有效的内嵌 model3d 数据")
                record["model3d_count"] += 1
                record["decoded_document_bytes"] += len(document.encode("utf-8"))
                if encoding == "gzip-base64":
                    record["compressed_case_count"] += 1
            except ValueError as error:
                errors.append(label + str(error))
        elif "document" in case:
            errors.append(label + "外册案例不得重复内嵌 document")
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
    return course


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
    if not isinstance(manifest, dict):
        errors[MANIFEST_NAME] = ["清单必须是 JSON 对象"]
        return None
    if type(manifest.get("schema_version")) is not int or manifest["schema_version"] not in (2, 3):
        problems.append("清单 schema_version 必须为 2（旧版）或 3（构造约束版）")
    contract_version = manifest.get('construction_contract_version')
    if (manifest.get('schema_version') == 3 or contract_version is not None) and (
            type(contract_version) is not int or contract_version != 1):
        problems.append('构造约束清单 construction_contract_version 必须为 1')
    if type(manifest.get("max_file_bytes")) is not int or manifest["max_file_bytes"] != MAX_FILE_BYTES:
        problems.append("清单 max_file_bytes 必须为 10000000")
    if type(manifest.get("max_project_bytes")) is not int or manifest["max_project_bytes"] != MAX_PROJECT_BYTES:
        problems.append("清单 max_project_bytes 必须为 30000000")
    editions = manifest.get("editions")
    files = manifest.get("files")
    assignments = {}
    if not isinstance(editions, dict) or set(editions) != set(EDITION_SPECS):
        problems.append("清单 editions 必须记录 teaching、regression、textbook 三类课程")
    else:
        for edition, (entry_name, count) in EDITION_SPECS.items():
            entry = editions[edition]
            if not isinstance(entry, dict):
                problems.append(edition + " 的课程记录必须是对象")
                continue
            if entry.get("entry") != entry_name or type(entry.get("case_count")) is not int or entry["case_count"] != count:
                problems.append(edition + " 的 entry 或全局 case_count 无效")
            parts = entry.get("parts")
            if not isinstance(parts, list) or not parts or any(not _safe_html_filename(name) for name in parts):
                problems.append(edition + " 的 parts 必须为安全的同目录 HTML 文件名列表")
                continue
            if parts[0] != entry_name:
                problems.append(edition + " 的 parts 必须从原入口开始")
            for position, name in enumerate(parts, 1):
                if name in assignments:
                    problems.append(name + " 在清单中重复或跨课程分配")
                else:
                    assignments[name] = (edition, count, position, len(parts))
    if not isinstance(files, dict) or set(files) != set(assignments):
        problems.append("清单 files 必须与 editions 声明的全部分册一一对应")
    if isinstance(files, dict):
        local_counts = Counter()
        for name, record in files.items():
            if not _safe_html_filename(name):
                problems.append(str(name) + " 不是安全的同目录 ASCII HTML 文件名")
            if not isinstance(record, dict):
                problems.append(str(name) + " 的清单记录必须是对象")
                continue
            digest = record.get("sha256")
            if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
                problems.append(name + " 的 SHA-256 无效")
            size = record.get("bytes")
            if type(size) is not int or size <= 0:
                problems.append(name + " 的字节数必须为正整数")
            elif size >= MAX_FILE_BYTES:
                problems.append(name + " 的清单字节数为 " + str(size)
                                + "；单文件必须严格小于 10000000 字节，请拆分为多个严格小于10MB的文件")
            if name not in assignments:
                continue
            edition, count, position, part_count = assignments[name]
            if record.get("edition") != edition:
                problems.append(name + " 的 edition 与课程映射不一致")
            for field, expected in (("catalog_case_count", count), ("part_index", position), ("part_count", part_count)):
                if type(record.get(field)) is not int or record[field] != expected:
                    problems.append(name + " 的 " + field + " 与课程映射不一致")
            local_count = record.get("local_case_count")
            if type(local_count) is not int or not 0 < local_count <= count:
                problems.append(name + " 的 local_case_count 无效")
            else:
                local_counts[edition] += local_count
            if type(record.get("case_count")) is not int or record["case_count"] != local_count:
                problems.append(name + " 的 case_count 必须等于 local_case_count")
        for edition, (_, count) in EDITION_SPECS.items():
            if local_counts[edition] != count:
                problems.append(edition + " 的各册 local_case_count 合计必须为 " + str(count))
    if problems:
        errors[MANIFEST_NAME] = problems
        return None
    return manifest


def _commands(root, affected_files, records):
    affected_editions = {record["edition"] for record in records if record["file"] in affected_files}
    editions = [edition for _, edition, _ in BUILTIN_FILES if edition in affected_editions]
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


def _project_root(root):
    return SKILL_ROOT if root.resolve() == DEFAULT_ASSET_ROOT.resolve() else root


def _budget_failure_report(report, budget):
    updated = dict(report)
    updated["ready"], updated["status"] = False, "invalid"
    updated["project_size_budget"] = budget
    updated["errors"] = {**report["errors"], PROJECT_BUDGET_KEY: budget["errors"]}
    updated["invalid"] = list(dict.fromkeys([*report["invalid"], PROJECT_BUDGET_KEY]))
    updated["message"] = "项目体积未通过约束，请先优化HTML与重复资源，再交付或导出。"
    return updated


def _inspect_assets(asset_root=None, check_manifest=True):
    root = Path(asset_root).expanduser().absolute() if asset_root is not None else DEFAULT_ASSET_ROOT
    missing, errors, contents, courses, records = [], {}, {}, {}, {}
    budget = measure_project(_project_root(root))
    if not budget["ready"]:
        errors[PROJECT_BUDGET_KEY] = budget["errors"]
    manifest = _read_manifest(root, missing, errors) if check_manifest else None
    require_contract = (root.resolve() == DEFAULT_ASSET_ROOT.resolve()
                        or manifest is not None and manifest.get('construction_contract_version') == 1)

    def read_file(name, edition, count):
        if name in records:
            return records[name]
        path = root / name
        record = dict(file=name, path=str(path), edition=edition, status="missing", sha256=None,
                      bytes=None, case_count=None, local_case_count=None, catalog_case_count=None,
                      entry=EDITION_SPECS[edition][0], part_index=None, part_count=None,
                      model3d_count=0, compressed_case_count=0, decoded_document_bytes=0, source_group_count=0,
                      usage_example_count=0, source_groups={}, numbered_example_count=0,
                      supplemental_family_count=0, construction_contract_version=None,
                      projection_contract_count=0, constructed_point_count=0,
                      constrained_stroke_count=0, miter_transfer_count=0, errors=[])
        records[name] = record
        if path.is_symlink():
            record["errors"].append("内置分册不能使用符号链接；文件必须实际位于课程目录")
            return record
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            missing.append(name)
            return record
        except OSError as error:
            record["errors"].append("文件不可读取：" + str(error))
        else:
            contents[name] = raw
            record["bytes"] = len(raw)
            record["sha256"] = hashlib.sha256(raw).hexdigest()
            if len(raw) >= MAX_FILE_BYTES:
                record["errors"].append(name + " 实际为 " + str(len(raw))
                                        + " 字节；单文件必须严格小于 10,000,000 字节，请拆分为多个严格小于10MB的文件")
            else:
                courses[name] = _inspect_course(raw, record, count, require_contract=require_contract)
            if manifest is not None:
                expected = manifest["files"].get(name)
                if expected is None:
                    record["errors"].append("课程声明的分册未列入 manifest.json")
                else:
                    if record["sha256"] != expected["sha256"].lower():
                        record["errors"].append("SHA-256 与 manifest.json 不一致")
                    for field in ("bytes", "edition", "case_count", "local_case_count", "catalog_case_count", "part_index", "part_count"):
                        if record[field] != expected[field]:
                            record["errors"].append(field + " 与 manifest.json 不一致")
                    if isinstance(courses.get(name), dict) and _declared_files(courses[name]) != manifest["editions"][edition]["parts"]:
                        record["errors"].append("packaging.parts 与 manifest.json 的课程分册映射不一致")
        return record

    # Reserve the three entry names before following any declarative links. A
    # damaged course must not relabel another edition's healthy entry file.
    ownership = {name: edition for name, edition, _ in BUILTIN_FILES}
    if manifest is not None:
        ownership.update({name: value["edition"] for name, value in manifest["files"].items()})
    for name, edition, count in BUILTIN_FILES:
        read_file(name, edition, count)
    edition_records = {}
    ordered_names = []
    for entry, edition, count in BUILTIN_FILES:
        declared = _declared_files(courses.get(entry))
        listed = manifest["editions"][edition]["parts"] if manifest is not None else []
        primary = declared or listed or [entry]
        names = list(dict.fromkeys([entry, *primary, *listed]))
        edition_records[edition] = dict(entry=entry, case_count=count, parts=primary)
        for name in names:
            if name in ownership and ownership[name] != edition:
                records[entry]["errors"].append("分册 " + name + " 已属于 " + ownership[name] + "，不能跨课程引用")
                continue
            ownership[name] = edition
            read_file(name, edition, count)
            ordered_names.append(name)

    # All copies of a catalog describe the same ordered cases and assignments.
    # Prefer an already valid copy so a damaged entry does not falsely condemn
    # otherwise healthy siblings. Missing files are reported as missing only.
    for entry, edition, _ in BUILTIN_FILES:
        available = [name for name in ordered_names if records[name]["edition"] == edition
                     and isinstance(courses.get(name), dict) and isinstance(courses[name].get("cases"), list)]
        if not available:
            continue
        reference = next((name for name in available if not records[name]["errors"]), available[0])
        baseline = courses[reference]

        def catalog(course):
            return ({key: value for key, value in course.items() if key not in ("cases", "packaging")},
                    [{key: value for key, value in case.items() if key != "document"}
                     if isinstance(case, dict) else case for case in course["cases"]])

        def packaging(course):
            value = course.get("packaging")
            return ({key: item for key, item in value.items() if key not in ("current", "part_index")}
                    if isinstance(value, dict) else value)

        baseline_catalog, baseline_packaging = catalog(baseline), packaging(baseline)
        document_files = {}
        for name in available:
            course = courses[name]
            if catalog(course) != baseline_catalog:
                records[name]["errors"].append("完整案例目录、元数据或顺序与同课程其他分册不一致")
            if packaging(course) != baseline_packaging:
                records[name]["errors"].append("packaging 全局分册声明与同课程其他分册不一致")
            for case in course["cases"]:
                if isinstance(case, dict) and _nonempty_text(case.get("id")) and _nonempty_text(case.get("document")):
                    document_files.setdefault(case["id"], []).append(name)
        for case in baseline["cases"]:
            if not isinstance(case, dict) or not _nonempty_text(case.get("id")):
                continue
            owner = case.get("part_file")
            if not isinstance(owner, str) or owner not in available:
                # Missing/corrupt owners already have a precise file-level
                # result; absence must not turn every existing part invalid.
                continue
            locations = document_files.get(case["id"], [])
            if not locations:
                records[owner]["errors"].append("案例 " + case["id"] + " 缺少唯一的本册 document")
            elif len(locations) != 1:
                affected = [name for name in locations if name != owner] or [owner]
                for name in affected:
                    records[name]["errors"].append("案例 " + case["id"] + " 的 document 在分册间重复")

    files = [records[name] for name in ordered_names]
    for record in files:
        name = record["file"]
        if record["errors"]:
            record["errors"] = list(dict.fromkeys(record["errors"]))
            record["status"] = "invalid"
            errors[name] = record["errors"]
        elif name in contents:
            record["status"] = "ready" if manifest is not None or not check_manifest else "unverified"
    missing = list(dict.fromkeys(missing))
    status = "invalid" if errors else "missing" if missing else "ready"
    message = {
        "ready": "三类内置课程及所需 HTML 已完整，可直接打开；正常使用无需调用 AI、CAD 或联网。",
        "missing": "内置 HTML 资源不完整，是否先生成缺失的 HTML？",
        "invalid": "内置 HTML 或校验清单存在破损，是否先修复？",
    }[status]
    affected_files = set(missing) | set(errors)
    commands = _commands(root, affected_files, files)
    if not budget["ready"]:
        message = "项目体积未通过约束，请先优化HTML与重复资源；仅拆分文件不能减少项目总量。"
    elif status != "ready" and commands["generation_command"] is None:
        message = ("三类内置课程及全部分册均已存在且内容有效，缺少校验清单；请补齐校验清单后直接打开。"
                   if MANIFEST_NAME in missing else
                   "三类内置课程及全部分册均已存在且内容有效，但校验清单损坏，是否先修复校验清单？")
    report = dict(ready=status == "ready", status=status, asset_root=str(root), missing=missing,
                  invalid=list(errors), errors=errors, files=files, editions=edition_records, message=message,
                  max_file_bytes=MAX_FILE_BYTES, max_project_bytes=MAX_PROJECT_BYTES,
                  project_size_budget=budget,
                  manifest_path=str(root / MANIFEST_NAME), **commands)
    if manifest is not None:
        report["skill_version"] = manifest.get("skill_version", "")
    index = root / "index.html"
    if index.is_file():
        report["entry_path"] = str(index)
    return report, contents


def verify_builtin_assets(asset_root=None):
    """Return a read-only report with ready/status, missing/invalid and files.

    ``files`` lists physical parts with measured sha256, bytes, local case_count
    and global catalog_case_count (None when unavailable). ``editions`` records
    the three complete catalogs. ``invalid`` contains filenames; details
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


def copy_builtin_assets(out, edition="both", asset_root=None, project_root=None):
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
    destination = Path(out).expanduser().absolute()
    selected = [record["file"] for record in report["files"]
                if edition == "all" or edition == record["edition"]
                or edition == "both" and record["edition"] in ("teaching", "regression")]
    source_project = Path(report["project_size_budget"]["root"])
    budget_root = (Path(project_root).expanduser().absolute() if project_root is not None else
                   source_project if destination.is_relative_to(source_project) else destination)
    try:
        validate_planned_writes(budget_root, {(destination / name).relative_to(budget_root): contents[name] for name in selected})
    except SizeBudgetError as error:
        raise BuiltinAssetsError(_budget_failure_report(report, error.report)) from error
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
    """Explicit maintainer action after validating every declared static part."""
    report, _ = _inspect_assets(asset_root, check_manifest=False)
    if not report["ready"]:
        raise BuiltinAssetsError(report)
    contract_versions = {record['construction_contract_version'] for record in report['files']}
    if len(contract_versions) != 1:
        raise ValueError('不能混合发布带构造约束与旧版课程；全部课程必须采用同一 construction_contract_version')
    contract_version = contract_versions.pop()
    try:
        instructions = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        version = re.search(r"当前更新[：:]\s*`([^`]+)`", instructions)
    except OSError:
        version = None
    manifest = dict(schema_version=3 if contract_version == 1 else 2,
                    skill_version=version.group(1) if version else "unversioned",
                    generated_at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    max_file_bytes=MAX_FILE_BYTES, file_size_rule="bytes < 10000000",
                    max_project_bytes=MAX_PROJECT_BYTES, project_size_rule="total_bytes <= 30000000",
                    document_storage_rule="gzip-base64 or legacy UTF-8 HTML; decoded size and SHA-256 checked",
                    editions=report["editions"],
                    files={record["file"]: {key: record[key] for key in ("edition", "sha256", "bytes", "case_count",
                                                                        "local_case_count", "catalog_case_count",
                                                                        "part_index", "part_count")}
                           for record in report["files"]})
    if contract_version is not None:
        manifest['construction_contract_version'] = contract_version
    target = Path(report["manifest_path"])
    raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    project = Path(report["project_size_budget"]["root"])
    try:
        validate_planned_writes(project, {target.relative_to(project).as_posix(): raw})
    except SizeBudgetError as error:
        raise BuiltinAssetsError(_budget_failure_report(report, error.report)) from error
    temporary = _stage_bytes(target, raw)
    try:
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return verify_builtin_assets(asset_root)


def _print_status(report):
    print(report["message"])
    if report["ready"]:
        budget = report["project_size_budget"]
        print("项目体积：" + str(budget["total_bytes"]) + " 字节 / 30,000,000 字节；"
              + str(budget["file_count"]) + " 个文件，单文件均严格小于10MB。")
        if "entry_path" in report:
            print("打开入口：" + report["entry_path"])
        for record in report["files"]:
            if record["part_count"] == 1:
                print("打开完整课件：" + record["path"] + "（" + str(record["case_count"]) + " 个案例）")
            else:
                print("打开分册：" + record["path"] + "（本册 " + str(record["case_count"])
                      + " 个案例，完整目录 " + str(record["catalog_case_count"]) + " 个）")
        if any(record["part_count"] > 1 for record in report["files"]):
            print("请将同一课程的全部分册保留在同一目录；下拉列表可切换完整课程。")
        else:
            print("三个课程HTML均为完整课程，可分别独立打开。")
        return
    if report["missing"]:
        print("缺失文件：" + "、".join(report["missing"]))
    for name in report["invalid"]:
        print(("体积约束未通过：" if name == PROJECT_BUDGET_KEY else "损坏或校验失败：" + name + "；")
              + "；".join(report["errors"][name]))
    if not report["project_size_budget"]["ready"]:
        print("请先完成无损优化并重新检查总体积；更新校验清单不能绕过30MB约束。")
        return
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
                        help="both 复制教学与复杂模型；all 复制三类完整课程；textbook 复制68组教材例题")
    parser.add_argument("--asset-root", type=Path, help="指定内置资源目录；默认相对本脚本定位 assets/builtin")
    parser.add_argument("--project-root", type=Path, help="导出目标所属完整项目根目录；总量不得超过30MB")
    args = parser.parse_args(argv)
    try:
        if args.out is not None:
            paths = copy_builtin_assets(args.out, args.edition, args.asset_root, args.project_root)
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
