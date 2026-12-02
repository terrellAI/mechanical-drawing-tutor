#!/usr/bin/env python3
"""Package offline courses as complete-catalog HTML volumes below 10 MB.

Only the standard library is used. Repacking preserves every embedded lesson
document verbatim; it does not regenerate geometry, call AI, or use the network.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import tempfile


ROOT = Path(__file__).resolve().parent.parent
MAX_FILE_BYTES = 10_000_000  # Exclusive threshold: every file must be smaller.
TARGET_FILE_BYTES = 9_500_000
COURSE_ENTRIES = {
    "teaching": "projection_teaching_ch3_ch4.html",
    "regression": "projection_test_cases_20.html",
    "textbook": "projection_textbook_cases_ch3_ch4.html",
}
SAFE_HTML_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*\.html\Z")


def safe_html_name(name):
    return isinstance(name, str) and SAFE_HTML_NAME.fullmatch(name) is not None


def _safe_json(value):
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            .replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


class _CourseParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.capture = False
        self.blocks = []
        self.closed = 0

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.capture = dict(attrs).get("id") == "course-data"
            if self.capture:
                self.blocks.append([])

    def handle_endtag(self, tag):
        if tag == "script":
            if self.capture:
                self.closed += 1
            self.capture = False

    def handle_data(self, data):
        if self.capture:
            self.blocks[-1].append(data)


def read_course_payload(path):
    """Read one physical HTML file; remote catalog entries have no document."""
    parser = _CourseParser()
    parser.feed(Path(path).read_text(encoding="utf-8-sig"))
    parser.close()
    if len(parser.blocks) != 1 or parser.closed != 1:
        raise ValueError("Expected exactly one complete course-data block")
    value = json.loads("".join(parser.blocks[0]))
    if not isinstance(value, dict) or not isinstance(value.get("cases"), list):
        raise ValueError("Invalid course payload")
    return value


def _catalog(payload):
    return [{k: v for k, v in case.items() if k != "document"} for case in payload["cases"]]


def read_course_bundle(entry_path):
    """Reassemble local volumes, rejecting missing, duplicate or mismatched data."""
    entry_path = Path(entry_path)
    first = read_course_payload(entry_path)
    packaging = first.get("packaging")
    if packaging is None:
        _validate_complete_payload(first)
        return first
    if not isinstance(packaging, dict) or packaging.get("schema_version") != 1:
        raise ValueError("Unsupported course packaging")
    parts = packaging.get("parts")
    if (not isinstance(parts, list) or not parts
            or packaging.get("entry") != entry_path.name
            or packaging.get("current") != entry_path.name
            or packaging.get("part_index") != 1
            or packaging.get("part_count") != len(parts)
            or packaging.get("max_file_bytes") != MAX_FILE_BYTES):
        raise ValueError("Invalid course entry/volume mapping")
    names = [part.get("file") for part in parts if isinstance(part, dict)]
    if len(names) != len(parts) or any(not safe_html_name(name) for name in names) or len(set(names)) != len(names) or names[0] != entry_path.name:
        raise ValueError("Unsafe or duplicate course volume filename")
    ids = [case.get("id") for case in first["cases"]]
    expected_ids = []
    for part in parts:
        part_ids = part.get("case_ids")
        if (not isinstance(part_ids, list) or not part_ids
                or part.get("case_start") != len(expected_ids) + 1
                or part.get("case_end") != len(expected_ids) + len(part_ids)):
            raise ValueError("Invalid volume case range")
        expected_ids.extend(part_ids)
    if ids != expected_ids or len(set(ids)) != len(ids):
        raise ValueError("Course volumes must cover the ordered catalog exactly once")
    catalog = _catalog(first)
    records = {case["id"]: deepcopy(case) for case in catalog}
    documents = {}
    for index, part in enumerate(parts, 1):
        path = entry_path.parent / part["file"]
        current = first if index == 1 else read_course_payload(path)
        info = current.get("packaging", {})
        if (current.get("edition") != first.get("edition") or _catalog(current) != catalog
                or info.get("parts") != parts or info.get("entry") != entry_path.name
                or info.get("current") != part["file"] or info.get("part_index") != index
                or info.get("part_count") != len(parts) or info.get("schema_version") != 1
                or info.get("max_file_bytes") != MAX_FILE_BYTES):
            raise ValueError("Mismatched volume catalog: " + part["file"])
        local_ids = set(part["case_ids"])
        for case in current["cases"]:
            local = case["id"] in local_ids
            owner = next(owner["file"] for owner in parts if case["id"] in owner["case_ids"])
            if case.get("part_file") != owner:
                raise ValueError("Mismatched case owner: " + case["id"])
            if local:
                document = case.get("document")
                if not isinstance(document, str) or not document.strip():
                    raise ValueError("Missing local lesson: " + case["id"])
                if case["id"] in documents:
                    raise ValueError("Duplicate local lesson: " + case["id"])
                documents[case["id"]] = document
            elif "document" in case:
                raise ValueError("Remote case must not duplicate its lesson: " + case["id"])
    assembled = {k: deepcopy(v) for k, v in first.items() if k not in ("cases", "packaging")}
    assembled["cases"] = []
    for case_id in ids:
        case = records[case_id]
        case.pop("part_file", None)
        case["document"] = documents[case_id]
        assembled["cases"].append(case)
    _validate_complete_payload(assembled)
    return assembled


def _validate_complete_payload(payload):
    cases = payload.get("cases") if isinstance(payload, dict) else None
    if not isinstance(cases, list) or not cases:
        raise ValueError("A course must contain at least one complete case")
    ids = set()
    for case in cases:
        if not isinstance(case, dict) or not isinstance(case.get("id"), str) or not case["id"] or case["id"] in ids:
            raise ValueError("Course IDs must be unique nonempty strings")
        if not isinstance(case.get("document"), str) or not case["document"].strip():
            raise ValueError("Missing embedded lesson: " + case["id"])
        ids.add(case["id"])


def _part_name(entry_name, index):
    return entry_name if index == 1 else Path(entry_name).stem + f"_part_{index:02d}.html"


def _semantic_key(case, edition):
    if edition == "regression":
        return case.get("source_group") or "复杂模型"
    if edition == "textbook":
        for chapter in (3, 4):
            if (case["id"].startswith(f"ch{chapter}")
                    or str(case.get("section", "")).startswith(f"第{chapter}章")
                    or str(case.get("example_number", "")).startswith(f"{chapter}-")):
                return f"第{chapter}章"
    return "基本投影原理" if edition == "teaching" else "案例"


def _parts_for(chunks, entry_name, edition):
    parts, offset = [], 0
    for index, chunk in enumerate(chunks, 1):
        keys = list(dict.fromkeys(_semantic_key(case, edition) for case in chunk))
        label = keys[0] if len(keys) == 1 else "课程案例"
        parts.append(dict(file=_part_name(entry_name, index), title=label,
                          case_ids=[case["id"] for case in chunk],
                          case_start=offset + 1, case_end=offset + len(chunk)))
        offset += len(chunk)
    return parts


def _volume_payload(payload, parts, index, include_documents=True):
    current = parts[index]
    owners = {case_id: part["file"] for part in parts for case_id in part["case_ids"]}
    result = {k: v for k, v in payload.items() if k not in ("cases", "packaging")}
    result["packaging"] = dict(schema_version=1, entry=parts[0]["file"], current=current["file"],
                               part_index=index + 1, part_count=len(parts), max_file_bytes=MAX_FILE_BYTES,
                               parts=parts)
    result["cases"] = []
    for source in payload["cases"]:
        case = {k: v for k, v in source.items() if k not in ("document", "part_file")}
        case["part_file"] = owners[case["id"]]
        if include_documents and case["part_file"] == current["file"]:
            case["document"] = source["document"]
        result["cases"].append(case)
    return result


def render_course_volumes(payload, entry_name, template=None, target_bytes=TARGET_FILE_BYTES):
    """Return (filename, bytes) pairs, checking every byte limit before writing.

    Natural chapter/source boundaries are retained when a course needs multiple
    volumes. Each volume keeps the full catalog; only its local documents are
    embedded. Conservative catalog overhead leaves room for routing metadata.
    """
    _validate_complete_payload(payload)
    if not safe_html_name(entry_name):
        raise ValueError("The course entry must use a plain ASCII HTML filename")
    if type(target_bytes) is not int or not 1 <= target_bytes < MAX_FILE_BYTES:
        raise ValueError("target_bytes must be smaller than 10,000,000 bytes")
    if template is None:
        template = (ROOT / "assets" / "projection-course.html").read_text(encoding="utf-8")
    if template.count("__COURSE_DATA__") != 1:
        raise ValueError("The course template must contain exactly one data marker")
    render = lambda value: template.replace("__COURSE_DATA__", _safe_json(value)).encode("utf-8")
    cases, edition = payload["cases"], payload.get("edition", "teaching")
    one_part = _parts_for([cases], entry_name, edition)
    whole = render(_volume_payload(payload, one_part, 0))
    if len(whole) <= target_bytes:
        return [(entry_name, whole)]
    # A singleton mapping is larger than any contiguous grouping's routing
    # table, so using it as overhead makes the initial packing conservative.
    singleton_parts = _parts_for([[case] for case in cases], entry_name, edition)
    overhead = len(render(_volume_payload(payload, singleton_parts, 0, include_documents=False)))
    budget = target_bytes - overhead
    chunks, chunk, weight, previous_key = [], [], 0, None
    for case in cases:
        key = _semantic_key(case, edition)
        document_weight = len(_safe_json({"document": case["document"]}).encode("utf-8")) - 1
        if chunk and (key != previous_key or weight + document_weight > budget):
            chunks.append(chunk)
            chunk, weight = [], 0
        chunk.append(case)
        weight += document_weight
        previous_key = key
    if chunk:
        chunks.append(chunk)
    parts = _parts_for(chunks, entry_name, edition)
    outputs = [(part["file"], render(_volume_payload(payload, parts, index)))
               for index, part in enumerate(parts)]
    for name, raw in outputs:
        if len(raw) >= MAX_FILE_BYTES:
            raise ValueError(f"文件 {name} 为 {len(raw):,} 字节，达到或超过10,000,000字节（10MB）。"
                             "请按章节或完整案例拆分为多个严格小于10MB的文件；单个案例超限时请拆分教学阶段。")
    return outputs


def _owned_volume(path, entry_name, edition):
    try:
        payload = read_course_payload(path)
        packaging = payload.get("packaging", {})
        return (isinstance(packaging, dict) and packaging.get("schema_version") == 1
                and packaging.get("entry") == entry_name and packaging.get("current") == path.name
                and payload.get("edition") == edition)
    except (OSError, UnicodeError, ValueError, TypeError):
        return False


def write_course_bundle(payload, entry_path, template=None, target_bytes=TARGET_FILE_BYTES):
    """Atomically replace each validated volume; no oversized file is written."""
    entry_path = Path(entry_path)
    outputs = render_course_volumes(payload, entry_path.name, template, target_bytes)
    edition = payload.get("edition", "teaching")
    # A newly required sibling filename may already hold an unrelated user
    # document. Ownership is checked in that file, not just in the old catalog.
    for name, _ in outputs:
        target = entry_path.parent / name
        if target.is_dir():
            raise IsADirectoryError(str(target))
        if name != entry_path.name and target.exists() and not _owned_volume(target, entry_path.name, edition):
            raise FileExistsError("Refusing to overwrite a file not owned by this course: " + str(target))
    old_parts = set()
    if entry_path.is_file():
        try:
            old = read_course_payload(entry_path).get("packaging", {})
            if old.get("entry") == entry_path.name:
                old_parts = {p["file"] for p in old.get("parts", [])
                             if isinstance(p, dict) and safe_html_name(p.get("file"))
                             and (p["file"] == entry_path.name or re.fullmatch(
                                 re.escape(entry_path.stem) + r"_part_[0-9]{2,}\.html", p["file"]))}
        except (OSError, UnicodeError, ValueError, TypeError):
            pass
    entry_path.parent.mkdir(parents=True, exist_ok=True)
    staged = []
    try:
        for name, raw in outputs:
            with tempfile.NamedTemporaryFile(prefix=".course-", suffix=".tmp", dir=entry_path.parent, delete=False) as handle:
                staged.append((Path(handle.name), entry_path.parent / name))
                handle.write(raw)
        # Publish sibling volumes first, then the entry that points to them.
        for temporary, target in staged[1:] + staged[:1]:
            temporary.replace(target)
        for name in old_parts - {name for name, _ in outputs}:
            stale = entry_path.parent / name
            if _owned_volume(stale, entry_path.name, edition):
                stale.unlink(missing_ok=True)
    finally:
        for temporary, _ in staged:
            temporary.unlink(missing_ok=True)
    return [entry_path.parent / name for name, _ in outputs]


def validation_report(entry_paths):
    report = dict(status="passed", max_file_bytes=MAX_FILE_BYTES, file_size_rule="bytes < 10000000",
                  source_printed_pages=[67, 175],
                  coordinate_convention="existing skill: x right, y back, z up", outputs=[], courses=[])
    for entry in map(Path, entry_paths):
        assembled = read_course_bundle(entry)
        first = read_course_payload(entry)
        parts = first.get("packaging", {}).get("parts", [{"file": entry.name}])
        report["courses"].append(dict(edition=assembled["edition"], entry=entry.name,
                                      case_count=len(assembled["cases"]), part_count=len(parts),
                                      check_count=sum(len(c.get("checks", [])) for c in assembled["cases"])))
        for part in parts:
            path = entry.parent / part["file"]
            raw = path.read_bytes()
            data = read_course_payload(path)
            local = [case for case in data["cases"] if "document" in case]
            checks = [check for case in local for check in case.get("checks", [])]
            if len(raw) >= MAX_FILE_BYTES or any(check.get("passed") is not True for check in checks):
                raise ValueError("Course validation failed: " + path.name)
            report["outputs"].append(dict(file=path.name, edition=assembled["edition"], bytes=len(raw),
                                          sha256=hashlib.sha256(raw).hexdigest(), case_count=len(local),
                                          catalog_case_count=len(data["cases"]), check_count=len(checks),
                                          all_checks_passed=True))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "assets" / "builtin", help="Folder containing course entry files")
    parser.add_argument("--out", type=Path, required=True, help="Destination folder, possibly the same as --source")
    parser.add_argument("--edition", choices=("both", "all", *COURSE_ENTRIES), default="all")
    args = parser.parse_args(argv)
    selected = [edition for edition in COURSE_ENTRIES if args.edition == "all" or args.edition == edition
                or args.edition == "both" and edition in ("teaching", "regression")]
    # Read/validate all selected inputs and check sizes before replacing any.
    payloads = [(COURSE_ENTRIES[edition], read_course_bundle(args.source / COURSE_ENTRIES[edition])) for edition in selected]
    for name, payload in payloads:
        render_course_volumes(payload, name)
    entries = []
    for name, payload in payloads:
        entry = args.out / name
        write_course_bundle(payload, entry)
        entries.append(entry)
    report = validation_report(entries)
    report_path = args.out / "projection_validation.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
