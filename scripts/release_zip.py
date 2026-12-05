"""Build or validate a single offline distribution ZIP, including all teaching pages."""
from __future__ import annotations

import argparse
import ast
import subprocess
import sys
import base64
from collections import Counter
import hashlib
from html import escape
from html.parser import HTMLParser
import json
import lzma
import os
from pathlib import Path
import posixpath
import re
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from offline_pages import CourseWriter, dump, validate_model_pool
from release_geometry import GeometryBuilder, GeometryArchive
from release_support import MAX_FILE, MAX_TOTAL, MAX_ZIP, DATA, META, PREFIX, PRELUDE, ROOT, recover, read_manifest, relative, sha
from portable_resources import ACCEPTED_SUFFIXES, export_xiaohongshu
from release_rules import main as compile_rules, accelerated
from release_catalog import encode_catalog, decode_catalog
from release_support import data as release_data


def record(raw):
    return [len(raw),sha(raw)]


def armor(raw):
    return base64.b64encode(lzma.compress(raw, preset=9|lzma.PRESET_EXTREME)).decode()


def python_entry():
    return b'''# The original module is stored losslessly in the local offline course archive.
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0,str(_Path(__file__).resolve().parent))
from release_support import execute as _execute
_execute(globals())
'''


def readable_script(raw):
    tree=ast.parse(raw.decode())
    end=0
    if tree.body and isinstance(tree.body[0],ast.Expr) and isinstance(tree.body[0].value,ast.Constant) and isinstance(tree.body[0].value.value,str):
        end=tree.body[0].end_lineno
    for node in tree.body:
        if isinstance(node,ast.ImportFrom) and node.module=='__future__':end=node.end_lineno
    lines=raw.splitlines(keepends=True)
    if lines and lines[0].startswith(b'#!'):end=max(1,end)
    if PRELUDE in raw:raise ValueError('Input already contains release preamble')
    return b''.join(lines[:end])+PRELUDE+b''.join(lines[end:])


def node_entry():
    return b'''/* Run the original test against the fully restored offline course files. */
const path = require('node:path'), proc = require('node:child_process');
const py = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
const root = proc.execFileSync(py, [path.join(__dirname,'release_support.py')], {encoding:'utf8'}).trim();
const file = path.join(root,'scripts',path.basename(__filename));
if (require.main === module) {
  const result = proc.spawnSync(process.execPath,[file,...process.argv.slice(2)],{stdio:'inherit'});
  if(result.error) throw result.error;
  process.exitCode = result.status === null ? 1 : result.status;
} else { module.exports = require(file); }
'''


def page_entry(name):
    base=posixpath.relpath('assets/offline',posixpath.dirname(name))
    scripts=('xz.js','catalog.js','geometry.js','engine.js','rule-runtime.js','rule-worker.js','data.js','open-course.js')
    tags=''.join('<script src="'+base+'/'+s+'"'+(' data-page="'+escape(name)+'"' if s=='open-course.js' else '')+'></script>' for s in scripts)
    return ('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>机械制图学习助手</title><style>body{font:16px system-ui,sans-serif;background:#f5f5f7;color:#1d1d1f;margin:3em}</style>'
            '<p id="loading" role="status">正在打开本地课件…</p>'+tags+'</html>').encode()


def require_zip_size(size):
    if size>MAX_ZIP: raise ValueError(f'ZIP {size:,} bytes exceeds {MAX_ZIP:,}')


class ReleaseHtml(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags=set()

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)


def unique_keys(pairs):
    result=dict(pairs)
    if len(result)!=len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def reject_constant(value):
    raise ValueError("invalid JSON constant: "+value)


def check_format(name, raw):
    suffix=Path(name).suffix
    if suffix not in ACCEPTED_SUFFIXES:
        raise ValueError("Unsupported release member format: "+name)
    text=raw.decode("utf-8-sig")
    if chr(0) in text or not text.strip():
        raise ValueError("Empty or binary release member: "+name)
    if suffix==".py":
        compile(text,name,"exec")
    elif suffix==".json":
        json.loads(text,object_pairs_hook=unique_keys,parse_constant=reject_constant)
    elif suffix==".html":
        html=ReleaseHtml()
        html.feed(text)
        html.close()
        if "html" not in html.tags or not {"script","body"} & html.tags:
            raise ValueError("Incomplete HTML document: "+name)
    elif suffix==".js":
        subprocess.run(["node","--check","--input-type=commonjs"],input=text,
                       encoding="utf-8",check=True,capture_output=True)


