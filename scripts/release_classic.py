"""Lossless reversible lesson seeds for chapters 3–4; original solver supplied by course."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
from copy import deepcopy

def _procedural_seed(lesson):
    data = deepcopy({k:v for k,v in lesson.items() if k != 'model3d'})
    contract = data.pop('projection_contract')
    scene = data['scene']
    if 'drawing_workflow' in data:
        from completion_datums import outline
        targets = {s['target'] for s in contract['strokes'] if s.get('role') != 'construction'}
        given = set(contract['given_views'])
        scene['elements'] = [e for e in scene['elements'] if e['id'] in targets or
            e['id'].startswith(('title-', 'label-')) or e['view'] == 'iso' and e['type'] == 'polyline' or
            e['view'] in given and (outline(e) or e['layer'] == 'center')]
        data['drawing_workflow'] = {'axis_features':data['drawing_workflow']['axis_features']}
        for k in ('timeline','steps'):
            del data[k]
        data['projection_contract'] = {k:contract[k] for k in ('origins','scale','given_views')}
        data['projection_contract']['strokes'] = [
            {k:s[k] for k in ('target','source_geometry')} for s in contract['strokes'] if s['target'] in targets]
        return ['workflow', data]
    if contract['kind'] == 'orthographic':
        scene['elements'] = [e for e in scene['elements'] if not e['id'].startswith('constraint-')]
        data['timeline']['actions'] = [a for a in data['timeline']['actions'] if not a['id'].startswith('constraint-')]
        for a in data['timeline']['actions']:
            n = next((i for i,t in enumerate(a['sources']) if t.startswith('constraint-')),len(a['sources']))
            a['sources'] = a['sources'][:n]
        opts = dict(origins=contract['origins'],scale=contract['scale'],given_views=contract['given_views'],
                    view_aliases=contract['views'],point_sources=contract['source_points'],
                    source_paths={s['target']:s['source_geometry'] for s in contract['strokes'] if 'source_geometry' in s})
        if 'input_views' in contract:
            opts['input_views'] = contract['input_views']
        return ['constraint',data,opts]
    data['projection_contract'] = contract
    return ['raw', data]

def seed(lesson):
    return ['v1',compress_seed(_procedural_seed(lesson))]


def expand(seed, model):
    if seed[0]=='v1':
        seed=restore_seed(deepcopy(seed[1]))

    from projection_constraints import constrain_projection_lesson
    from composite_workflow import compile_lesson
    from interactive_lesson import _prepare_lesson
    mode, data, *args = deepcopy(seed)
    if mode == 'raw':
        data['model3d'] = model
        return data
    data['model3d'] = {'bounds':model['bounds']}
    if mode == 'workflow':
        data = compile_lesson(data)
    elif mode == 'constraint':
        constrain_projection_lesson(data, **args[0])
    else:
        raise ValueError(mode)
    new = _prepare_lesson(data,'full')
    new['model3d'] = model
    return new

import json

ACTION_FIELDS = ('id','stage','kind','targets','sources','title','description','duration_ms','hold_ms','disclosure')
STYLE_FIELDS = frozenset(('type','view','layer','color','line_type','radius','width','opacity','size','anchor'))


def steps_from_actions(actions):
    return [dict(id='step-'+a['id'],title=a['title'],description=a['description'],stage=a['stage'],disclosure=a['disclosure'])
            for a in actions if not a['id'].startswith('constraint-')]


def coordinates(world,view,origins,scale):
    x,y,z=world
    u,v={'front':(x,z),'top':(x,y),'left':(-y,z)}[view]
    a,b=origins[view]
    return [a+u*scale,b-v*scale]


def contour_context(seed):
    mode,data,*more=seed
    if mode=='constraint':
        opts=more[0]
        return opts,opts['source_paths'],{v:k for k,v in opts['view_aliases'].items()}
    if mode=='workflow':
        opts=data['projection_contract']
        return opts,{r['target']:r['source_geometry'] for r in opts['strokes']},{k:k for k in opts['origins']}
    return {},{},{}


def projected(element,context):
    opts,paths,aliases=context
    path=paths.get(element['id'])
    view=aliases.get(element.get('view'))
    if path and view:
        return [coordinates(p,view,opts['origins'],opts['scale']) for p in path['points']]


def compress_seed(seed):
    data=seed[1]
    scene=data['scene']
    elems=scene['elements']
    context=contour_context(seed)
    for e in elems:
        if 'points' in e:
            pts=projected(e,context)
            # Strict wire equality distinguishes integer numerals and signed zero.
            if pts and json.dumps(e['points'])==json.dumps(pts):
                e['points']=0
    actions=data.get('timeline',{}).get('actions')
    if actions is not None:
        if data.get('steps')==steps_from_actions(actions):
            data['steps']=0
        indices={e['id']:i for i,e in enumerate(elems)}
        if all(tuple(a)==ACTION_FIELDS for a in actions):
            rows=[]
            for a in actions:
                row=[a[k] for k in ACTION_FIELDS]
                row[3]=[indices.get(t,t) for t in row[3]]
                row[4]=[indices.get(t,t) for t in row[4]]
                rows.append(row)
            data['timeline']['actions']=rows
    schemas=[];known={};rows=[]
    for e in elems:
        style=tuple((k,v) for k,v in e.items() if k in STYLE_FIELDS and not isinstance(v,(list,dict)))
        dynamic=tuple(k for k in e if k not in dict(style))
        layout=list(e)
        key=tuple(layout),style
        if key not in known:
            known[key]=len(schemas)
            schemas.append([layout,dict(style),list(dynamic)])
        rows.append([known[key],*(e[k] for k in dynamic)])
    scene['elements']=[schemas,rows]
    return seed


def restore_seed(seed):
    data=seed[1]
    schema,rows=data['scene']['elements']
    elems=[]
    for index,*values in rows:
        layout,style,keys=schema[index]
        fields=dict(zip(keys,values))
        elems.append({k:style[k] if k in style else fields[k] for k in layout})
    data['scene']['elements']=elems
    context=contour_context(seed)
    for e in elems:
        if e.get('points')==0:
            e['points']=projected(e,context)
    actions=data.get('timeline',{}).get('actions')
    if actions and isinstance(actions[0],list):
        actions=[dict(zip(ACTION_FIELDS,a)) for a in actions]
        for a in actions:
            for key in ('sources','targets'):
                a[key]=[elems[t]['id'] if type(t) is int else t for t in a[key]]
        data['timeline']['actions']=actions
    if data.get('steps')==0:
        data['steps']=steps_from_actions(actions)
    return seed
