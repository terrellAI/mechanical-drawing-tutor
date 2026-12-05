"""Read and verify an offline release. Python is only needed for native authoring tools."""
from __future__ import annotations

import argparse
import ast
import base64
import hashlib
import json
import lzma
import os
from pathlib import Path, PurePosixPath
import shutil
import sys
import tempfile

MAX_ZIP = 3_000_000
MAX_FILE = 10_000_000
MAX_TOTAL = 30_000_000
META = 'assets/offline/release.json'
DATA = 'assets/offline/data.js'
PREFIX = 'globalThis.DrawingRelease='
ROOT = Path(__file__).resolve().parents[1]

# Release builds inject this after the module docstring and any future imports.
# The native code remains readable on disk. The authoring export removes it verbatim.
PRELUDE = b"""
# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
"""


def source_path(filename):
    physical=Path(filename).resolve()
    original=original_tree(physical.parents[1])/'scripts'/physical.name
    sys.path.insert(0,str(original.parent))
    return str(original)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def relative(name):
    path = PurePosixPath(name)
    if path.is_absolute() or not path.parts or any(x in ('', '.', '..') or ':' in x or '\\' in x for x in path.parts) or str(path)!=name:
        raise ValueError('Invalid release path: '+name)
    return name


def check_bytes(data, record, name):
    if len(data)!=record[0] or sha(data)!=record[1]:
        raise ValueError('File checksum mismatch: '+name)


def read_manifest(root):
    meta=(root/META).read_bytes()
    manifest=json.loads(meta)
    if manifest['version'] not in (1,2):
        raise ValueError('Unsupported release version')
    total=0
    for name,record in manifest['physical'].items():
        path=root/relative(name)
        if path.is_symlink() or not path.is_file() or path.stat().st_size>=MAX_FILE:
            raise ValueError('Missing or oversized release file: '+name)
        data=path.read_bytes()
        check_bytes(data,record,name)
        total+=len(data)
    if total+len(meta)>MAX_TOTAL:
        raise ValueError('Unpacked release exceeds project budget')
    return manifest,sha(meta)


def data(root):
    text=(root/DATA).read_text(encoding='utf-8').strip()
    if not text.startswith(PREFIX) or not text.endswith(';'):
        raise ValueError('Invalid release data wrapper')
    obj=json.loads(text[len(PREFIX):-1])
    return {k:lzma.decompress(base64.b64decode(v,validate=True)) for k,v in obj.items()}


def recover(root, dest, manifest):
    encoded=data(root)
    from release_catalog import decode_catalog
    bundle=decode_catalog(encoded['data'])
    originals=manifest['original']
    pages=bundle['catalog']['pages']
    offsets=manifest.get('js_offsets',{})
    py_sources={}
    combined=b''
    if manifest['version']==2:
        body=ast.parse((root/'scripts/modules.py').read_bytes()).body
        if len(body)!=2 or not isinstance(body[1],ast.Assign) or body[1].targets[0].id!='SOURCES':
            raise ValueError('Invalid merged Python source table')
        py_sources=ast.literal_eval(body[1].value)
        if not isinstance(py_sources,dict) or not set(py_sources).issubset(originals):
            raise ValueError('Unknown Python module in source table')
        combined=(root/'scripts/test_suite.js').read_bytes()
    for name,record in originals.items():
        relative(name)
        if name in pages: continue
        if name in py_sources:
            raw=py_sources[name].encode('utf-8')
        elif name in offsets:
            start,shebang=offsets[name]
            if type(start) is not int or start<0 or start+record[0]>len(combined):
                raise ValueError('Invalid module source offset: '+name)
            raw=combined[start:start+record[0]]
            if shebang:
                if not raw.startswith(b'//'): raise ValueError('Damaged Node test header: '+name)
                raw=b'#!'+raw[2:]
        elif name in bundle.get('sources',{}): raw=bundle['sources'][name].encode()
        else:
            raw=(root/name).read_bytes()
            if name in manifest.get('wrapped',[]):
                if raw.count(PRELUDE)!=1:raise ValueError('Missing authoring preamble: '+name)
                raw=raw.replace(PRELUDE,b'',1)
        check_bytes(raw,record,name)
        target=dest/name
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(raw)
    # Run the shipped source against its own clean, offline staging tree.
    sys.path.insert(0,str(dest/'scripts'))
    try:
        from release_geometry import GeometryArchive
        from offline_pages import CourseReader
        reader=CourseReader(bundle['catalog'],GeometryArchive(encoded['geometry']))
        for name in pages:
            raw=reader.html(name)
            check_bytes(raw,originals[name],name)
            target=dest/relative(name)
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(raw)
    finally:
        sys.path.remove(str(dest/'scripts'))


