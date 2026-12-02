"""Boundary and no-mutation tests for the complete delivered-project budget."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import size_budget as api


class SizeBudgetTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="size-budget-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def file(self, name, size):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as handle:
            handle.truncate(size)
        return path

    def test_exactly_30mb_project_is_allowed(self):
        for i in range(4):
            self.file(f"part_{i}.html", 7_500_000)
        result = api.measure_project(self.root)
        self.assertTrue(result["ready"])
        self.assertEqual(result["total_bytes"], 30_000_000)
        self.assertEqual(result["file_count"], 4)

    def test_30mb_plus_one_is_rejected_and_split_alone_not_suggested_as_cure(self):
        for i in range(4):
            self.file(f"part_{i}.html", 7_500_000)
        self.file("notes.txt", 1)
        result = api.check_project_budget(self.root)
        self.assertFalse(result["ready"])
        self.assertTrue(result["project_over_budget"])
        self.assertEqual(result["total_bytes"], 30_000_001)
        self.assertIn("仅拆分文件不能减少项目总量", "\n".join(result["errors"]))

    def test_single_file_boundary_is_strict(self):
        path = self.file("course.html", 9_999_999)
        self.assertTrue(api.measure_project(self.root)["ready"])
        with path.open("ab") as handle:
            handle.write(b"x")
        result = api.measure_project(self.root)
        self.assertFalse(result["ready"])
        self.assertEqual(result["oversized_files"][0]["path"], "course.html")
        self.assertIn("10,000,000", result["errors"][0])
        self.assertIn("请按章节", result["errors"][0])

    def test_all_deliverable_directories_and_unknown_files_count(self):
        for name, size in (("assets/course.html", 10), ("source/main.py", 20),
                           ("extras/data.bin", 30), ("output/report.txt", 40),
                           (".hidden-data", 50), ("node_modules", 60)):
            self.file(name, size)
        result = api.measure_project(self.root)
        self.assertEqual(result["total_bytes"], 210)
        self.assertEqual(result["file_count"], 6)

    def test_explicit_development_cache_directories_are_excluded(self):
        for directory in api.IGNORED_DIRS:
            self.file(directory + "/large-cache.bin", 50_000_000)
        self.file("assets/lesson.html", 20)
        result = api.measure_project(self.root)
        self.assertTrue(result["ready"])
        self.assertEqual(result["total_bytes"], 20)
        self.assertEqual(set(result["ignored_paths"]), api.IGNORED_DIRS)

    def test_git_worktree_metadata_file_is_excluded(self):
        self.file(".git", 123)
        self.assertEqual(api.measure_project(self.root)["total_bytes"], 0)

    def test_planned_replacement_subtracts_old_bytes_and_keeps_unrelated_files(self):
        original = self.file("course.html", 9_000_000)
        unrelated = self.file("my_notes.dat", 8_000_000)
        before = sorted(p.name for p in self.root.iterdir())
        result = api.validate_planned_writes(self.root, {"course.html": 1_000_000, "part_02.html": b"abc"})
        self.assertEqual(result["current_total_bytes"], 17_000_000)
        self.assertEqual(result["total_bytes"], 9_000_003)
        self.assertEqual(result["delta_bytes"], -7_999_997)
        self.assertEqual(original.stat().st_size, 9_000_000)
        self.assertEqual(unrelated.stat().st_size, 8_000_000)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), before)

    def test_full_plan_can_repair_an_already_over_budget_project(self):
        for i in range(4):
            self.file(f"old_{i}.html", 9_000_000)
        result = api.validate_planned_writes(self.root, {f"old_{i}.html": 7_500_000 for i in range(4)})
        self.assertTrue(result["ready"])
        self.assertEqual(result["total_bytes"], 30_000_000)
        self.assertFalse(api.measure_project(self.root)["ready"], "Planning must not modify existing bytes")

    def test_partial_plan_cannot_ignore_remaining_old_course_files(self):
        for i in range(4):
            self.file(f"old_{i}.html", 9_000_000)
        with self.assertRaises(api.SizeBudgetError) as caught:
            api.validate_planned_writes(self.root, {"old_0.html": 8_000_000})
        self.assertEqual(caught.exception.report["total_bytes"], 35_000_000)

    def test_projected_single_file_and_total_boundaries(self):
        missing = self.root / "not-created"
        self.assertTrue(api.validate_planned_writes(missing, {"a.html": 9_999_999})["ready"])
        with self.assertRaises(api.SizeBudgetError):
            api.validate_planned_writes(missing, {"a.html": 10_000_000})
        writes = {f"part_{i}.html": 7_500_000 for i in range(4)}
        self.assertEqual(api.validate_planned_writes(missing, writes)["total_bytes"], 30_000_000)
        writes["note.txt"] = 1
        with self.assertRaises(api.SizeBudgetError):
            api.validate_planned_writes(missing, writes)
        self.assertFalse(missing.exists(), "Even successful plans must not create output directories")

    def test_removals_are_counted_without_deleting_anything(self):
        path = self.file("stale.html", 9_000_000)
        result = api.validate_planned_writes(self.root, {"new.html": 1}, removals=["stale.html"])
        self.assertEqual(result["total_bytes"], 1)
        self.assertTrue(path.exists())
        self.assertFalse((self.root / "new.html").exists())

    def test_unsafe_paths_and_cache_write_plans_are_rejected(self):
        for name in ("../a.html", "/tmp/a.html", "C:/a.html", "a\\b.html", "a/../b.html",
                     "a//b.html", "a/./b.html", "node_modules/a.html", ".git/a.html", ""):
            with self.subTest(name=name), self.assertRaises(api.SizeBudgetError):
                api.validate_planned_writes(self.root, {name: 1})
        self.assertEqual(list(self.root.iterdir()), [])

    def test_symlinks_are_rejected_and_never_followed(self):
        outside = self.root.parent / (self.root.name + "-outside")
        outside.mkdir()
        self.addCleanup(lambda: outside.rmdir())
        link = self.root / "link"
        try:
            link.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("This environment cannot create a symlink")
        result = api.measure_project(self.root)
        self.assertFalse(result["ready"])
        with self.assertRaises(api.SizeBudgetError):
            api.validate_planned_writes(self.root, {"link/out.html": b"outside"})
        self.assertEqual(list(outside.iterdir()), [])

    def test_root_symlink_is_rejected(self):
        link = self.root / "root-link"
        try:
            link.symlink_to(self.root, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("This environment cannot create a symlink")
        self.assertFalse(api.measure_project(link)["ready"])

    def test_invalid_sizes_and_conflicting_file_paths_are_rejected(self):
        for value in (-1, True, "abc", 1.5):
            with self.subTest(value=value), self.assertRaises(api.SizeBudgetError):
                api.validate_planned_writes(self.root, {"a.html": value})
        with self.assertRaises(api.SizeBudgetError):
            api.validate_planned_writes(self.root, {"a": 1, "a/b.html": 1})
        with self.assertRaises(api.SizeBudgetError):
            api.validate_planned_writes(self.root, {"a.html": 1}, removals=["a.html"])

    def test_cli_is_stdlib_only_and_returns_clear_status(self):
        script = Path(api.__file__)
        command = [sys.executable, "-S", str(script), "--root", str(self.root), "--json"]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["ready"])
        self.file("oversized.html", 10_000_000)
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["oversized_files"][0]["bytes"], 10_000_000)
        self.assertFalse(data["ready"])


if __name__ == "__main__":
    unittest.main()
