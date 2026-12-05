#!/usr/bin/env python3
"""Check real drawing capabilities without requiring optional packages to start.

Examples:
    python scripts/check_environment.py --require basic
    python scripts/check_environment.py --require cad --require step --json report.json

Exit 0 means every requested capability passed; exit 2 means one failed or the
report could not be written. Native CAD probes run in separate subprocesses.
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
from concurrent.futures import ThreadPoolExecutor
import importlib
import importlib.metadata
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import shlex
import site
import subprocess
import sys
import tempfile


CAPABILITIES = ('basic', 'cad', 'step', 'pythonocc')
SKILL_ROOT = Path(__file__).resolve().parent.parent
# -I/-P omit the script directory from sys.path. Load this bundled helper by
# its known path without adding a directory to optional-dependency lookup.
_runtime_spec = importlib.util.spec_from_file_location(
    '_drawing_runtime_support', SKILL_ROOT/'scripts/runtime_support.py')
_runtime = importlib.util.module_from_spec(_runtime_spec)
_runtime_spec.loader.exec_module(_runtime)
interpreter_command = _runtime.interpreter_command
DESCRIPTIONS = {
    'basic': '标准库生成离线 HTML',
    'cad': 'CadQuery/OCP 实体、消隐投影及三维网格',
    'step': '可用 STEP 后端导出并回读核验',
    'pythonocc': '强制 OCC.Core / pythonocc，禁止回退为 OCP',
}


def _versions():
    versions = {}
    for package in ('cadquery', 'cadquery-ocp', 'numpy', 'matplotlib', 'fonttools', 'pythonocc-core'):
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = None
            # Conda's pythonocc-core has no pip dist-info. Read its installed
            # package record without importing a possibly broken native module.
            for record_path in (Path(sys.prefix)/'conda-meta').glob(package+'-*.json'):
                try:
                    record = json.loads(record_path.read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    continue
                if (record.get('name') == package and isinstance(record.get('version'), str)
                        and record['version']):
                    versions[package] = record['version']
                    break
    return versions


def _probe_basic(directory):
    from interactive_lesson import write_lesson
    lesson = {
        'version': 1, 'title': '环境检查', 'subtitle': '只验证已知边的离线导出',
        'scene': {'version': 1, 'title': '已知边', 'width': 640, 'height': 480,
                  'elements': [{'id': 'edge', 'type': 'polyline', 'layer': 'given',
                                'stage': 0, 'view': 'front', 'points': [[40, 60], [200, 60]]}]},
        'steps': [{'id': 'known', 'stage': 0, 'disclosure': 'given',
                   'title': '观察已知边', 'description': '标准库导出检查。'}],
        'views': {'front': {'label': '主视', 'bounds': [20, 20, 300, 200]}},
        'timeline': {'version': 1, 'actions': [
            {'id': 'observe-edge', 'stage': 0, 'kind': 'observe', 'targets': [],
             'sources': ['edge'], 'title': '观察已知边', 'description': '标准库导出检查。',
             'duration_ms': 500, 'hold_ms': 200, 'disclosure': 'given'}]},
    }
    output = directory/'basic.html'
    write_lesson(lesson, output, mode='exercise')
    html = output.read_text(encoding='utf-8')
    if '<svg' not in html or 'lesson-data' not in html or len(html) < 1000:
        raise RuntimeError('Generated HTML did not contain the drawing and lesson data')
    return {'html_bytes': output.stat().st_size, 'third_party_packages_required': False}


def _probe_cad(directory):
    import cadquery as cq
    from cad_projection import project_shape
    from mesh_export import mesh_from_shape
    shape = cq.Workplane('XY').box(2, 3, 4).val()
    if not shape.isValid() or len(shape.Solids()) != 1 or not math.isclose(shape.Volume(), 24, rel_tol=1e-9):
        raise RuntimeError('CadQuery did not construct the expected valid 24 mm³ solid')
    projection = project_shape(shape, 'front')
    mesh = mesh_from_shape(shape)
    if not projection['visible'] or mesh['triangle_count'] <= 0:
        raise RuntimeError('The solid did not produce visible projection paths and a mesh')
    return {'backend': 'ocp', 'solid_count': 1, 'volume_mm3': shape.Volume(),
            'visible_projection_paths': len(projection['visible']),
            'triangle_count': mesh['triangle_count']}


def _probe_step(directory, backend):
    from step_export import Kernel, export_step
    kernel = Kernel(backend)
    prim = importlib.import_module(kernel.prefix+'.BRepPrimAPI')
    shape = prim.BRepPrimAPI_MakeBox(2, 3, 4).Shape()
    report = export_step(shape, directory/'box.step', backend=kernel.backend,
                         source_mode='dimensioned', expected_solids=1)
    if report['status'] != 'passed' or not math.isclose(report['after']['volume_mm3'], 24, rel_tol=1e-9):
        raise RuntimeError('STEP round-trip did not preserve the expected valid 24 mm³ solid')
    return {'backend': kernel.backend, 'round_trip_status': report['status'],
            'solid_count': report['after']['solid_count'],
            'volume_mm3': report['after']['volume_mm3'],
            'bbox_max_error_mm': report['bbox_max_error_mm'],
            'volume_relative_error': report['volume_relative_error']}


def _worker(capability, report_path):
    result = {'description': DESCRIPTIONS[capability], 'status': 'failed'}
    try:
        with tempfile.TemporaryDirectory(prefix='drawing-probe-') as temporary:
            directory = Path(temporary)
            if capability == 'basic':
                checks = _probe_basic(directory)
            elif capability == 'cad':
                checks = _probe_cad(directory)
            else:
                checks = _probe_step(directory, 'pythonocc' if capability == 'pythonocc' else 'auto')
        result.update(status='passed', checks=checks)
    except Exception as exc:
        result['error'] = {'type': type(exc).__name__, 'message': str(exc)}
    result['versions'] = _versions()
    Path(report_path).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return 0


def _run_probe(capability, directory):
    report_path = directory/(capability+'.json')
    command = interpreter_command(Path(__file__).resolve(), '--_probe', capability,
                                  '--_report', report_path)
    try:
        process = subprocess.run(command, text=True, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, timeout=60)
        if process.returncode != 0 or not report_path.is_file():
            raise RuntimeError(f'Probe process exited with code {process.returncode}; '
                               +(process.stderr.strip()[-1600:] or 'no result was written'))
        result = json.loads(report_path.read_text(encoding='utf-8'))
        if result.get('status') not in ('passed', 'failed'):
            raise RuntimeError('Probe produced an invalid status')
        return result
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        return {'description': DESCRIPTIONS[capability], 'status': 'failed',
                'error': {'type': type(exc).__name__, 'message': str(exc)}}


def _command(args):
    if os.name == 'nt':
        # PowerShell call operator; no Activate.ps1 or execution-policy change.
        return '& '+' '.join("'"+str(arg).replace("'", "''")+"'" for arg in args)
    return shlex.join(map(str, args))


def check_environment(required=('basic',)):
    required = list(dict.fromkeys(required))
    if not required or any(item not in CAPABILITIES for item in required):
        raise ValueError('required capabilities must be basic, cad, step, or pythonocc')
    with tempfile.TemporaryDirectory(prefix='drawing-environment-') as temporary:
        directory = Path(temporary)
        with ThreadPoolExecutor(max_workers=len(CAPABILITIES)) as pool:
            values = list(pool.map(lambda capability: _run_probe(capability, directory), CAPABILITIES))
    capabilities = dict(zip(CAPABILITIES, values))
    return {
        'version': 1,
        'status': 'passed' if all(capabilities[name]['status']=='passed' for name in required) else 'failed',
        'required': required,
        'environment': {'python_executable': sys.executable, 'python_version': platform.python_version(),
                        'interpreter_flags': interpreter_command()[1:],
                        'platform': platform.platform(), 'machine': platform.machine(),
                        'prefix': sys.prefix, 'base_prefix': sys.base_prefix,
                        'virtual_environment': sys.prefix != sys.base_prefix,
                        'conda_environment': (Path(sys.prefix)/'conda-meta').is_dir(),
                        'user_site_enabled': site.ENABLE_USER_SITE},
        'capabilities': capabilities,
        'installation': {
            'cad_commands': [_command([sys.executable, '-m', 'pip', 'install', '-r', SKILL_ROOT/'requirements.txt'])],
            'pythonocc_commands': ['conda create -n drawing-pyocc -c conda-forge python=3.12 pythonocc-core=8.0.1.2',
                                   'conda run -n drawing-pyocc python '+_command([Path(__file__).resolve(), '--require', 'pythonocc'])
                                   if os.name != 'nt' else
                                   "conda run -n drawing-pyocc python '"+str(Path(__file__).resolve()).replace("'", "''")+"' --require pythonocc"],
            'guide': str(SKILL_ROOT/'references/runtime-setup.md'),
            'note': 'CadQuery/OCP 与 pythonocc 是独立能力；一个通过不能证明另一个通过。',
        },
        'scope': 'Actual export/model/projection/mesh/STEP smoke checks; not browser, drawing-answer, or untested-platform certification.',
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--require', choices=CAPABILITIES, action='append',
                        help='Required capability; repeat to require several (default: basic)')
    parser.add_argument('--json', type=Path, help='Write the complete JSON report to this file')
    parser.add_argument('--_probe', choices=CAPABILITIES, help=argparse.SUPPRESS)
    parser.add_argument('--_report', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args._probe:
        if args._report is None:
            parser.error('internal probe requires a report path')
        return _worker(args._probe, args._report)
    report = check_environment(args.require or ('basic',))
    print(f"Python: {report['environment']['python_version']} ({sys.executable})")
    for name, result in report['capabilities'].items():
        marker = '通过' if result['status']=='passed' else '未就绪'
        print(f"[{marker}] {name}: {result['description']}")
        if result['status'] != 'passed':
            error = result['error']
            print(f"  {error['type']}: {error['message']}")
    print('必需能力: '+', '.join(report['required'])+' → '+('通过' if report['status']=='passed' else '未通过'))
    if any(report['capabilities'][name]['status'] != 'passed' for name in ('cad', 'step')):
        print('安装 CadQuery/OCP 生成依赖:')
        for command in report['installation']['cad_commands']:
            print('  '+command)
    if 'pythonocc' in report['required'] and report['capabilities']['pythonocc']['status'] != 'passed':
        print('需要独立 pythonocc 环境（须先安装 conda；OCP 通过不代表 pyocc 通过）:')
        for command in report['installation']['pythonocc_commands']:
            print('  '+command)
    if args.json:
        try:
            args.json.parent.mkdir(parents=True, exist_ok=True)
            args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        except OSError as exc:
            print(f'无法写入 JSON 报告: {exc}', file=sys.stderr)
            return 2
        print('JSON: '+str(args.json.resolve()))
    return 0 if report['status']=='passed' else 2


if __name__ == '__main__':
    raise SystemExit(main())
