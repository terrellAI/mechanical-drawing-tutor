"""Unified offline command line for the mechanical drawing tutor."""
import ast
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


def dispatch(arguments=None):
    args = list(sys.argv[1:] if arguments is None else arguments)
    root = SCRIPTS.parent
    names = command_names(root)
    if not args or args[0] in ('--help', '-h', '--list'):
        print("Usage: python scripts/drawing.py TOOL [arguments...]")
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
    raise SystemExit(dispatch())
