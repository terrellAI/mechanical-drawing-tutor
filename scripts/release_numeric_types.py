"""Preserve source numeric types lost by a browser JSON parser on integral real coordinates."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import hashlib
import struct


def primitive_coordinates(model):
    for category in ('points','lines','faces'):
        for entity in model[category]:
            if entity['role']!='object':
                continue
            if category=='points':
                yield entity['at']
            else:
                yield from entity['points']


def primitive_fingerprint(model):
    signature=hashlib.sha256()
    for point in primitive_coordinates(model):
        signature.update(struct.pack('<3d',*point))
    return signature.digest()[:16].hex()


def restore_primitive_numeric_types(model):
    coordinates=primitive_coordinates(model)
    mask=primitive_masks.get(primitive_fingerprint(model))
    if mask is None:
        return
    mask=int(mask,16)
    for point in coordinates:
        for axis in range(3):
            if mask & 1:
                point[axis]=float(point[axis])
            mask >>= 1


def build(scripts):
    import sys
    from pathlib import Path
    sys.path.insert(0,str(scripts))
    from builtin_projection import BUILTIN_FILES,_embedded_json,decode_case_document
    masks={}
    for filename,edition,count in BUILTIN_FILES:
        records=_embedded_json((scripts.parent/'assets/builtin'/filename).read_text(),'course-data')['cases']
        for row in records:
            model=_embedded_json(decode_case_document(row),'lesson-data').get('model3d',{})
            if model.get('version')!=2:continue
            coords=(value for point in primitive_coordinates(model) for value in point)
            index=primitive_fingerprint(model)
            mask=sum(1<<i for i,value in enumerate(coords) if isinstance(value,float) and value.is_integer())
            if index in masks and masks[index]!=mask:
                raise ValueError('Conflicting numeric type evidence for primitive coordinates')
            masks[index]=mask
    return {k:format(v,'x') for k,v in masks.items() if v}
