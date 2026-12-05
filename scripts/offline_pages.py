"""Lossless offline course catalog. Every source HTML is checked before release."""
from __future__ import annotations

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE

import base64
import copy
import gzip
import hashlib
import json
import re
import struct
import zlib
from functools import lru_cache
from pathlib import Path

from release_classic import seed as classic_seed, expand as classic_expand
from release_seeds import composite_seed

DATA = re.compile(r'(<script\b[^>]*\bid="(course|chapter|lesson)-data"[^>]*>)(.*?)(</script>)', re.S)
TOKEN = re.compile(r'@offline\((\d+),([0-9a-f]{20})\)')
MESH_KEYS = ('positions','normals','edge_positions')


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def safe(value):
    return (dump(value).replace('&',r'\u0026').replace('<',r'\u003c').replace('>',r'\u003e')
            .replace('\u2028',r'\u2028').replace('\u2029',r'\u2029'))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def insert_table(table, indices, item):
    key = digest(dump(item).encode())
    if key not in indices:
        indices[key] = len(table)
        table.append(item)
    return indices[key]


def embed(raw, header):
    compressor = zlib.compressobj(9, wbits=-15)
    body = compressor.compress(raw) + compressor.flush()
    end = struct.pack('<II', zlib.crc32(raw), len(raw))
    return base64.b64encode(bytes.fromhex(header) + body + end).decode()


class CourseWriter:
    def __init__(self, geometry):
        self.geometry = geometry
        self.catalog = {k:[] for k in ('shells','models','seeds','lessons','chapters')}
        self.catalog['pages'] = {}
        self.indices = {k:{} for k in ('shells','models','seeds')}
        self.documents = {}
        self.classic_ids = {}
        self.section_inputs = {}

    def intern(self, name, data):
        return insert_table(self.catalog[name], self.indices[name], data)

    def model(self, value):
        model = dict(value)
        if all(k in model for k in MESH_KEYS):
            mesh_id = self.geometry.add_mesh(model)
            for key in MESH_KEYS:
                model[key] = ['@mesh',mesh_id,key]
        step = model.get('step_attachment')
        if step and 'base64' in step:
            step = dict(step)
            raw = base64.b64decode(step['base64'], validate=True)
            if digest(raw) != step['sha256']:
                raise ValueError('STEP checksum mismatch')
            step['base64'] = ['@step', self.geometry.add_step(raw)]
            model['step_attachment'] = step
        return self.intern('models', model)

    def lesson(self, text, section=None, target=None):
        key = digest(text.encode())
        if key in self.documents:
            return self.documents[key]
        part = DATA.search(text)
        if not part or part[2] != 'lesson':
            raise ValueError('Missing lesson data')
        shell_id = self.intern('shells',[text[:part.start(3)],text[part.end(3):]])
        obj = json.loads(part[3])
        model_id = self.model(obj['model3d'])
        if section and target:
            if target == 'iso':
                seed_id = self.intern('seeds',composite_seed(obj))
                self.section_inputs[section] = seed_id
            recipe = ['composite',self.section_inputs[section],section,target]
        elif 'projection_contract' in obj:
            recipe = ['classic',classic_seed(obj)]
        else:
            recipe = ['raw',{k:v for k,v in obj.items() if k != 'model3d'}]
        idx = len(self.catalog['lessons'])
        self.catalog['lessons'].append([shell_id,model_id,list(obj),recipe,key])
        self.documents[key] = idx
        return idx

    def chapter(self, item):
        for stage in item.get('stages', []):
            if 'mesh' in stage:
                stage['mesh'] = ['@model',self.model(stage['mesh'])]
        for row in item.get('cases', []):
            if 'original' in row:
                packed = base64.b64decode(row['original'],validate=True)
                ix = self.lesson(gzip.decompress(packed).decode())
                row['original'] = f'@offline({ix},{packed[:10].hex()})'
        self.catalog['chapters'].append(item)
        return len(self.catalog['chapters'])-1

    def page(self, root, path):
        name = path.relative_to(root).as_posix()
        text = path.read_text(encoding='utf-8')
        part = DATA.search(text)
        if not part:
            return
        data = json.loads(part[3])
        style = part[2]
        if style == 'course':
            is_composite = 'composite' in name and any(x['id'].endswith('-iso') for x in data['cases'])
            for row in data['cases']:
                encoded = row['document']
                if row.get('document_encoding') != 'gzip-base64':
                    raise ValueError('Unsupported source course encoding')
                packed = base64.b64decode(encoded, validate=True)
                doc = gzip.decompress(packed)
                if digest(doc) != row['document_sha256']:
                    raise ValueError(row['id'] + ' original lesson checksum')
                idx = self.lesson(doc.decode(), row.get('section') if is_composite else None,
                                  row['id'].rsplit('-',1)[-1] if is_composite else None)
                token = f'@offline({idx},{packed[:10].hex()})'
                if text.count(encoded) != 1:
                    raise ValueError('Ambiguous document location')
                text = text.replace(encoded, token)
                if not is_composite:
                    self.classic_ids[data['edition']+'/'+row['id']] = idx
            self.catalog['pages'][name] = [style, text]
        elif style == 'chapter':
            packed = base64.b64decode(data['payload'],validate=True)
            ix = self.chapter(json.loads(gzip.decompress(packed)))
            self.catalog['pages'][name] = [style,text.replace(data['payload'],'@chapter-payload@'),ix,packed[:10].hex()]
        else:
            self.catalog['pages'][name] = [style,self.lesson(text)]


