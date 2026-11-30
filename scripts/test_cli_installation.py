"""Exercise real CLI startup without any installed site-packages."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parent


class CLIInstallationTests(unittest.TestCase):
    def test_missing_cad_dependencies_report_repair_without_traceback(self):
        cases = [
            ("example_interactive_lesson.py", ["--out", "sample.html"]),
            ("four_view_sheet.py", ["--example", "ear-bracket", "--out", "four"]),
            ("example_step_model.py", ["--backend", "ocp", "--out", "sample.step"]),
            ("example_ear_model.py", ["--out", "ear.step"]),
        ]
        with tempfile.TemporaryDirectory(prefix="drawing-cli-") as temporary:
            root = Path(temporary)
            for name, arguments in cases:
                with self.subTest(script=name):
                    arguments[-1] = str(root / arguments[-1])
                    result = subprocess.run([sys.executable, "-S", str(SCRIPTS/name), *arguments],
                                            cwd=root, capture_output=True, text=True,
                                            encoding="utf-8", errors="replace")
                    self.assertEqual(result.returncode, 2, result.stdout+result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertIn("check_environment.py", result.stderr)
                    self.assertIn("runtime-setup.md", result.stderr)
            self.assertFalse((root/"sample.html").exists())
            self.assertFalse((root/"sample.step").exists())
            self.assertFalse((root/"ear.step").exists())

    def test_cli_help_does_not_require_cad(self):
        for name in ("example_interactive_lesson.py", "example_step_model.py", "four_view_sheet.py",
                     "interactive_lesson.py", "verify_installation.py", "example_ear_model.py"):
            with self.subTest(script=name):
                result = subprocess.run([sys.executable, "-S", str(SCRIPTS/name), "--help"],
                                        cwd=tempfile.gettempdir(), capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("usage:", result.stdout)


if __name__ == "__main__":
    unittest.main()
