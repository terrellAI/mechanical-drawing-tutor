"""Unified offline command line for the mechanical drawing tutor."""
import ast
from contextvars import ContextVar
import webbrowser
from pathlib import Path
import os
import runpy
import subprocess
import sys

# Keep isolated Python (-I / -P) usable as well.
SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
from release_support import original_tree, read_manifest, META


def is_command(path, raw):
    if path.name in ('drawing.py','test_all.py'):
        return False
    if path.suffix=='.js' or (path.suffix=='.py' and path.stem.startswith('test_')):
        return True
    if path.suffix!='.py':
        return False
    return any(isinstance(node,ast.If) and isinstance(node.test,ast.Compare)
               and isinstance(node.test.left,ast.Name) and node.test.left.id=='__name__'
               and any(isinstance(arg,ast.Constant) and arg.value=='__main__'
                       for arg in node.test.comparators) for node in ast.parse(raw).body)


def command_names(root):
    """List real commands and tests without unpacking a course."""
    if (root / META).is_file():
        return sorted(read_manifest(root)[0]['commands'])
    return sorted(p.name for p in (root/'scripts').iterdir()
                  if p.is_file() and is_command(p,p.read_bytes()))


BROWSER_DISABLED = 'MECHANICAL_DRAWING_NO_BROWSER'
_result = ContextVar('drawing_result', default=None)


def course_home():
    root = Path(os.environ.get('DRAWING_INSTALLED_DIRECTORY', SCRIPTS.parent))
    return root / 'assets' / 'builtin' / 'index.html'


def open_html(path):
    """Request a tab on the desktop that owns the file, preserving spaces and Unicode."""
    path = Path(path).expanduser().resolve()
    if not path.is_file() or path.suffix.lower() not in ('.html', '.htm'):
        raise ValueError(f'找不到可打开的 HTML：{path}')
    uri = path.as_uri()
    try:
        accepted = webbrowser.open_new_tab(uri)
    except (OSError, webbrowser.Error):
        accepted = False
    if accepted:
        print(f'已向默认浏览器请求打开：{uri}', file=sys.stderr)
    else:
        print(f'当前环境未能自动打开浏览器，请手动打开 HTML：{path}', file=sys.stderr)
    return accepted


def present_html(path):
    """Report the primary output only after this command has succeeded."""
    selection = _result.get()
    if selection is not None:
        selection.append(Path(path))
    elif os.environ.get(BROWSER_DISABLED) != '1':
        open_html(path)


def dispatch(arguments=None):
    args = list(sys.argv[1:] if arguments is None else arguments)
    quiet = bool(args and args[0] == '--no-open')
    if quiet:
        args = args[1:]
    if args[:1] == ['open-html']:
        if len(args) > 2:
            raise SystemExit('Usage: python scripts/drawing.py open-html [PATH]')
        target = Path(args[1]) if len(args) == 2 else course_home()
        if not quiet and os.environ.get(BROWSER_DISABLED) != '1':
            return 0 if open_html(target) else 1
        return 0
    if not args or any(flag in args for flag in ('-h', '--help', '--list')):
        return run_command(args)
    selection = []
    token = _result.set(selection)
    previous = os.environ.get(BROWSER_DISABLED)
    # Subprocesses belong to this task. The outermost caller owns its one tab.
    os.environ[BROWSER_DISABLED] = '1'
    try:
        try:
            status = run_command(args)
        except SystemExit as exc:
            if exc.code not in (None, 0):
                raise
            status = 0
    finally:
        _result.reset(token)
        if previous is None:
            os.environ.pop(BROWSER_DISABLED, None)
        else:
            os.environ[BROWSER_DISABLED] = previous
    if status == 0 and not quiet and previous != '1':
        present_html(selection[0] if selection else course_home())
    return status


def run_command(args):
    root = SCRIPTS.parent
    names = command_names(root)
    if not args or args[0] in ('--help', '-h', '--list'):
        print("Usage: python scripts/drawing.py [--no-open] TOOL [arguments...]")
        print("       python scripts/drawing.py open-html [PATH]")
        print("       python scripts/drawing.py test-python [unittest options]")
        print("       python scripts/drawing.py test-js")
        print("Tools (Python names also work without .py):")
        print("\n".join(names))
        return 0
    command = args.pop(0)
    if command in ('test-js', 'test-python'):
        scripts = original_tree(root) / 'scripts'
        if command == 'test-python':
            return subprocess.call([sys.executable, '-B', '-m', 'unittest', 'discover',
                                    '-s', str(scripts), *args])
        if args:
            raise SystemExit('test-js accepts no arguments; select a named test for individual options')
        for test in sorted(scripts.glob('test_*.js')):
            result = subprocess.call(['node', str(test)])
            if result:
                return result
        return 0
    name = command if command in names else command + '.py'
    if name not in names:
        raise SystemExit('Unknown tool: '+command+' (use --list)')
    scripts = original_tree(root) / 'scripts'
    tool = scripts / name
    if tool.suffix == '.js':
        return subprocess.call(['node', str(tool), *args])
    if (root / META).is_file():
        os.environ['DRAWING_INSTALLED_DIRECTORY'] = str(root)
        if name == 'portable_resources.py' and not any(arg=='--root' or arg.startswith('--root=') for arg in args):
            args.extend(['--root',str(root)])
    if name.startswith('test_'):
        return subprocess.call([sys.executable, '-B', '-m', 'unittest', name[:-3], *args], cwd=scripts)
    sys.path.insert(0, str(scripts))
    sys.argv = [str(tool), *args]
    runpy.run_path(str(tool), run_name='__main__')
    return 0


if __name__ == '__main__':
    sys.modules['drawing'] = sys.modules[__name__]
    raise SystemExit(dispatch())