def check_shared_data_members(root, members, catalog):
    """A distributed course may only load the shared, local data file."""
    for page in catalog['pages']:
        relative(page)
        if (root/page).read_bytes()!=page_entry(page):
            raise ValueError('Offline course must use the shared data file: '+page)
    for name in members:
        path=Path(name)
        if path.parts[0] not in ('assets','examples') or path.suffix not in ('.js','.json','.txt'):
            continue
        data_dirs={'model','models','mesh','meshes','step','steps'}
        stem=path.stem.lower()
        sidecar=any(folder.lower() in data_dirs for folder in path.parts[1:-1])
        sidecar=sidecar or stem in data_dirs or re.search(r'(?:[-_.](?:model|mesh|step)|(?:model|mesh|step)[-_.]?\d+)$',stem)
        if sidecar:
            raise ValueError('Per-model or per-mesh sidecar in release: '+name)
        if path.suffix=='.js' and name!=DATA:
            if re.search(rb'(?:globalThis\.)?DrawingRelease\s*=\s*\{',(root/name).read_bytes()):
                raise ValueError('Duplicate shared model data: '+name)
        if path.suffix=='.json':
            stack=[json.loads((root/name).read_text(encoding='utf-8'))]
            while stack:
                item=stack.pop()
                if isinstance(item,dict):
                    if {'positions','normals','edge_positions'}<=item.keys() or (
                            'model3d' in item and isinstance(item['model3d'],dict)):
                        raise ValueError('Inline runtime model outside shared data: '+name)
                    stack.extend(item.values())
                elif isinstance(item,list):
                    stack.extend(item)


def validate_archive(archive, destination, *, restore=True, browser=None, audit_output=None):
    size=archive.stat().st_size
    require_zip_size(size)
    with ZipFile(archive) as z:
        entries=z.infolist()
        if len({i.filename for i in entries})!=len(entries):raise ValueError('Duplicate ZIP member')
        if any(i.file_size >= MAX_FILE or i.is_dir() or (i.external_attr>>16)&0o170000==0o120000 for i in entries):
            raise ValueError('Invalid member or single-file budget exceeded')
        if sum(i.file_size for i in entries)>MAX_TOTAL: raise ValueError('Unpacked project budget exceeded')
        for i in entries:
            relative(i.filename)
            check_format(i.filename,z.read(i))
        if z.testzip() is not None:raise ValueError('ZIP CRC failed')
        z.extractall(destination)
    manifest,_=read_manifest(destination)
    if set(manifest['physical'])|{META} != {i.filename for i in entries}:raise ValueError('ZIP member inventory mismatch')
    streams=release_data(destination)
    if set(streams)!={'data','geometry'}:
        raise ValueError('Release must contain one catalog and one geometry stream')
    catalog=decode_catalog(streams['data'])['catalog']
    check_shared_data_members(destination,manifest['physical'],catalog)
    pools=validate_model_pool(catalog,GeometryArchive(streams['geometry']))
    if restore:
        with tempfile.TemporaryDirectory() as tmp:
            tmp=Path(tmp);source=tmp/'source';source.mkdir()
            recover(destination,source,manifest)
            subprocess.run([sys.executable,'-B','-S',str(source/'scripts/verify_installation.py'),
                            '--builtin-only','--out',str(tmp/'checked')],check=True,
                            stdout=subprocess.DEVNULL)
            if browser:
                output=audit_output or tmp/'browser.json'
                subprocess.run([sys.executable,'-B',str(source/'scripts/check_release_browser.py'),
                                str(destination),str(output),'--reference',str(source),
                                '--browser',str(browser)],check=True)
    return dict(zip_bytes=size,zip_sha256=sha(archive.read_bytes()),files=len(entries),
                expanded_bytes=sum(i.file_size for i in entries),html=manifest['pages'],case_counts=manifest['counts'],shared_data=pools)


