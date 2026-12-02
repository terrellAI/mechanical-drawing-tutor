"""Public behavior of the installed, standard-library-only HTML bundle helper."""
import base64
import gzip
import hashlib
import importlib.util
import json
from copy import deepcopy
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


SCRIPT = Path(__file__).resolve().with_name("builtin_projection.py")
TEACHING = "projection_teaching_ch3_ch4.html"
REGRESSION = "projection_test_cases_20.html"
TEXTBOOK = "projection_textbook_cases_ch3_ch4.html"
ALL_FILES = (TEACHING, REGRESSION, TEXTBOOK)
REGRESSION_2 = "projection_test_cases_20_part_02.html"
TEXTBOOK_2 = "projection_textbook_cases_ch3_ch4_part_02.html"
TEXTBOOK_3 = "projection_textbook_cases_ch3_ch4_part_03.html"
SPLIT_FILES = (TEACHING, REGRESSION, REGRESSION_2, TEXTBOOK, TEXTBOOK_2, TEXTBOOK_3)
TEXTBOOK_NUMBERS = [f"3-{n}" for n in range(1, 24)] + [f"4-{n}" for n in range(1, 18)]


def embedded_document(element_id, payload):
    data = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    return '<!doctype html><script type="application/json" id="' + element_id + '">' + data + "</script>\r\n"


def course_fixture(edition):
    count = {"teaching": 36, "regression": 20, "textbook": 68}[edition]
    cases = []
    for index in range(count):
        model = {"version": 2, "kind": "primitives", "points": [{"id": "P", "at": [0, 0, 0]}], "lines": [], "faces": []}
        if edition == "regression" or (edition == "textbook" and 23 <= index < 40):
            model = {"version": 1, "positions": [0, 0, 0, 1, 0, 0, 0, 1, 0]}
        case = {"id": edition + "-" + str(index), "title": "案例 " + str(index),
                "document": embedded_document("lesson-data", {"version": 1, "model3d": model})}
        if edition == "regression":
            case["source_group"] = "教材复杂模型 · 12例" if index < 12 else "Skill复杂模型 · 8例"
            case["usage_examples"] = [{"label": "用法 " + str(n), "prompt": "用案例 " + str(index) + " 做练习 " + str(n)} for n in range(6)]
        if edition == "textbook":
            case.update(example_number=TEXTBOOK_NUMBERS[index] if index < 40 else None,
                        source_pages=[74+index], source_figures=["3-15" if index < 23 else "4-1"],
                        known=["已知两幅投影"], solution_steps=["作同一点的对应投影"], answer_summary="已求解")
        cases.append(case)
    course = {"edition": edition, "cases": cases}
    if edition == "textbook":
        course["coverage"] = {"numbered_examples": 40, "supplemental_families": 28,
                              "chapter3_numbers": TEXTBOOK_NUMBERS[:23], "chapter4_numbers": TEXTBOOK_NUMBERS[23:]}
    return course


def fixture_payload(path):
    text = path.read_text(encoding="utf-8")
    return json.loads(re.search(r'id="course-data">(.*?)</script>', text, re.S)[1])


def compressed_fixture(payload):
    payload = deepcopy(payload)
    for case in payload["cases"]:
        raw = case["document"].encode("utf-8")
        case.update(document=base64.b64encode(gzip.compress(raw, mtime=0)).decode("ascii"),
                    document_encoding="gzip-base64", document_bytes=len(raw),
                    document_sha256=hashlib.sha256(raw).hexdigest())
    return payload


def split_fixture(entry, payload, sizes):
    parts, start = [], 0
    for index, size in enumerate(sizes, 1):
        filename = entry if index == 1 else entry[:-5] + f"_part_{index:02d}.html"
        parts.append(dict(file=filename, title="分册 " + str(index),
                          case_ids=[case["id"] for case in payload["cases"][start:start+size]],
                          case_start=start+1, case_end=start+size))
        start += size
    assert start == len(payload["cases"])
    assigned = {case_id: part["file"] for part in parts for case_id in part["case_ids"]}
    output = {}
    for index, part in enumerate(parts, 1):
        course = deepcopy(payload)
        course["packaging"] = dict(schema_version=1, entry=entry, current=part["file"],
                                   part_index=index, part_count=len(parts), max_file_bytes=10_000_000,
                                   parts=deepcopy(parts))
        for case in course["cases"]:
            case["part_file"] = assigned[case["id"]]
            if case["part_file"] != part["file"]:
                case.pop("document", None)
        output[part["file"]] = course
    return output


def write_bundle(root, payloads=None, part_sizes=None):
    root.mkdir(parents=True, exist_ok=True)
    payloads = {TEACHING: course_fixture("teaching"), REGRESSION: course_fixture("regression"),
                TEXTBOOK: course_fixture("textbook"), **(payloads or {})}
    for name, payload in payloads.items():
        sizes = (part_sizes or {}).get(payload["edition"], [len(payload["cases"])])
        for filename, part in split_fixture(name, payload, sizes).items():
            (root / filename).write_bytes(embedded_document("course-data", part).encode("utf-8"))
    write_fixture_manifest(root)