def original_tree(root=ROOT):
    root=Path(root).resolve()
    if not (root/META).is_file(): return root
    manifest,stamp=read_manifest(root)
    parent=Path(tempfile.gettempdir())/('mechanical-drawing-'+str(getattr(os,'getuid',lambda:'user')()))
    parent.mkdir(mode=0o700,exist_ok=True)
    final=parent/stamp
    if final.is_dir():
        if all((final/relative(n)).is_file() and sha((final/n).read_bytes())==r[1] for n,r in manifest['original'].items()):
            return final
        # Keep existing readers safe. Rebuild corrupt caches in another private directory.
        final=Path(tempfile.mkdtemp(prefix=stamp+'-repair-',dir=parent))
        recover(root,final,manifest)
        return final
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        stage=Path(tmp)/'tree';stage.mkdir()
        import subprocess
        subprocess.run([sys.executable,'-B','-S',str(root/'scripts/release_support.py'),'--hydrate',str(stage)],check=True)
        try:stage.rename(final)
        except OSError:
            if not final.is_dir():raise
    return final


def execute(namespace):
    file=Path(namespace['__file__']).resolve()
    original=original_tree(file.parents[1])/'scripts'/file.name
    if file.name.startswith('test_'):
        return execute_test(namespace,original,file)
    sys.path.insert(0,str(original.parent))
    namespace['__file__']=str(original)
    exec(compile(original.read_bytes(),str(original),'exec'),namespace)


def execute_test(namespace, original, physical):
    # Launching a test file directly still uses its ordinary __main__ entry.
    import sys
    if namespace['__name__'] == '__main__':
        namespace['__file__'] = str(original)
        sys.path.insert(0,str(original.parent))
        exec(compile(original.read_bytes(),str(original),'exec'),namespace)
        return
    # Functions and module constants keep resolving resources in the restored tree.
    # unittest.discover inspects the public module's origin in the physical tree.
    state = dict(namespace, __file__=str(original))
    previous_path = sys.path.copy()
    previous_modules = set(sys.modules)
    sys.path.insert(0,str(original.parent))
    try:
        exec(compile(original.read_bytes(),str(original),'exec'),state)
    finally:
        sys.path[:] = previous_path
        # Some test files use sibling tests as fixtures. Let discovery import those
        # siblings through their own physical entrypoints after the fixture is loaded.
        for name in set(sys.modules) - previous_modules:
            if name.startswith('test_') and getattr(sys.modules[name],'__file__',None) == str(original.with_name(name+'.py')):
                del sys.modules[name]
    namespace.update((k,v) for k,v in state.items() if not k.startswith('__'))

def main():
    parser=argparse.ArgumentParser(description='Verify and open the complete authoring tree offline.')
    parser.add_argument('--restore',type=Path)
    parser.add_argument('--hydrate',type=Path,help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.hydrate:
        manifest,_=read_manifest(ROOT);recover(ROOT,args.hydrate,manifest);return
    source=original_tree()
    if args.restore:
        shutil.copytree(source,args.restore)
    else:print(source)


if __name__=='__main__':main()