def build(root, archive):
    root=root.resolve(); archive=archive.resolve()
    if archive.is_relative_to(root):raise ValueError('Choose an output outside the source tree')
    archive.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=archive.parent) as tmp:
        work=Path(tmp)
        dist=work/'source'
        export_xiaohongshu(dist, root=root)
        geometry=GeometryBuilder()
        writer=CourseWriter(geometry)
        course_paths=sorted([*(dist/'assets/builtin').glob('*.html'),*(dist/'examples').glob('*.html')],
                            key=lambda p:('ch5_ch6' in p.name,p.name))
        for path in course_paths:writer.page(dist,path)
        originals={};physical={};sources={};wrapped=[]
        rules_path=work/'rules.py'
        compile_rules(dist/'scripts',rules_path)
        rules=accelerated(rules_path.read_text()+'\n'+(dist/'assets/offline/classic-rules.txt').read_text())
        runtime=(dist/'assets/offline/rule-runtime.js').read_text()
        module=runtime+'\nexport { createLessonRuntime };\n'
        counts={}
        # Counts are obtained from source catalogs, independently of the public launcher.
        from offline_pages import DATA as script_block
        for name,p in writer.catalog['pages'].items():
            if p[0]=='course':counts[name]=len(json.loads(script_block.search(p[1])[3])['cases'])
            elif p[0]=='chapter':
                data=writer.catalog['chapters'][p[2]]
                counts[name]=len(data.get('cases',data.get('stages',[])))
            else:counts[name]=1
        for f in sorted(dist.rglob('*')):
            if not f.is_file() or '__pycache__' in f.parts:continue
            name=f.relative_to(dist).as_posix()
            raw=f.read_bytes();originals[name]=record(raw)
            if name in writer.catalog['pages']:
                raw=page_entry(name)
            elif name.startswith('scripts/') and f.suffix=='.py' and name not in ('scripts/release_support.py','scripts/release_zip.py','scripts/size_budget.py','scripts/release_catalog.py'):
                if f.name.startswith('test_'):
                    sources[name]=raw.decode();raw=python_entry()
                else:
                    wrapped.append(name);raw=readable_script(raw)
            elif name.startswith('scripts/test_') and f.suffix=='.js':
                sources[name]=raw.decode(); raw=node_entry()
            physical[name]=raw
        standalone={n:(dist/'assets/offline'/n).read_text() for n in ('xz.js','catalog.js','geometry.js','rule-runtime.js','rule-worker.js','open-course.js')}
        payload={'sources':sources,'rules':rules,'module':module,'catalog':writer.catalog,'standalone':standalone}
        packed={'data':armor(encode_catalog(payload)),'geometry':armor(geometry.finish())}
        physical[DATA]=(PREFIX+dump(packed)+';\n').encode()
        manifest={'version':1,'limits':[MAX_FILE,MAX_TOTAL,MAX_ZIP],
                  'pages':[p.relative_to(dist).as_posix() for p in course_paths],'counts':counts,
                  'original':originals,'wrapped':wrapped,'physical':{k:record(v) for k,v in physical.items()}}
        physical[META]=dump(manifest).encode()
        out=work/'release.zip'
        with ZipFile(out,'w') as z:
            for name,data in sorted(physical.items()):
                info=ZipInfo(name,(2020,1,1,0,0,0));info.external_attr=0o100644<<16
                z.writestr(info,data,compress_type=ZIP_DEFLATED,compresslevel=9)
        report=validate_archive(out,work/'checked')
        os.replace(out,archive)
        return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['build','verify']);p.add_argument('archive',type=Path)
    p.add_argument('--root',type=Path,default=ROOT)
    p.add_argument('--browser',type=Path,help='Browser executable for a full offline file:// audit of the extracted ZIP')
    p.add_argument('--report',type=Path,help='Write the detailed browser audit outside the release directory')
    args=p.parse_args()
    if args.action=='build' and (args.browser or args.report):
        p.error('Use verify --browser after building the final ZIP')
    if args.report and not args.browser:p.error('--report requires --browser')
    if args.action=='build':
        from release_support import original_tree
        report=build(original_tree(args.root),args.archive)
    else:
        with tempfile.TemporaryDirectory() as tmp:report=validate_archive(args.archive,Path(tmp),browser=args.browser,audit_output=args.report)
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
