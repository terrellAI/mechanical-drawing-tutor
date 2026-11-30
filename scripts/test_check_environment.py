"""Public CLI checks: optional CAD must not block basic offline HTML export."""
from pathlib import Path
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
import venv


SCRIPT = Path(__file__).with_name('check_environment.py')


class EnvironmentCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='drawing-env-test-')
        cls.root = Path(cls.temporary.name)
        venv.EnvBuilder(with_pip=False, system_site_packages=False).create(cls.root/'empty')
        cls.empty_python = cls.root/'empty'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def invoke(self, python, *requirements, flags=()):
        report = self.root/(self.id().split('.')[-1]+'.json')
        command = [str(python), *flags, str(SCRIPT), '--json', str(report)]
        for requirement in requirements:
            command.extend(['--require', requirement])
        env = os.environ.copy()
        env.pop('PYTHONPATH', None)
        env.pop('PYTHONHOME', None)
        env['PYTHONNOUSERSITE'] = '1'
        result = subprocess.run(command, text=True, capture_output=True, env=env, timeout=180)
        self.assertTrue(report.is_file(), f'CLI must write a JSON report, even for unavailable capabilities: {result.stderr}')
        return result, json.loads(report.read_text(encoding='utf-8'))

    def test_basic_export_passes_without_any_optional_packages(self):
        result, report = self.invoke(self.empty_python)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(report['status'], 'passed')
        self.assertEqual(report['required'], ['basic'])
        self.assertEqual(report['capabilities']['basic']['status'], 'passed')
        self.assertGreater(report['capabilities']['basic']['checks']['html_bytes'], 1000)
        for capability in ('cad', 'step', 'pythonocc'):
            self.assertEqual(report['capabilities'][capability]['status'], 'failed')
        self.assertIn('basic', result.stdout)
        self.assertNotIn('Traceback', result.stdout+result.stderr)

    @unittest.skipUnless(importlib.util.find_spec('cadquery') is not None,
                         'requires installed CadQuery to distinguish a dropped -S flag')
    def test_no_site_cannot_report_installed_cad_as_usable(self):
        direct = subprocess.run([sys.executable, '-S', '-c', 'import cadquery'],
                                text=True, capture_output=True, timeout=30)
        self.assertNotEqual(direct.returncode, 0, 'this runtime must hide CadQuery under -S')
        result, report = self.invoke(sys.executable, 'cad', flags=('-S',))
        self.assertEqual(result.returncode, 2, result.stdout+result.stderr)
        self.assertEqual(report['status'], 'failed')
        self.assertEqual(report['capabilities']['cad']['status'], 'failed')
        self.assertEqual(report['capabilities']['cad']['error']['type'], 'ModuleNotFoundError')
        self.assertIn('cadquery', report['capabilities']['cad']['error']['message'])
        self.assertEqual(report['capabilities']['basic']['status'], 'passed')
        self.assertNotIn('Traceback', result.stdout+result.stderr)

    def test_import_restrictions_survive_real_helper_child_process(self):
        # Dropping any one startup restriction must be observable in the actual
        # child, independently of the formatted command or the helper's code.
        flag_names = ('no_site', 'no_user_site', 'ignore_environment', 'isolated', 'safe_path')
        cases = [
            (('-S',), (True, False, False, False, False)),
            (('-s',), (False, True, False, False, False)),
            (('-E',), (False, False, True, False, False)),
            (('-P',), (False, False, False, False, True)),
            (('-I',), (False, True, True, True, True)),
            (('-I', '-S'), (True, True, True, True, True)),
        ]
        child_code = ('import json,sys; print(json.dumps('
                      '[bool(getattr(sys.flags,name)) for name in '+repr(flag_names)+']))')
        driver_code = (
            'import runpy,subprocess,sys; '
            'command=runpy.run_path(sys.argv[1])["interpreter_command"]( "-c", sys.argv[2]); '
            'result=subprocess.run(command,capture_output=True,text=True,timeout=20); '
            'sys.stdout.write(result.stdout); sys.stderr.write(result.stderr); '
            'sys.exit(result.returncode)'
        )
        env = os.environ.copy()
        for key in ('PYTHONHOME', 'PYTHONPATH', 'PYTHONNOUSERSITE', 'PYTHONSAFEPATH'):
            env.pop(key, None)
        for flags, expected in cases:
            with self.subTest(flags=flags):
                result = subprocess.run(
                    [sys.executable, *flags, '-c', driver_code,
                     str(SCRIPT.with_name('runtime_support.py')), child_code],
                    cwd=self.root, env=env, capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout), list(expected))

    def test_isolated_and_safe_path_probes_do_not_enable_script_imports(self):
        for flag in ('-I', '-P'):
            with self.subTest(flag=flag):
                result, report = self.invoke(sys.executable, 'basic', flags=(flag,))
                self.assertEqual(result.returncode, 2, result.stdout+result.stderr)
                self.assertEqual(report['capabilities']['basic']['status'], 'failed')
                self.assertEqual(report['capabilities']['basic']['error']['type'], 'ModuleNotFoundError')
                self.assertNotIn('Traceback', result.stdout+result.stderr)

    def test_missing_required_capabilities_return_two_and_install_commands(self):
        result, report = self.invoke(self.empty_python, 'cad', 'step')
        self.assertEqual(result.returncode, 2)
        self.assertEqual(report['status'], 'failed')
        self.assertEqual(report['required'], ['cad', 'step'])
        self.assertEqual(report['capabilities']['basic']['status'], 'passed')
        for capability in ('cad', 'step'):
            self.assertEqual(report['capabilities'][capability]['status'], 'failed')
        self.assertTrue(any('pip install' in command.replace("'", '').replace('"', '') and 'requirements.txt' in command
                            for command in report['installation']['cad_commands']))
        self.assertNotIn('Traceback', result.stdout+result.stderr)

    @unittest.skipUnless(importlib.util.find_spec('OCP') is not None and importlib.util.find_spec('OCC') is None,
                         'requires an OCP-only environment to verify no pythonocc fallback')
    def test_pythonocc_requirement_never_falls_back_to_ocp(self):
        result, report = self.invoke(sys.executable, 'pythonocc')
        self.assertEqual(result.returncode, 2)
        self.assertEqual(report['capabilities']['pythonocc']['status'], 'failed')
        self.assertEqual(report['capabilities']['step']['status'], 'passed')
        self.assertEqual(report['capabilities']['step']['checks']['backend'], 'ocp')

    @unittest.skipUnless(importlib.util.find_spec('OCC') is not None,
                         'requires a real pythonocc environment for its package-version report')
    def test_pythonocc_reports_its_installed_version(self):
        import OCC
        result, report = self.invoke(sys.executable, 'pythonocc')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(report['capabilities']['pythonocc']['checks']['backend'], 'pythonocc')
        self.assertEqual(report['capabilities']['pythonocc']['versions']['pythonocc-core'], OCC.VERSION)


if __name__ == '__main__':
    unittest.main()