def write_fixture_manifest(root):
    files, editions = {}, {}
    for name, edition, count in ((TEACHING, "teaching", 36), (REGRESSION, "regression", 20), (TEXTBOOK, "textbook", 68)):
        parts = fixture_payload(root / name)["packaging"]["parts"]
        editions[edition] = dict(entry=name, case_count=count, parts=[part["file"] for part in parts])
        for index, part in enumerate(parts, 1):
            data = (root / part["file"]).read_bytes()
            local_count = len(part["case_ids"])
            files[part["file"]] = dict(edition=edition, sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
                                      case_count=local_count, local_case_count=local_count, catalog_case_count=count,
                                      part_index=index, part_count=len(parts))
    manifest = {"schema_version": 2, "skill_version": "fixture", "max_file_bytes": 10_000_000,
                "max_project_bytes": 30_000_000,
                "editions": editions, "files": files}
    (root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")


class BuiltinProjectionTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(SCRIPT.is_file(), "The standard-library built-in HTML helper is not implemented")
        spec = importlib.util.spec_from_file_location("builtin_projection_under_test", SCRIPT)
        self.api = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.api)
        self.temp = tempfile.TemporaryDirectory(prefix="builtin-projection-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.assets = self.root / "assets"

    def cli(self, *arguments):
        return subprocess.run([sys.executable, "-S", str(SCRIPT), "--asset-root", str(self.assets), *arguments],
                              cwd=self.root, capture_output=True, text=True, encoding="utf-8", timeout=30)

    def test_missing_bundle_reports_each_file_without_creating_anything(self):
        report = self.api.verify_builtin_assets(self.assets)
        self.assertFalse(report["ready"])
        self.assertEqual(report["status"], "missing")
        self.assertEqual(set(report["missing"]), {*ALL_FILES, "manifest.json"})
        self.assertEqual(report["invalid"], [])
        self.assertEqual({f["file"] for f in report["files"]}, set(ALL_FILES))
        self.assertFalse(self.assets.exists())

    def test_valid_manifest_and_embedded_courses_are_measured(self):
        write_bundle(self.assets)
        report = self.api.verify_builtin_assets(self.assets)
        self.assertTrue(report["ready"], report)
        self.assertEqual(report["status"], "ready")
        files = {f["file"]: f for f in report["files"]}
        self.assertEqual(files[TEACHING]["case_count"], 36)
        self.assertEqual(files[REGRESSION]["case_count"], 20)
        self.assertEqual(files[REGRESSION]["usage_example_count"], 120)
        self.assertEqual(files[REGRESSION]["source_group_count"], 20)
        self.assertEqual(files[REGRESSION]["model3d_count"], 20)
        self.assertEqual(files[TEXTBOOK]["case_count"], 68)
        self.assertEqual(files[TEXTBOOK]["model3d_count"], 68)
        self.assertEqual(files[TEXTBOOK]["numbered_example_count"], 40)
        self.assertEqual(files[TEXTBOOK]["supplemental_family_count"], 28)
        for name in ALL_FILES:
            raw = (self.assets / name).read_bytes()
            self.assertEqual(files[name]["sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(files[name]["bytes"], len(raw))

    def test_copy_preserves_exact_bytes_including_crlf(self):
        write_bundle(self.assets)
        out = self.root / "copies"
        paths = self.api.copy_builtin_assets(out, asset_root=self.assets)
        self.assertEqual([Path(p).name for p in paths], [TEACHING, REGRESSION])
        for path in paths:
            self.assertEqual(Path(path).read_bytes(), (self.assets / Path(path).name).read_bytes())
        self.assertEqual({p.name for p in out.iterdir()}, {TEACHING, REGRESSION})

    def test_copy_one_edition_keeps_other_destination_untouched(self):
        write_bundle(self.assets)
        out = self.root / "copies"
        out.mkdir()
        (out / REGRESSION).write_bytes(b"keep existing regression")
        paths = self.api.copy_builtin_assets(out, edition="teaching", asset_root=self.assets)
        self.assertEqual([Path(p).name for p in paths], [TEACHING])
        self.assertEqual((out / REGRESSION).read_bytes(), b"keep existing regression")

    def test_textbook_and_all_editions_copy_exact_selected_originals(self):
        write_bundle(self.assets)
        for edition, selected in (("textbook", [TEXTBOOK]), ("all", list(ALL_FILES))):
            with self.subTest(edition=edition):
                out = self.root / ("copy-" + edition)
                paths = self.api.copy_builtin_assets(out, edition=edition, asset_root=self.assets)
                self.assertEqual([Path(p).name for p in paths], selected)
                self.assertEqual({p.name for p in out.iterdir()}, set(selected))
                for name in selected:
                    self.assertEqual((out / name).read_bytes(), (self.assets / name).read_bytes())

    def test_both_retains_two_file_contract_and_does_not_overwrite_textbook(self):
        write_bundle(self.assets)
        out = self.root / "legacy-both"
        out.mkdir()
        (out / TEXTBOOK).write_bytes(b"existing independent textbook copy")
        paths = self.api.copy_builtin_assets(out, edition="both", asset_root=self.assets)
        self.assertEqual([Path(p).name for p in paths], [TEACHING, REGRESSION])
        self.assertEqual((out / TEXTBOOK).read_bytes(), b"existing independent textbook copy")

    def test_missing_unselected_edition_prevents_all_destination_writes(self):
        write_bundle(self.assets)
        (self.assets / REGRESSION).unlink()
        out = self.root / "copies"
        out.mkdir()
        (out / TEACHING).write_bytes(b"do not overwrite")
        with self.assertRaises(self.api.BuiltinAssetsError) as caught:
            self.api.copy_builtin_assets(out, edition="teaching", asset_root=self.assets)
        self.assertEqual(caught.exception.report["status"], "missing")
        self.assertEqual((out / TEACHING).read_bytes(), b"do not overwrite")
        self.assertEqual([p.name for p in out.iterdir()], [TEACHING])

    def test_hash_damage_is_not_silently_accepted_or_manifest_rewritten(self):
        write_bundle(self.assets)
        manifest_before = (self.assets / "manifest.json").read_bytes()
        (self.assets / REGRESSION).write_bytes((self.assets / REGRESSION).read_bytes() + b" ")
        report = self.api.verify_builtin_assets(self.assets)
        self.assertEqual(report["status"], "invalid")
        self.assertIn(REGRESSION, report["invalid"])
        self.assertEqual((self.assets / "manifest.json").read_bytes(), manifest_before)
        out = self.root / "copies"
        out.mkdir()
        for name in (TEACHING, REGRESSION):
            (out / name).write_bytes(b"keep " + name.encode())
        with self.assertRaises(self.api.BuiltinAssetsError):
            self.api.copy_builtin_assets(out, asset_root=self.assets)
        for name in (TEACHING, REGRESSION):
            self.assertEqual((out / name).read_bytes(), b"keep " + name.encode())

    def test_matching_hash_does_not_hide_wrong_course_counts(self):
        for name, edition in ((TEACHING, "teaching"), (REGRESSION, "regression"), (TEXTBOOK, "textbook")):
            with self.subTest(name=name):
                payloads = {TEACHING: course_fixture("teaching"), REGRESSION: course_fixture("regression"), TEXTBOOK: course_fixture("textbook")}
                payloads[name]["cases"].pop()
                write_bundle(self.assets, payloads)
                report = self.api.verify_builtin_assets(self.assets)
                self.assertFalse(report["ready"])
                self.assertIn(name, report["invalid"])

    def test_complex_cases_require_each_source_group_usage_set_and_real_model_payload(self):
        for damage in ("source", "usage", "model", "duplicate"):
            with self.subTest(damage=damage):
                payloads = {TEACHING: course_fixture("teaching"), REGRESSION: course_fixture("regression")}
                case = payloads[REGRESSION]["cases"][-1]
                if damage == "source":
                    case.pop("source_group")
                elif damage == "usage":
                    case["usage_examples"].pop()
                elif damage == "model":
                    case["document"] = embedded_document("lesson-data", {"version": 1, "model3d": {}})
                else:
                    case["id"] = payloads[REGRESSION]["cases"][0]["id"]
                write_bundle(self.assets, payloads)
                report = self.api.verify_builtin_assets(self.assets)
                self.assertIn(REGRESSION, report["invalid"])

    def test_textbook_requires_complete_numbered_coverage_and_source_traceability(self):
        for damage in ("missing-number", "duplicate-number", "unknown-number", "source-pages", "source-figures", "coverage", "model"):
            with self.subTest(damage=damage):
                payload = course_fixture("textbook")
                case = payload["cases"][0]
                if damage == "missing-number":
                    case["example_number"] = None
                elif damage == "duplicate-number":
                    case["example_number"] = payload["cases"][1]["example_number"]
                elif damage == "unknown-number":
                    case["example_number"] = "3-99"
                elif damage == "source-pages":
                    case["source_pages"] = []
                elif damage == "source-figures":
                    case["source_figures"] = []
                elif damage == "coverage":
                    payload["coverage"]["numbered_examples"] = 39
                else:
                    case["document"] = embedded_document("lesson-data", {"model3d": {"version": 2, "kind": "primitives", "points": [], "lines": [], "faces": []}})
                write_bundle(self.assets, {TEXTBOOK: payload})
                report = self.api.verify_builtin_assets(self.assets)
                self.assertIn(TEXTBOOK, report["invalid"])

    def test_duplicate_course_data_block_is_rejected_with_matching_hash(self):
        write_bundle(self.assets)
        path = self.assets / TEACHING
        path.write_bytes(path.read_bytes() + embedded_document("course-data", course_fixture("teaching")).encode())
        write_fixture_manifest(self.assets)
        self.assertIn(TEACHING, self.api.verify_builtin_assets(self.assets)["invalid"])

    def test_manifest_schema_and_fixed_file_names_are_enforced(self):
        for damage in ("json", "schema", "files"):
            with self.subTest(damage=damage):
                write_bundle(self.assets)
                path = self.assets / "manifest.json"
                manifest = json.loads(path.read_text())
                if damage == "json":
                    path.write_text("{broken", encoding="utf-8")
                elif damage == "schema":
                    manifest["schema_version"] = 999
                    path.write_text(json.dumps(manifest), encoding="utf-8")
                else:
                    manifest["files"]["../unexpected.html"] = manifest["files"].pop(TEACHING)
                    path.write_text(json.dumps(manifest), encoding="utf-8")
                report = self.api.verify_builtin_assets(self.assets)
                self.assertEqual(report["status"], "invalid")
                self.assertIn("manifest.json", report["invalid"])

    def test_explicit_refresh_records_current_valid_bytes(self):
        write_bundle(self.assets)
        path = self.assets / TEACHING
        path.write_bytes(path.read_bytes() + b"\n")
        self.assertFalse(self.api.verify_builtin_assets(self.assets)["ready"])
        result = self.cli("--refresh-manifest")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue(self.api.verify_builtin_assets(self.assets)["ready"])
        manifest = json.loads((self.assets / "manifest.json").read_text())
        self.assertEqual(manifest["files"][TEACHING]["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertTrue(manifest["skill_version"])
        self.assertIn("generated_at_utc", manifest)

    def test_refresh_rejects_broken_course_without_overwriting_manifest(self):
        write_bundle(self.assets)
        before = (self.assets / "manifest.json").read_bytes()
        (self.assets / TEACHING).write_bytes(b"broken course")
        result = self.cli("--refresh-manifest")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("Traceback", result.stdout + result.stderr)
        self.assertEqual((self.assets / "manifest.json").read_bytes(), before)

    def test_python_without_site_packages_can_copy_from_an_unrelated_directory(self):
        write_bundle(self.assets)
        result = self.cli("--status")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("直接打开", result.stdout)
        self.assertNotIn("是否先生成", result.stdout)
        out = self.root / "isolated-copies"
        copied = self.cli("--out", str(out), "--edition", "regression")
        self.assertEqual(copied.returncode, 0, copied.stdout + copied.stderr)
        self.assertEqual((out / REGRESSION).read_bytes(), (self.assets / REGRESSION).read_bytes())
        self.assertFalse((out / TEACHING).exists())

    def test_missing_status_prompts_generation_but_never_generates(self):
        result = self.cli("--status")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("是否先生成", result.stdout)
        self.assertIn(TEACHING, result.stdout)
        self.assertIn(REGRESSION, result.stdout)
        self.assertIn(TEXTBOOK, result.stdout)
        self.assertIn("--edition all", result.stdout)
        self.assertIn("projection_teaching.py", result.stdout)
        self.assertNotIn("Traceback", result.stdout + result.stderr)
        self.assertFalse(self.assets.exists())

    def test_single_missing_html_generation_command_targets_only_that_edition(self):
        for missing_name, missing_edition, retained_name in ((TEACHING, "teaching", REGRESSION),
                                                             (REGRESSION, "regression", TEACHING),
                                                             (TEXTBOOK, "textbook", TEACHING)):
            with self.subTest(edition=missing_edition):
                write_bundle(self.assets)
                retained_before = (self.assets / retained_name).read_bytes()
                (self.assets / missing_name).unlink()
                result = self.cli("--status")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("--edition " + missing_edition, result.stdout)
                self.assertNotIn("--edition both", result.stdout)
                self.assertFalse((self.assets / missing_name).exists())
                self.assertEqual((self.assets / retained_name).read_bytes(), retained_before)

    def test_mixed_missing_generation_commands_do_not_select_an_undamaged_edition(self):
        write_bundle(self.assets)
        (self.assets / TEACHING).unlink()
        (self.assets / TEXTBOOK).unlink()
        report = self.api.verify_builtin_assets(self.assets)
        commands = report["generation_commands"]
        self.assertEqual(len(commands), 2)
        self.assertTrue(any("--edition teaching" in command for command in commands))
        self.assertTrue(any("--edition textbook" in command for command in commands))
        self.assertTrue(all("--edition all" not in command and "--edition both" not in command for command in commands))

    def test_new_cli_editions_work_without_site_packages(self):
        write_bundle(self.assets)
        for edition, expected in (("textbook", {TEXTBOOK}), ("all", set(ALL_FILES))):
            with self.subTest(edition=edition):
                out = self.root / ("cli-" + edition)
                result = self.cli("--out", str(out), "--edition", edition)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual({p.name for p in out.iterdir()}, expected)

    def test_missing_manifest_alone_requests_recording_instead_of_html_generation(self):
        write_bundle(self.assets)
        before = {name: (self.assets / name).read_bytes() for name in (TEACHING, REGRESSION)}
        (self.assets / "manifest.json").unlink()
        result = self.cli("--status")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("补齐校验清单", result.stdout)
        self.assertIn("--refresh-manifest", result.stdout)
        self.assertNotIn("是否先生成", result.stdout)
        self.assertNotIn("projection_teaching.py", result.stdout)
        self.assertFalse((self.assets / "manifest.json").exists())
        for name, raw in before.items():
            self.assertEqual((self.assets / name).read_bytes(), raw)

    def test_invalid_status_prompts_repair_and_cli_failure_does_not_create_output(self):
        write_bundle(self.assets)
        (self.assets / REGRESSION).write_bytes(b"broken")
        status = self.cli("--status")
        self.assertNotEqual(status.returncode, 0)
        self.assertIn("修复", status.stdout)
        verified = self.cli("--verify")
        self.assertNotEqual(verified.returncode, 0)
        self.assertEqual(json.loads(verified.stdout)["status"], "invalid")
        out = self.root / "must-not-exist"
        copied = self.cli("--out", str(out))
        self.assertNotEqual(copied.returncode, 0)
        self.assertNotIn("Traceback", copied.stdout + copied.stderr)
        self.assertFalse(out.exists())

    def write_split_bundle(self):
        write_bundle(self.assets, part_sizes={"regression": [12, 8], "textbook": [39, 14, 15]})

    def rewrite_part(self, name, payload, update_hash=True):
        path = self.assets / name
        path.write_bytes(embedded_document("course-data", payload).encode("utf-8"))
        if update_hash:
            manifest_path = self.assets / "manifest.json"
            manifest = json.loads(manifest_path.read_text())
            raw = path.read_bytes()
            manifest["files"][name].update(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    def test_split_bundle_reports_physical_cases_and_preserves_global_catalogs(self):
        self.write_split_bundle()
        report = self.api.verify_builtin_assets(self.assets)
        self.assertTrue(report["ready"], report)
        self.assertEqual([record["file"] for record in report["files"]], list(SPLIT_FILES))
        self.assertEqual([record["case_count"] for record in report["files"]], [36, 12, 8, 39, 14, 15])
        self.assertEqual([record["catalog_case_count"] for record in report["files"]], [36, 20, 20, 68, 68, 68])
        self.assertEqual([record["model3d_count"] for record in report["files"]], [36, 12, 8, 39, 14, 15])
        self.assertEqual(report["editions"]["regression"]["case_count"], 20)
        self.assertEqual(report["editions"]["textbook"]["parts"], [TEXTBOOK, TEXTBOOK_2, TEXTBOOK_3])

    def test_split_copy_includes_every_selected_part_and_exact_bytes(self):
        self.write_split_bundle()
        selections = (("both", SPLIT_FILES[:3]), ("textbook", SPLIT_FILES[3:]), ("all", SPLIT_FILES))
        for edition, expected in selections:
            with self.subTest(edition=edition):
                out = self.root / ("split-copy-" + edition)
                paths = self.api.copy_builtin_assets(out, edition=edition, asset_root=self.assets)
                self.assertEqual([Path(path).name for path in paths], list(expected))
                self.assertEqual({path.name for path in out.iterdir()}, set(expected))
                for path in paths:
                    self.assertEqual(Path(path).read_bytes(), (self.assets / Path(path).name).read_bytes())

    def test_declared_partition_counts_are_not_hardcoded(self):
        write_bundle(self.assets, part_sizes={"teaching": [18, 18], "regression": [7, 7, 6], "textbook": [34, 34]})
        report = self.api.verify_builtin_assets(self.assets)
        self.assertTrue(report["ready"], report)
        self.assertEqual([record["case_count"] for record in report["files"]], [18, 18, 7, 7, 6, 34, 34])
        paths = self.api.copy_builtin_assets(self.root / "dynamic-parts", edition="all", asset_root=self.assets)
        self.assertEqual(len(paths), 7)

    def test_missing_part_is_named_without_marking_present_parts_invalid(self):
        self.write_split_bundle()
        (self.assets / TEXTBOOK_2).unlink()
        manifest_before = (self.assets / "manifest.json").read_bytes()
        report = self.api.verify_builtin_assets(self.assets)
        self.assertEqual(report["status"], "missing", report)
        self.assertEqual(report["missing"], [TEXTBOOK_2])
        self.assertEqual(report["invalid"], [])
        self.assertEqual([f["file"] for f in report["files"] if f["status"] == "missing"], [TEXTBOOK_2])
        self.assertEqual(len(report["generation_commands"]), 1)
        self.assertIn("--edition textbook", report["generation_command"])
        with self.assertRaises(self.api.BuiltinAssetsError):
            self.api.copy_builtin_assets(self.root / "missing-copy", edition="textbook", asset_root=self.assets)
        self.assertFalse((self.root / "missing-copy").exists())
        self.assertEqual((self.assets / "manifest.json").read_bytes(), manifest_before)

    def test_manifest_keeps_siblings_discoverable_when_entry_is_missing(self):
        self.write_split_bundle()
        (self.assets / TEXTBOOK).unlink()
        report = self.api.verify_builtin_assets(self.assets)
        self.assertEqual(report["status"], "missing", report)
        self.assertEqual(report["missing"], [TEXTBOOK])
        self.assertEqual(report["invalid"], [])
        present = {f["file"]: f for f in report["files"]}
        self.assertEqual(present[TEXTBOOK_2]["status"], "ready")
        self.assertEqual(present[TEXTBOOK_3]["status"], "ready")

    def test_local_documents_must_be_present_once_in_the_declared_owner(self):
        for damage in ("missing", "duplicate", "wrong-owner", "empty", "model"):
            with self.subTest(damage=damage):
                self.write_split_bundle()
                course = fixture_payload(self.assets / REGRESSION_2)
                if damage == "missing":
                    course["cases"][12].pop("document")
                elif damage == "duplicate":
                    course["cases"][0]["document"] = course["cases"][12]["document"]
                elif damage == "wrong-owner":
                    course["cases"][12]["part_file"] = REGRESSION
                elif damage == "empty":
                    course["cases"][12]["document"] = ""
                else:
                    course["cases"][12]["document"] = embedded_document("lesson-data", {"model3d": {}})
                self.rewrite_part(REGRESSION_2, course)
                before = (self.assets / "manifest.json").read_bytes()
                report = self.api.verify_builtin_assets(self.assets)
                self.assertIn(REGRESSION_2, report["invalid"])
                with self.assertRaises(self.api.BuiltinAssetsError):
                    self.api.refresh_builtin_manifest(self.assets)
                self.assertEqual((self.assets / "manifest.json").read_bytes(), before)

    def test_full_catalog_and_packaging_must_agree_across_parts(self):
        for damage in ("metadata", "missing-case", "case-order", "coverage", "range", "part-index"):
            with self.subTest(damage=damage):
                self.write_split_bundle()
                course = fixture_payload(self.assets / TEXTBOOK_2)
                if damage == "metadata":
                    course["cases"][0]["title"] += " changed"
                elif damage == "missing-case":
                    course["cases"].pop()
                elif damage == "case-order":
                    course["cases"][0], course["cases"][1] = course["cases"][1], course["cases"][0]
                elif damage == "coverage":
                    course["packaging"]["parts"][1]["case_ids"][0] = course["packaging"]["parts"][0]["case_ids"][0]
                elif damage == "range":
                    course["packaging"]["parts"][1]["case_start"] -= 1
                else:
                    course["packaging"]["part_index"] = 1
                self.rewrite_part(TEXTBOOK_2, course)
                report = self.api.verify_builtin_assets(self.assets)
                self.assertIn(TEXTBOOK_2, report["invalid"])
                before = (self.assets / "manifest.json").read_bytes()
                with self.assertRaises(self.api.BuiltinAssetsError):
                    self.api.refresh_builtin_manifest(self.assets)
                self.assertEqual((self.assets / "manifest.json").read_bytes(), before)

    def test_cross_edition_references_are_rejected_without_reading_as_the_wrong_course(self):
        for foreign_file in (TEXTBOOK, TEXTBOOK_2):
            with self.subTest(foreign_file=foreign_file):
                self.write_split_bundle()
                course = fixture_payload(self.assets / REGRESSION)
                course["packaging"]["parts"][1]["file"] = foreign_file
                for case in course["cases"][12:]:
                    case["part_file"] = foreign_file
                self.rewrite_part(REGRESSION, course)
                report = self.api.verify_builtin_assets(self.assets)
                self.assertIn(REGRESSION, report["invalid"])
                textbook = next(f for f in report["files"] if f["file"] == foreign_file)
                self.assertEqual(textbook["edition"], "textbook")
                self.assertEqual(textbook["status"], "ready")

    def test_unsafe_part_names_are_rejected_before_path_or_url_access(self):
        for name in ("../escape.html", "/tmp/escape.html", "https://example.com/course.html", "x\\escape.html", "中文.html", "part.html?x=1"):
            with self.subTest(name=name):
                self.write_split_bundle()
                course = fixture_payload(self.assets / REGRESSION)
                course["packaging"]["parts"][1]["file"] = name
                for case in course["cases"][12:]:
                    case["part_file"] = name
                self.rewrite_part(REGRESSION, course)
                report = self.api.verify_builtin_assets(self.assets)
                self.assertIn(REGRESSION, report["invalid"])
                self.assertNotIn(name, report["missing"])
                self.assertTrue(all(Path(f["path"]).parent == self.assets for f in report["files"]))

    def test_size_limit_is_enforced_even_with_matching_manifest_hash(self):
        self.write_split_bundle()
        path = self.assets / REGRESSION_2
        raw = path.read_bytes()
        path.write_bytes(raw + b" " * (10_000_001-len(raw)))
        write_fixture_manifest(self.assets)
        before = (self.assets / "manifest.json").read_bytes()
        report = self.api.verify_builtin_assets(self.assets)
        self.assertIn(REGRESSION_2, report["invalid"])
        self.assertTrue(any("10,000,000" in error or "10000000" in error for error in report["errors"][REGRESSION_2]))
        guidance = "；".join(report["errors"][REGRESSION_2])
        self.assertIn(REGRESSION_2, guidance)
        self.assertIn("10000001", guidance)
        self.assertIn("请拆分为多个严格小于10MB的文件", guidance)
        result = self.cli("--status")
        self.assertIn("请拆分为多个严格小于10MB的文件", result.stdout)
        with self.assertRaises(self.api.BuiltinAssetsError):
            self.api.refresh_builtin_manifest(self.assets)
        self.assertEqual((self.assets / "manifest.json").read_bytes(), before)

    def test_exact_size_limit_is_rejected(self):
        self.write_split_bundle()
        path = self.assets / REGRESSION_2
        raw = path.read_bytes()
        path.write_bytes(raw + b" " * (10_000_000-len(raw)))
        write_fixture_manifest(self.assets)
        report = self.api.verify_builtin_assets(self.assets)
        self.assertFalse(report["ready"], report)
        self.assertIn(REGRESSION_2, report["invalid"])
        self.assertTrue(any("10,000,000" in error for error in report["errors"][REGRESSION_2]))
        self.assertTrue(any("请拆分为多个严格小于10MB的文件" in error for error in report["errors"][REGRESSION_2]))

    def test_manifest_partition_map_cannot_omit_a_declared_part(self):
        self.write_split_bundle()
        path = self.assets / "manifest.json"
        manifest = json.loads(path.read_text())
        manifest["editions"]["regression"]["parts"].pop()
        manifest["files"].pop(REGRESSION_2)
        manifest["files"][REGRESSION].update(case_count=20, local_case_count=20, part_count=1)
        path.write_text(json.dumps(manifest), encoding="utf-8")
        report = self.api.verify_builtin_assets(self.assets)
        self.assertFalse(report["ready"])
        self.assertIn(REGRESSION, report["invalid"])
        self.assertIn(REGRESSION_2, [f["file"] for f in report["files"]])

    def test_refresh_writes_v2_logical_and_physical_counts(self):
        self.write_split_bundle()
        (self.assets / "manifest.json").unlink()
        report = self.api.refresh_builtin_manifest(self.assets)
        self.assertTrue(report["ready"], report)
        manifest = json.loads((self.assets / "manifest.json").read_text())
        self.assertEqual(manifest["schema_version"], 2)
        self.assertEqual(manifest["editions"]["textbook"]["case_count"], 68)
        self.assertEqual(manifest["files"][TEXTBOOK_2]["local_case_count"], 14)
        self.assertEqual(manifest["files"][TEXTBOOK_2]["catalog_case_count"], 68)
        self.assertEqual(set(manifest["files"]), set(SPLIT_FILES))
        self.assertEqual(manifest["max_project_bytes"], 30_000_000)
        self.assertEqual(manifest["project_size_rule"], "total_bytes <= 30000000")

    def test_three_complete_compressed_courses_keep_all_models_and_exact_copy(self):
        payloads = {name: compressed_fixture(course_fixture(edition))
                    for name, edition in ((TEACHING, "teaching"), (REGRESSION, "regression"), (TEXTBOOK, "textbook"))}
        write_bundle(self.assets, payloads)
        report = self.api.verify_builtin_assets(self.assets)
        self.assertTrue(report["ready"], report)
        self.assertEqual([record["case_count"] for record in report["files"]], [36, 20, 68])
        self.assertEqual([record["compressed_case_count"] for record in report["files"]], [36, 20, 68])
        self.assertEqual([record["model3d_count"] for record in report["files"]], [36, 20, 68])
        self.assertTrue(all(record["decoded_document_bytes"] > 0 for record in report["files"]))
        paths = self.api.copy_builtin_assets(self.root / "compressed-copies", edition="all", asset_root=self.assets)
        self.assertEqual(len(paths), 3)
        for path in paths:
            self.assertEqual(Path(path).read_bytes(), (self.assets / Path(path).name).read_bytes())

    def test_compressed_catalogs_remain_valid_across_dynamic_parts(self):
        payloads = {name: compressed_fixture(course_fixture(edition))
                    for name, edition in ((TEACHING, "teaching"), (REGRESSION, "regression"), (TEXTBOOK, "textbook"))}
        write_bundle(self.assets, payloads, part_sizes={"regression": [12, 8], "textbook": [39, 14, 15]})
        report = self.api.verify_builtin_assets(self.assets)
        self.assertTrue(report["ready"], report)
        self.assertEqual([record["compressed_case_count"] for record in report["files"]], [36, 12, 8, 39, 14, 15])

    def test_compressed_integrity_is_checked_even_after_manifest_hash_is_updated(self):
        for damage in ("base64", "gzip", "sha", "bytes", "encoding", "model"):
            with self.subTest(damage=damage):
                payload = compressed_fixture(course_fixture("teaching"))
                case = payload["cases"][0]
                if damage == "base64":
                    case["document"] = "not base64!"
                elif damage == "gzip":
                    raw = bytearray(base64.b64decode(case["document"]))
                    raw[-8] ^= 0x80
                    case["document"] = base64.b64encode(raw).decode("ascii")
                elif damage == "sha":
                    case["document_sha256"] = "0" * 64
                elif damage == "bytes":
                    case["document_bytes"] += 1
                elif damage == "encoding":
                    case["document_encoding"] = "brotli"
                else:
                    raw = embedded_document("lesson-data", {"model3d": {}}).encode("utf-8")
                    case.update(document=base64.b64encode(gzip.compress(raw, mtime=0)).decode("ascii"),
                                document_bytes=len(raw), document_sha256=hashlib.sha256(raw).hexdigest())
                write_bundle(self.assets, {TEACHING: payload})
                before = (self.assets / "manifest.json").read_bytes()
                result = self.api.verify_builtin_assets(self.assets)
                self.assertIn(TEACHING, result["invalid"])
                with self.assertRaises(self.api.BuiltinAssetsError):
                    self.api.refresh_builtin_manifest(self.assets)
                self.assertEqual((self.assets / "manifest.json").read_bytes(), before)

    def test_installed_budget_counts_source_examples_and_unknown_files(self):
        project = self.root / "installed-project"
        self.assets = project / "assets" / "builtin"
        write_bundle(self.assets)
        for index in range(3):
            target = project / ("custom-source-" + str(index) + ".bin")
            with target.open("wb") as handle:
                handle.truncate(9_999_999)
        with patch.object(self.api, "SKILL_ROOT", project), patch.object(self.api, "DEFAULT_ASSET_ROOT", self.assets):
            report = self.api.verify_builtin_assets()
            self.assertFalse(report["ready"])
            self.assertEqual(report["project_size_budget"]["root"], str(project))
            self.assertGreater(report["project_size_budget"]["total_bytes"], 30_000_000)
            self.assertIn("project_size_budget", report["invalid"])
            self.assertIn("仅拆分文件不能减少项目总量", report["message"])
            explicit = self.api.verify_builtin_assets(self.assets)
            self.assertEqual(explicit["project_size_budget"]["total_bytes"], report["project_size_budget"]["total_bytes"])

    def test_asset_root_override_has_a_separate_complete_budget(self):
        write_bundle(self.assets)
        result = self.api.verify_builtin_assets(self.assets)
        self.assertTrue(result["ready"], result)
        expected = sum(path.stat().st_size for path in self.assets.rglob("*") if path.is_file())
        self.assertEqual(result["project_size_budget"]["total_bytes"], expected)
        self.assertEqual(result["project_size_budget"]["root"], str(self.assets))

    def test_export_budget_includes_unrelated_destination_files_and_preserves_them(self):
        write_bundle(self.assets)
        out = self.root / "near-full"
        out.mkdir()
        for index in range(3):
            with (out / ("user-" + str(index) + ".bin")).open("wb") as handle:
                handle.truncate(9_999_999)
        before = {path.name: path.stat().st_size for path in out.iterdir()}
        with self.assertRaises(self.api.BuiltinAssetsError) as caught:
            self.api.copy_builtin_assets(out, edition="all", asset_root=self.assets)
        self.assertGreater(caught.exception.report["project_size_budget"]["total_bytes"], 30_000_000)
        self.assertEqual({path.name: path.stat().st_size for path in out.iterdir()}, before)
        self.assertNotIn(".builtin-", " ".join(path.name for path in out.iterdir()))

    def test_export_replacement_does_not_double_count_the_old_selected_file(self):
        write_bundle(self.assets)
        out = self.root / "replace-old"
        out.mkdir()
        with (out / TEACHING).open("wb") as handle:
            handle.truncate(9_000_000)
        for index in range(2):
            with (out / ("user-" + str(index) + ".bin")).open("wb") as handle:
                handle.truncate(9_999_999)
        paths = self.api.copy_builtin_assets(out, edition="teaching", asset_root=self.assets)
        self.assertEqual(paths, [str(out / TEACHING)])
        self.assertEqual((out / TEACHING).read_bytes(), (self.assets / TEACHING).read_bytes())
        self.assertEqual((out / "user-0.bin").stat().st_size, 9_999_999)

    def test_nested_export_cannot_push_source_project_over_30mb(self):
        write_bundle(self.assets)
        total = sum(path.stat().st_size for path in self.assets.rglob("*") if path.is_file())
        remaining, index = 30_000_000 - total, 0
        while remaining:
            size = min(remaining, 9_999_999)
            with (self.assets / f"fill-{index}.bin").open("wb") as handle:
                handle.truncate(size)
            remaining -= size
            index += 1
        self.assertTrue(self.api.verify_builtin_assets(self.assets)["ready"])
        out = self.assets / "output" / "courses"
        with self.assertRaises(self.api.BuiltinAssetsError) as caught:
            self.api.copy_builtin_assets(out, edition="teaching", asset_root=self.assets)
        self.assertEqual(caught.exception.report["project_size_budget"]["root"], str(self.assets))
        self.assertFalse(out.exists())

    def test_export_honors_explicit_complete_project_root(self):
        write_bundle(self.assets)
        project = self.root / "delivery"
        project.mkdir()
        for index in range(3):
            with (project / f"other-{index}.bin").open("wb") as handle:
                handle.truncate(9_999_999)
        out = project / "courses"
        with self.assertRaises(self.api.BuiltinAssetsError):
            self.api.copy_builtin_assets(out, edition="all", asset_root=self.assets, project_root=project)
        self.assertFalse(out.exists())

    def test_refresh_cannot_push_an_exactly_30mb_project_over_budget(self):
        write_bundle(self.assets)
        manifest = self.assets / "manifest.json"
        before = manifest.read_bytes()
        total = sum(path.stat().st_size for path in self.assets.iterdir() if path.is_file())
        remaining, index = 30_000_000 - total, 0
        while remaining:
            size = min(remaining, 9_999_999)
            with (self.assets / f"user-fill-{index}.bin").open("wb") as handle:
                handle.truncate(size)
            remaining -= size
            index += 1
        self.assertTrue(self.api.verify_builtin_assets(self.assets)["ready"])
        with self.assertRaises(self.api.BuiltinAssetsError) as caught:
            self.api.refresh_builtin_manifest(self.assets)
        self.assertGreater(caught.exception.report["project_size_budget"]["total_bytes"], 30_000_000)
        self.assertEqual(manifest.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
