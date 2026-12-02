"""Public behavior of the installed, standard-library-only HTML bundle helper."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().with_name("builtin_projection.py")
TEACHING = "projection_teaching_ch3_ch4.html"
REGRESSION = "projection_test_cases_20.html"
TEXTBOOK = "projection_textbook_cases_ch3_ch4.html"
ALL_FILES = (TEACHING, REGRESSION, TEXTBOOK)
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


def write_bundle(root, payloads=None):
    root.mkdir(parents=True, exist_ok=True)
    payloads = {TEACHING: course_fixture("teaching"), REGRESSION: course_fixture("regression"),
                TEXTBOOK: course_fixture("textbook"), **(payloads or {})}
    for name, payload in payloads.items():
        (root / name).write_bytes(embedded_document("course-data", payload).encode("utf-8"))
    write_fixture_manifest(root)


def write_fixture_manifest(root):
    files = {}
    for name, edition, count in ((TEACHING, "teaching", 36), (REGRESSION, "regression", 20), (TEXTBOOK, "textbook", 68)):
        data = (root / name).read_bytes()
        files[name] = {"edition": edition, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "case_count": count}
    manifest = {"schema_version": 1, "skill_version": "fixture", "files": files}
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


if __name__ == "__main__":
    unittest.main()
