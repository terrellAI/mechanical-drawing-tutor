"""Lossless resources after a distribution platform filters file suffixes."""
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import portable_resources as api
from size_budget import SizeBudgetError


class PortableResourcesTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="portable-resource-test-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.originals = {
            ".gitignore": b"__pycache__/\r\n",
            "VERSION": b"2026.12.02-projection.6\n",
            "agents/openai.yaml": "interface:\r\n  display_name: 机械制图\r\n".encode(),
            "assets/icon.svg": b'<svg xmlns="http://www.w3.org/2000/svg"><path d="M1 2"/></svg>',
            "assets/projection-layout-reference.webp": b"RIFF\x00\x00WEBP\xff\x00\r\n" + bytes(range(256)),
            "assets/vendor/pako.LICENSE": b"MIT License\r\nCopyright (c) Original Authors\n",
            "examples/three-rib-bracket.step": b"ISO-10303-21;\r\nHEADER;\r\nENDSEC;\r\nDATA;\r\n#1=POINT('A',(1.,2.,3.));\r\nENDSEC;\r\nEND-ISO-10303-21;\r\n",
        }
        for name, data in self.originals.items():
            self.write(name, data)

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def archive(self):
        return self.root / api.BUNDLE_PATH

    def filtered(self):
        api.refresh_bundle(root=self.root)
        for name in self.originals:
            (self.root / name).unlink()

    def change_archive(self, update):
        value = json.loads(self.archive().read_text())
        update(value)
        self.archive().write_text(json.dumps(value))

    def pad_to(self, total):
        current = sum(p.stat().st_size for p in self.root.rglob("*") if p.is_file())
        remaining = total - current
        for index in range(10):
            if remaining <= 0:
                break
            amount = min(7_500_000, remaining)
            with (self.root / f"padding-{index}.txt").open("wb") as stream:
                stream.truncate(amount)
            remaining -= amount
        self.assertEqual(remaining, 0)

    def test_bundle_is_deterministic_and_filtered_bytes_are_exact(self):
        first = api.refresh_bundle(root=self.root)
        self.assertTrue(first["ready"])
        raw = self.archive().read_bytes()
        api.refresh_bundle(root=self.root)
        self.assertEqual(self.archive().read_bytes(), raw)
        payload = json.loads(raw)
        self.assertEqual(payload["schema_version"], 1)
        self.assertEqual(set(payload["resources"]), set(self.originals))
        for name, original in self.originals.items():
            record = payload["resources"][name]
            self.assertEqual(base64.b64decode(record["data"]), original)
            self.assertEqual(record["sha256"], hashlib.sha256(original).hexdigest())
            (self.root / name).unlink()
        status = api.verify_resources(root=self.root)
        self.assertTrue(status["ready"])
        self.assertEqual(set(status["native_missing"]), set(self.originals))
        for name, original in self.originals.items():
            self.assertEqual(api.read_resource_bytes(name, root=self.root), original)

    def test_native_files_take_priority_and_restore_preserves_custom_files(self):
        self.filtered()
        custom = b"interface:\n  display_name: My local name\n"
        self.write("agents/openai.yaml", custom)
        self.assertEqual(api.read_resource_bytes("agents/openai.yaml", root=self.root), custom)
        report = api.restore_resources(root=self.root)
        self.assertTrue(report["ready"])
        self.assertEqual(len(report["restored"]), 6)
        self.assertIn("agents/openai.yaml", report["native_differences"])
        self.assertEqual((self.root / "agents/openai.yaml").read_bytes(), custom)
        for name, original in self.originals.items():
            if name != "agents/openai.yaml":
                self.assertEqual((self.root / name).read_bytes(), original)
        self.assertEqual(api.restore_resources(root=self.root)["restored"], [])

    def test_temporary_original_suffix_and_cleanup_on_success_and_error(self):
        self.filtered()
        name = "examples/three-rib-bracket.step"
        before = sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*"))
        with api.resource_path(name, root=self.root) as path:
            self.assertEqual(path.name, "three-rib-bracket.step")
            self.assertEqual(path.read_bytes(), self.originals[name])
            self.assertFalse(path.is_relative_to(self.root))
        self.assertFalse(path.exists())
        with self.assertRaisesRegex(RuntimeError, "CAD failed"):
            with api.resource_path(name, root=self.root) as failed_path:
                raise RuntimeError("CAD failed")
        self.assertFalse(failed_path.exists())
        self.assertEqual(sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*")), before)
        self.write(name, self.originals[name])
        with api.resource_path(name, root=self.root) as native_path:
            self.assertEqual(native_path, self.root / name)
        self.assertTrue(native_path.exists())

    def test_native_read_does_not_require_archive_but_distribution_check_does(self):
        self.assertEqual(api.read_resource_bytes("VERSION", root=self.root), self.originals["VERSION"])
        self.assertFalse(api.verify_resources(root=self.root)["ready"])
        (self.root / "VERSION").unlink()
        with self.assertRaises(api.PortableResourceError):
            api.read_resource_bytes("VERSION", root=self.root)

    def test_corrupt_hash_is_detected_before_any_restore(self):
        self.filtered()
        self.change_archive(lambda value: value["resources"]["VERSION"].update(sha256="0" * 64))
        with self.assertRaises(api.PortableResourceError):
            api.restore_resources(root=self.root)
        self.assertFalse(api.verify_resources(root=self.root)["ready"])
        for name in self.originals:
            self.assertFalse((self.root / name).exists())

    def test_invalid_record_variants_and_unknown_schema_are_rejected(self):
        self.filtered()
        original = self.archive().read_bytes()
        changes = [
            lambda value: value.update(schema_version=2),
            lambda value: value.update(unexpected=True),
            lambda value: value["resources"].pop("VERSION"),
            lambda value: value["resources"].update({"../outside.txt": value["resources"].pop("VERSION")}),
            lambda value: value["resources"]["VERSION"].update(bytes=True),
            lambda value: value["resources"]["VERSION"].update(bytes=10_000_000),
            lambda value: value["resources"]["VERSION"].update(bytes=1),
            lambda value: value["resources"]["VERSION"].update(encoding="url"),
            lambda value: value["resources"]["VERSION"].update(data="%%%%"),
            lambda value: value["resources"]["VERSION"].update(extra="unsupported"),
        ]
        for change in changes:
            with self.subTest(change=change):
                self.archive().write_bytes(original)
                self.change_archive(change)
                with self.assertRaises(api.PortableResourceError):
                    api.read_resource_bytes("VERSION", root=self.root)

    def test_duplicate_json_keys_and_noncanonical_base64_are_rejected(self):
        self.filtered()
        raw = self.archive().read_text()
        self.archive().write_text(raw.replace('"schema_version": 1', '"schema_version": 1, "schema_version": 1'))
        with self.assertRaises(api.PortableResourceError):
            api.read_resource_bytes("VERSION", root=self.root)
        self.archive().write_text(raw)
        self.change_archive(lambda value: value["resources"]["VERSION"].update(data=value["resources"]["VERSION"]["data"] + "\n"))
        with self.assertRaises(api.PortableResourceError):
            api.read_resource_bytes("VERSION", root=self.root)

    def test_caller_paths_and_symlinked_files_or_directories_are_rejected(self):
        api.refresh_bundle(root=self.root)
        for name in ("../VERSION", "/tmp/VERSION", "assets/../VERSION", "scripts/test_player.cjs", "assets\\icon.svg"):
            with self.subTest(name=name), self.assertRaises(api.PortableResourceError):
                api.read_resource_bytes(name, root=self.root)
        license_path = self.root / "assets/vendor/pako.LICENSE"
        license_path.unlink()
        license_path.symlink_to(self.root / "VERSION")
        with self.assertRaises(api.PortableResourceError):
            api.read_resource_bytes("assets/vendor/pako.LICENSE", root=self.root)
        license_path.unlink()
        vendor = license_path.parent
        vendor.rmdir()
        vendor.symlink_to(self.root / "agents", target_is_directory=True)
        with self.assertRaises(api.PortableResourceError):
            api.restore_resources(root=self.root)

    def test_symlinked_bundle_is_not_followed(self):
        self.filtered()
        raw = self.archive().read_bytes()
        self.archive().unlink()
        outside = self.write("outside.json", raw)
        self.archive().symlink_to(outside)
        with self.assertRaises(api.PortableResourceError):
            api.read_resource_bytes("VERSION", root=self.root)

    def test_restore_project_budget_is_checked_before_creating_resources(self):
        self.filtered()
        self.pad_to(30_000_000)
        with self.assertRaises(SizeBudgetError):
            api.restore_resources(root=self.root)
        for name in self.originals:
            self.assertFalse((self.root / name).exists())

    def test_refresh_budget_failure_preserves_previous_archive(self):
        api.refresh_bundle(root=self.root)
        old = self.archive().read_bytes()
        self.write("VERSION", b"x" * 4000)
        self.pad_to(30_000_000)
        with self.assertRaises(SizeBudgetError):
            api.refresh_bundle(root=self.root)
        self.assertEqual(self.archive().read_bytes(), old)

    def test_oversized_native_resource_is_rejected_without_bundling(self):
        with (self.root / "VERSION").open("wb") as stream:
            stream.truncate(10_000_000)
        with self.assertRaises(api.PortableResourceError):
            api.read_resource_bytes("VERSION", root=self.root)
        with self.assertRaises(api.PortableResourceError):
            api.refresh_bundle(root=self.root)
        self.assertFalse(self.archive().exists())

    def test_file_created_during_restore_is_preserved(self):
        self.filtered()
        original_validate = api.validate_planned_writes
        inserted = False
        def concurrent_write(*arguments, **kwargs):
            nonlocal inserted
            result = original_validate(*arguments, **kwargs)
            if not inserted:
                self.write("VERSION", b"a user saved this during recovery\n")
                inserted = True
            return result
        with mock.patch.object(api, "validate_planned_writes", side_effect=concurrent_write):
            result = api.restore_resources(root=self.root)
        self.assertTrue(result["ready"])
        self.assertEqual((self.root / "VERSION").read_bytes(), b"a user saved this during recovery\n")

    def test_distribution_profile_rejects_unknown_suffix_without_silent_drop(self):
        api.refresh_bundle(root=self.root)
        self.write("scripts/forgotten-test.cjs", b"module.exports = {};\n")
        report = api.verify_resources(root=self.root)
        self.assertFalse(report["ready"])
        self.assertEqual(report["distribution_profile"]["unsupported_files"], ["scripts/forgotten-test.cjs"])
        destination = self.root.parent / (self.root.name + "-rejected")
        with self.assertRaises(api.PortableResourceError):
            api.export_xiaohongshu(destination, root=self.root)
        self.assertFalse(destination.exists())

    def test_script_js_requires_explicit_commonjs_configuration(self):
        api.refresh_bundle(root=self.root)
        self.write("scripts/test-player.js", b"const fs = require('node:fs');\n")
        self.assertFalse(api.verify_resources(root=self.root)["ready"])
        self.write("scripts/package.json", b'{"type":"module"}\n')
        self.assertFalse(api.verify_resources(root=self.root)["ready"])
        self.write("scripts/package.json", b'{"type":"commonjs","private":true}\n')
        self.assertTrue(api.verify_resources(root=self.root)["ready"])

    def test_export_copies_exact_supported_files_and_preserves_all_bundled_resources(self):
        self.write("SKILL.md", b"---\nname: sample\ndescription: fixture\n---\n")
        self.write("scripts/run.py", b"print('hello')\n")
        self.write("scripts/test-player.js", b"module.exports = {};\n")
        self.write("scripts/package.json", b'{"type":"commonjs"}\n')
        api.refresh_bundle(root=self.root)
        with tempfile.TemporaryDirectory(prefix="xhs-export-") as directory:
            destination = Path(directory) / "skill"
            report = api.export_xiaohongshu(destination, root=self.root)
            self.assertTrue(report["ready"])
            expected = {api.BUNDLE_PATH, "SKILL.md", "scripts/run.py", "scripts/test-player.js", "scripts/package.json"}
            actual = {p.relative_to(destination).as_posix() for p in destination.rglob("*") if p.is_file()}
            self.assertEqual(actual, expected)
            self.assertEqual(report["file_count"], len(expected))
            self.assertEqual({item["path"] for item in report["expected_files"]}, expected)
            self.assertEqual(set(report["dropped_native_resources"]), set(self.originals))
            for name in expected:
                self.assertEqual((destination / name).read_bytes(), (self.root / name).read_bytes())
            self.assertEqual(report["total_bytes"], sum((destination / name).stat().st_size for name in expected))
            self.assertTrue(api.verify_resources(root=destination)["ready"])
            for name, original in self.originals.items():
                self.assertEqual(api.read_resource_bytes(name, root=destination), original)

    def test_export_rejects_nested_nonempty_and_stale_bundle_sources(self):
        api.refresh_bundle(root=self.root)
        with self.assertRaises(api.PortableResourceError):
            api.export_xiaohongshu(self.root / "output", root=self.root)
        self.assertFalse((self.root / "output").exists())
        with tempfile.TemporaryDirectory(prefix="xhs-export-") as directory:
            destination = Path(directory)
            retained = destination / "my-work.txt"
            retained.write_bytes(b"do not replace")
            with self.assertRaises(api.PortableResourceError):
                api.export_xiaohongshu(destination, root=self.root)
            self.assertEqual(list(destination.iterdir()), [retained])
            retained.unlink()
            self.write("VERSION", b"local update that was not bundled\n")
            with self.assertRaises(api.PortableResourceError):
                api.export_xiaohongshu(destination, root=self.root)
            self.assertEqual(list(destination.iterdir()), [])
            api.refresh_bundle(root=self.root)
            self.assertTrue(api.export_xiaohongshu(destination, root=self.root)["ready"])
        with tempfile.TemporaryDirectory(prefix="xhs-export-link-") as directory:
            parent = Path(directory)
            actual = parent / "actual"
            actual.mkdir()
            alias = parent / "alias"
            alias.symlink_to(actual, target_is_directory=True)
            with self.assertRaises(api.PortableResourceError):
                api.export_xiaohongshu(alias, root=self.root)
            self.assertEqual(list(actual.iterdir()), [])

    def test_export_rejects_source_budget_before_creating_destination(self):
        api.refresh_bundle(root=self.root)
        self.pad_to(30_000_001)
        with tempfile.TemporaryDirectory(prefix="xhs-export-") as directory:
            destination = Path(directory) / "skill"
            report = api.verify_resources(root=self.root)
            self.assertFalse(report["project_size_budget"]["ready"])
            with self.assertRaises(api.PortableResourceError):
                api.export_xiaohongshu(destination, root=self.root)
            self.assertFalse(destination.exists())
            for padding in self.root.glob("padding-*.txt"):
                padding.unlink()
            with (self.root / "oversized.html").open("wb") as stream:
                stream.truncate(10_000_000)
            report = api.verify_resources(root=self.root)
            self.assertEqual(report["project_size_budget"]["oversized_files"][0]["path"], "oversized.html")
            with self.assertRaises(api.PortableResourceError):
                api.export_xiaohongshu(destination, root=self.root)
            self.assertFalse(destination.exists())

    def test_cli_works_without_site_packages_and_errors_are_json(self):
        script = Path(__file__).with_name("portable_resources.py")
        result = subprocess.run([sys.executable, "-I", "-S", str(script), "--root", str(self.root), "--refresh"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["ready"])
        for name in self.originals:
            (self.root / name).unlink()
        result = subprocess.run([sys.executable, "-P", "-S", str(script), "--root", str(self.root), "--restore"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(json.loads(result.stdout)["restored"]), 7)
        self.archive().write_text("not JSON")
        result = subprocess.run([sys.executable, "-S", str(script), "--root", str(self.root), "--check"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertFalse(json.loads(result.stdout)["ready"])


if __name__ == "__main__":
    unittest.main()