def validate_model_pool(catalog, geometry):
    """Validate the two independent ID spaces against the actual decoded data."""
    models=catalog['models']
    model_refs=[lesson[1] for lesson in catalog['lessons']]
    for chapter in catalog['chapters']:
        for stage in chapter.get('stages',[]):
            if 'mesh' in stage:
                link=stage['mesh']
                if not isinstance(link,list) or len(link)!=2 or link[0]!='@model':
                    raise ValueError('Inline CAD stage mesh or invalid model reference')
                model_refs.append(link[1])

    def require_complete(refs, size, kind):
        if any(type(i) is not int or not 0<=i<size for i in refs):
            raise ValueError('Invalid '+kind+' reference')
        if set(refs)!=set(range(size)):
            raise ValueError('Unreferenced '+kind+' record')

    def require_unique(hashes, kind):
        if len(set(hashes))!=len(hashes):
            raise ValueError('Duplicate '+kind+' record')

    require_complete(model_refs,len(models),'model')
    require_unique([digest(dump(model).encode()) for model in models],'model')
    mesh_refs=[]
    step_refs=[]
    step_hashes=[digest(geometry.step(i)) for i in range(geometry.step_count)]
    require_unique(step_hashes,'STEP')
    for model in models:
        if any(key in model for key in MESH_KEYS):
            link=model.get('positions')
            if not isinstance(link,list) or len(link)!=3 or any(
                    model.get(key)!=['@mesh',link[1],key] for key in MESH_KEYS):
                raise ValueError('Inline or inconsistent mesh arrays')
            mesh_refs.append(link[1])
        attachment=model.get('step_attachment',{})
        if 'base64' in attachment:
            link=attachment['base64']
            if (not isinstance(link,list) or len(link)!=2 or link[0]!='@step' or
                type(link[1]) is not int or not 0<=link[1]<len(step_hashes) or
                step_hashes[link[1]]!=attachment.get('sha256')):
                raise ValueError('Invalid STEP reference or attachment hash')
            step_refs.append(link[1])
    require_complete(mesh_refs,geometry.mesh_count,'mesh')
    require_complete(step_refs,geometry.step_count,'STEP')
    mesh_hashes=[digest(dump(geometry.mesh(i)).encode()) for i in range(geometry.mesh_count)]
    require_unique(mesh_hashes,'mesh')
    return {'models':len(models),'model_references':len(model_refs),'meshes':geometry.mesh_count,
            'mesh_references':len(mesh_refs),'steps':geometry.step_count}


class CourseReader:
    def __init__(self, catalog, geometry):
        self.c = catalog
        self.geometry = geometry

    @lru_cache(maxsize=24)
    def model(self, idx):
        data = dict(self.c['models'][idx])
        if isinstance(data.get('positions'),list) and data['positions'][:1] == ['@mesh']:
            data.update(self.geometry.mesh(data['positions'][1]))
        if 'step_attachment' in data:
            att = dict(data['step_attachment'])
            if isinstance(att.get('base64'),list):
                att['base64'] = base64.b64encode(self.geometry.step(att['base64'][1])).decode()
            data['step_attachment'] = att
        return data

    @lru_cache(maxsize=1)
    def composite(self, seed_id, model_id, section):
        from composite_study_course import projection_records
        seed = self.c['seeds'][seed_id]
        rows = projection_records(dict(seed, model3d=self.model(model_id)),{'section':section,'id':'model-iso'})
        return {r['id'].rsplit('-',1)[-1]:json.loads(DATA.search(r['document'])[3]) for r in rows}

    @lru_cache(maxsize=20)
    def document(self, idx):
        template, model_idx, order, recipe, check = self.c['lessons'][idx]
        model = self.model(model_idx)
        if recipe[0] == 'raw':
            data = dict(recipe[1],model3d=model)
        elif recipe[0] == 'classic':
            data = classic_expand(copy.deepcopy(recipe[1]), model)
        else:
            data = self.composite(recipe[1],model_idx,recipe[2])[recipe[3]]
        head, tail = self.c['shells'][template]
        raw = (head + safe({k:data[k] for k in order}) + tail).encode()
        if digest(raw) != check:
            raise ValueError(f'Lesson {idx} reconstruction checksum failed')
        return raw

    def tokens(self, text):
        return TOKEN.sub(lambda m:embed(self.document(int(m[1])),m[2]), text)

    def chapter(self, idx):
        ch = copy.deepcopy(self.c['chapters'][idx])
        for stage in ch.get('stages',[]):
            if 'mesh' in stage:
                stage['mesh'] = self.model(stage['mesh'][1])
        for row in ch.get('cases',[]):
            if 'original' in row:
                row['original'] = self.tokens(row['original'])
        return ch

    def html(self, name):
        page = self.c['pages'][name]
        if page[0] == 'lesson':
            return self.document(page[1])
        if page[0] == 'course':
            return self.tokens(page[1]).encode()
        return page[1].replace('@chapter-payload@',embed(dump(self.chapter(page[2])).encode(),page[3])).encode()
