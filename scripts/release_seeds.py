"""Lossless generator seeds for installed mechanical-drawing courses.

The caller delivers the original model to expand_composite_seed. The complete
original mesh can be archived separately and shared among the four exercises.
"""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
from copy import deepcopy


def composite_seed(lesson):
    """Keep the data read by projection_records when replaying the given iso row."""
    source = deepcopy(lesson)
    contract = source['projection_contract']
    strokes = [{k: s[k] for k in ('target', 'source_geometry')}
               for s in contract['strokes'] if s.get('role') != 'construction']
    targets = {stroke['target'] for stroke in strokes}
    source['projection_contract'] = {k: contract[k] for k in ('given_views', 'input_views', 'model_reference', 'scale', 'origins')}
    source['projection_contract']['strokes'] = strokes
    source['scene']['elements'] = [e for e in source['scene']['elements']
        if e['id'] in targets or e['id'].startswith(('label-', 'title-')) or
        e['view'] == 'iso' and e['type'] == 'polyline' or e['layer'] == 'center']
    source['drawing_workflow'] = {'axis_features': source['drawing_workflow']['axis_features']}
    for k in ('timeline', 'steps', 'model3d'):
        del source[k]
    return source


def expand_composite_seed(seed, model, row):
    from composite_study_course import projection_records
    return projection_records(dict(seed, model3d=model), row)


def chapter_seed(geometry):
    features = next((l['drawing_workflow']['axis_features'] for l in geometry['construction'].values()
                     if l.get('drawing_workflow')), [])
    return ({k: v for k, v in geometry.items() if k not in ('construction', 'axisSupports')}, features)


def expand_chapter_seed(model,seed):
    from ch56_projection import attach_construction
    geometry, features = seed
    geometry = dict(geometry)
    attach_construction(model,geometry,features)
    return geometry
