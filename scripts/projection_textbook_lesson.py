"""Textbook constructions with explicit answers and actual unfolded new views.

The existing interactive player and 3D viewer remain shared. A change of
projection plane uses its own isometric paper chart; it never falls through
to the ordinary third-view completion template.
"""
from __future__ import annotations

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE

from copy import deepcopy
import math
import re

from interactive_lesson import validate_lesson
from projection_plane_change import PlaneFrame, ProjectionSystem, standard_system, change_plane

BLACK = '#18212b'
BLUE = '#1678b9'
GRAY = '#6a747d'
ORANGE = '#c88122'


def _add(a, b): return [x + y for x, y in zip(a, b)]
def _sub(a, b): return [x - y for x, y in zip(a, b)]
def _mul(a, factor): return [factor * x for x in a]
def _dot(a, b): return sum(x * y for x, y in zip(a, b))


def _label(name, plane):
    index = ''.join(c for c in plane if c.isdigit()).translate(str.maketrans('0123456789', '₀₁₂₃₄₅₆₇₈₉'))
    return name.lower() + index + ('′' if plane.startswith('V') else '″' if plane.startswith('W') else '')


def _plane_label(name):
    return name.translate(str.maketrans('0123456789', '₀₁₂₃₄₅₆₇₈₉'))


class ConstructionCanvas:
    def __init__(self):
        self.elements = []
        self.by_id = {}
        self.actions = []
        self.steps = []

    def add(self, item):
        if item['id'] in self.by_id:
            raise ValueError('Duplicate scene element: ' + item['id'])
        self.elements.append(item)
        self.by_id[item['id']] = item
        return item['id']

    def line(self, identifier, points, layer='construction', view='guide', color=None, width=None):
        if len(points) < 2 or sum(math.dist(a, b) for a, b in zip(points, points[1:])) < 1e-9:
            return self.point(identifier, points[0], layer, view, color)
        return self.add(dict(id=identifier, type='polyline', points=deepcopy(points), layer=layer,
                             view=view, stage=0, color=color or (BLUE if layer == 'construction' else BLACK),
                             width=width or (1.5 if layer == 'construction' else 2.6), line_type='visible'))

    def point(self, identifier, point, layer='given', view='guide', color=None):
        return self.add(dict(id=identifier, type='point', at=list(point), layer=layer, view=view,
                             stage=0, radius=4, color=color or (BLUE if layer == 'construction' else BLACK)))

    def text(self, identifier, point, text, layer='given', view='guide', color=BLACK, size=27):
        return self.add(dict(id=identifier, type='text', at=list(point), text=text, layer=layer,
                             view=view, stage=0, color=color, size=size))

    def action(self, identifier, targets, sources, title, description, disclosure='construction',
               duration=1000, hold=600, kind=None):
        paths = [t for t in targets if self.by_id[t]['type'] in ('polyline', 'circle')]
        marks = [t for t in targets if self.by_id[t]['type'] in ('point', 'text')]
        if paths and (len(paths) > 1 or marks):
            # The player intentionally animates one pen stroke per draw action.
            # Labels follow the stroke instead of being unvalidated draw targets.
            for index, target in enumerate(paths):
                self.action(identifier if index == 0 else identifier + '-stroke-' + str(index + 1),
                            [target], sources, title, description, disclosure,
                            duration=duration / len(paths), hold=0 if marks or index < len(paths) - 1 else hold,
                            kind='draw')
            if marks:
                self.action(identifier + '-labels', marks, paths, title, description, disclosure,
                            duration=150, hold=hold, kind='mark')
            return identifier
        stage = len(self.steps)
        self.steps.append(dict(id='step-' + identifier, title=title, description=description,
                               stage=stage, disclosure=disclosure))
        if kind is None:
            kind = 'draw' if len(targets) == 1 and self.by_id[targets[0]]['type'] in ('polyline','circle') else 'mark'
        if not targets:
            kind = 'observe'
        elif kind == 'draw' and not paths:
            kind = 'mark'
        for target in targets:
            self.by_id[target]['stage'] = stage
        self.actions.append(dict(id=identifier, stage=stage, kind=kind, targets=list(targets),
                                 sources=list(dict.fromkeys(sources)), title=title, description=description,
                                 disclosure=disclosure, duration_ms=duration, hold_ms=hold))
        return identifier


def _axis_segment(axis, points, margin=9):
    origin, direction = axis['point_2d'], axis['direction_2d']
    values = [_dot(_sub(p, origin), direction) for p in points]
    low, high = min(values) - margin, max(values) + margin
    return [_add(origin, _mul(direction, low)), _add(origin, _mul(direction, high))], [low, high]


def _model_bounds(model):
    points = [p['at'] for p in model['points']]
    points.extend(p for item in model['lines'] + model['faces'] for p in item['points'])
    for primitive in model['points'] + model['lines'] + model['faces']:
        motion = primitive.get('motion')
        if not motion:
            continue
        vertices = [primitive['at']] if 'at' in primitive else primitive['points']
        axis, origin = motion['axis'], motion['origin']
        for step in range(9):
            angle = motion['start_angle'] * step / 8
            for p in vertices:
                d = _sub(p, origin)
                cross = [axis[1]*d[2]-axis[2]*d[1], axis[2]*d[0]-axis[0]*d[2], axis[0]*d[1]-axis[1]*d[0]]
                points.append(_add(origin, _add(_mul(d, math.cos(angle)),
                              _add(_mul(cross, math.sin(angle)), _mul(axis, _dot(axis, d)*(1-math.cos(angle)))))))
    return [min(p[i] for p in points) for i in range(3)] + [max(p[i] for p in points) for i in range(3)]


def _plane_patch(frame, sample_points, label, action_id=None):
    local = [[_dot(_sub(p, frame.origin), frame.u), _dot(_sub(p, frame.origin), frame.v)] for p in sample_points]
    lows = [min(0, min(p[i] for p in local)) - 7 for i in range(2)]
    highs = [max(0, max(p[i] for p in local)) + 7 for i in range(2)]
    vertices = [_add(frame.origin, _add(_mul(frame.u, u), _mul(frame.v, v)))
                for u, v in [(lows[0], lows[1]), (highs[0], lows[1]),
                             (highs[0], highs[1]), (lows[0], highs[1])]]
    face = dict(id='plane-' + frame.name, points=vertices, role='construction', plane_name=frame.name,
                color='#6cadd6' if frame.name.startswith('V') else '#9abdae', opacity=.13)
    point = dict(id='plane-label-' + frame.name, at=vertices[-1], label=label,
                 role='construction', size_px=2, color=BLUE, plane_name=frame.name)
    if action_id:
        face['action_id'] = action_id
        point['action_id'] = action_id
    return face, point


def build_plane_change_lesson(spec, points, changes, segments, *, faces=(), checks=(), notes=(),
                              given_points=None, result_caption=None, fixture=None):
    """Render real consecutive plane charts on one sheet with synchronized 3D.

    ``changes`` are PlaneChangeResult.to_dict() payloads. All paper geometry
    is translated and uniformly scaled exactly once. No old-view projection
    can substitute for a new-plane answer.
    """
    changes = [change.to_dict() if hasattr(change, 'to_dict') else deepcopy(change) for change in changes]
    if not changes:
        raise ValueError('At least one actual plane change is required')
    fixture = fixture or {}
    initial = ProjectionSystem.from_dict(changes[0]['previous_system'])
    names = list(points)
    givens = list(given_points if given_points is not None else names)
    initial_names = list(initial.planes)
    paper_points = [list(initial.project(view, p)) for view in initial_names for p in points.values()]
    paper_points.extend(p for path in fixture.get('initial_paths',[]) for p in path['points'])
    axes = []
    old_axis, _ = _axis_segment(changes[0]['old_axis'], paper_points, 12)
    paper_points += old_axis
    for change in changes:
        values = [p[key] for p in change['points'].values()
                  for key in ('retained_2d', 'replaced_2d', 'new_2d', 'old_axis_foot_2d', 'new_axis_foot_2d')]
        axis, limits = _axis_segment(change['new_axis'], values)
        axes.append((axis, limits))
        paper_points += values + axis
    for construction in fixture.get('paper_constructions', []):
        paper_points.extend(construction.get('points', []))
        if 'at' in construction:paper_points.append(construction['at'])
        if 'center' in construction:
            center, radius = construction['center'], construction['radius']
            paper_points += [[center[0]-radius,center[1]-radius],[center[0]+radius,center[1]+radius]]
    for inverse in fixture.get('inverse_transforms', []):
        paper_points.extend(p for path in inverse.get('paper_paths', {}).values() for p in path)
    low = [min(p[i] for p in paper_points) for i in range(2)]
    high = [max(p[i] for p in paper_points) for i in range(2)]
    scale = min(7.5, 1050 / max(1, high[0] - low[0]), 870 / max(1, high[1] - low[1]))
    origin = [90 + (1080 - scale * (high[0] - low[0])) / 2 - scale * low[0],
              110 + (870 - scale * (high[1] - low[1])) / 2 - scale * low[1]]
    if fixture.get('reserve_side_view'):
        scale=min(scale,470/max(1,-low[1]),470/max(1,high[1]))
        origin=[90+(1080-scale*(high[0]-low[0]))/2-scale*low[0],540]
    page = lambda p: _add(origin, _mul(p, scale))
    canvas = ConstructionCanvas()
    views = {view: dict(label=_plane_label(view) + ' 投影', bounds=[55, 35, 1160, 1020])
             for view in initial_names + [c['new_name'] for c in changes]}
    views.update(guide=dict(label='换面对应与量距', bounds=[55, 35, 1160, 1020]),
                 iso=dict(label='空间几何与新投影面', bounds=[1250, 575, 465, 465]))
    model = dict(version=2, kind='primitives', label='保持物体不动的真实换面', unit='mm',
                 source_mode='dimensioned', points=[], lines=[], faces=[],
                 projection_stages=[dict(id='original', label='原体系 ' + ' / '.join(initial_names), planes=initial_names)],
                 projection_events=[])
    for name, point in points.items():
        if name in givens:
            model['points'].append(dict(id='object-' + name, at=list(point), label=name,
                                         role='object', color=BLACK, size_px=6))
    for index, segment in enumerate(segments):
        if all(name in givens for name in segment):
            model['lines'].append(dict(id='object-edge-' + str(index), points=[list(points[n]) for n in segment],
                                        role='object', color=BLACK, width_px=2.3))
    for index, face_names in enumerate(faces):
        if not all(name in givens for name in face_names):continue
        model['faces'].append(dict(id='object-face-' + str(index), points=[list(points[n]) for n in face_names],
                                    role='object', color='#9daaba', opacity=.22))
    scene_points = {}
    label_counts = {}
    def label_xy(xy, above=False):
        key=tuple(round(x,3) for x in xy)
        count=label_counts.get(key,0);label_counts[key]=count+1
        return _add(xy,[11,(-11 if above else 24)+count*25])
    for view in initial_names:
        frame = initial.planes[view]
        face, label = _plane_patch(frame, list(points.values()), _plane_label(view))
        model['faces'].append(face); model['points'].append(label)
        view_given = list(dict.fromkeys(givens + list(fixture.get('given_projections', {}).get(view, {}))))
        coordinates = [page(initial.project(view, points[n])) for n in view_given] or [page(initial.project(view,p)) for p in points.values()]
        coordinates += [page(p) for path in fixture.get('initial_paths',[]) if path['view']==view for p in path['points']]
        min_y = min(p[1] for p in coordinates)
        min_x = min(p[0] for p in coordinates)
        canvas.text('view-label-' + view, [min_x - 35, max(65, min_y - 34)],
                    ('保留投影 ' if view == changes[0]['retained_name'] else '原投影 ') + _plane_label(view),
                    view=view, size=28)
        for name in view_given:
            xy = page(initial.project(view, points[name]))
            identifier = 'initial-' + view + '-' + name
            scene_points[(view, name)] = canvas.point(identifier, xy, view=view)
            canvas.text(identifier + '-label', label_xy(xy,above=True), _label(name, view), view=view)
            projected = initial.project_3d(view, points[name])
            model['points'].append(dict(id='projection-' + view + '-' + name, at=list(projected),
                                         label=_label(name, view), role='projection', color=BLUE, size_px=4, plane_name=view))
            if name not in givens:continue
            if math.dist(points[name], projected) > 1e-8:
                model['lines'].append(dict(id='ray-' + view + '-' + name,
                                            points=[list(points[name]), list(projected)], role='construction',
                                            color=BLUE, width_px=1, plane_name=view))
        for index, segment in enumerate(segments):
            if all(name in view_given for name in segment):
                canvas.line(f'initial-{view}-edge-{index}', [page(initial.project(view, points[n])) for n in segment],
                            'given', view)
    canvas.line('original-axis', [page(p) for p in old_axis], 'given', 'guide', GRAY, 1.4)
    canvas.text('original-axis-label', _add(page(old_axis[0]), [-22, -9]),
                'Z' if set(initial_names) == {'V', 'W'} else 'X', view='guide', color=GRAY)
    if not fixture.get('reserve_side_view'):
        canvas.text('system-title', [1260, 90], '投影面变换', size=34)
        canvas.text('system-initial', [1260, 145], ' / '.join(_plane_label(v) for v in initial_names), size=29)
        canvas.text('object-fixed', [1260, 200], '空间几何保持不动', color=GRAY, size=27)
    initial_paths=[]
    for item in fixture.get('initial_paths',[]):
        identifier=canvas.line(item['id'],[page(p) for p in item['points']],'given',item['view'])
        canvas.by_id[identifier]['line_type']=item.get('line_type','visible');initial_paths.append(identifier)
    canvas.action('observe-givens', [], list(scene_points.values())+initial_paths, '辨认原投影与保留面',
                  spec['goal'], 'given', duration=1000)
    def add_model_line(item):
        if sum(math.dist(a,b) for a,b in zip(item['points'],item['points'][1:]))>1e-9:
            model['lines'].append(item)
    def mark_paper_point(name, view, xy, title, description, prefix, sources=(), layer='solution'):
        if (view,name) in scene_points:return scene_points[(view,name)]
        point_id=canvas.point(prefix,page(xy),layer,view)
        label_id=canvas.text(prefix+'-label',label_xy(page(xy)),_label(name,view),layer,view,BLUE if layer=='construction' else BLACK)
        aid=canvas.action(prefix+'-mark',[point_id,label_id],list(sources),title,description,layer,duration=400)
        scene_points[(view,name)]=point_id
        system=initial if view in initial.planes else next(ProjectionSystem.from_dict(c['system']) for c in changes if view in c['system']['planes'])
        model['points'].append(dict(id=prefix+'-3d',at=list(system.project_3d(view,points[name])),label=_label(name,view),
                                    role='projection' if layer=='solution' else 'construction',color=BLUE,size_px=5,
                                    action_id=aid,plane_name=view,is_result=layer=='solution'))
        return point_id
    events=fixture.get('construction_sequence', [])
    event_position=0
    line_records={item['id']:item for item in fixture.get('lines',[])}
    face_records={item['id']:item for item in fixture.get('faces',[])}
    paper_records={item['id']:item for item in fixture.get('paper_constructions',[])}
    rendered_events=set()
    def render_event(event):
        kind=event['kind']
        if kind in ('line','face'):
            item=(line_records if kind=='line' else face_records)[event['id']]
            if item['id'] in rendered_events:return
            rendered_events.add(item['id'])
            layer=item.get('role','construction')
            vertices=item['points'];path=vertices+[vertices[0]] if kind=='face' else vertices
            first_action=None
            for view in initial_names:
                fragments=item.get('projected_paths',{}).get(view)
                if fragments is None:
                    fragments=[dict(points=[initial.project(view,p) for p in path],line_type='visible')]
                for index,fragment in enumerate(fragments):
                    identifier=f'event-{item["id"]}-{view}'+('' if index==0 else '-'+str(index))
                    element=canvas.line(identifier,[page(p) for p in fragment['points']],layer,view)
                    canvas.by_id[element]['line_type']=fragment['line_type']
                    if layer!='given':
                        aid=canvas.action('draw-'+identifier,[element],[],item.get('title',item['id'])+' · '+view,
                                          item.get('description','依照题设作图。'),layer,duration=1000)
                        first_action=first_action or aid
            primitive=dict(id='event-world-'+item['id'],points=deepcopy(vertices),role='construction' if layer=='construction' else 'object')
            if first_action:primitive['action_id']=first_action
            if kind=='face':
                primitive.update(color='#91aab8',opacity=.22);model['faces'].append(primitive)
            else:
                primitive.update(color=BLUE if layer=='construction' else BLACK,width_px=1.8);add_model_line(primitive)
        elif kind=='point':
            name=event['id'];method=fixture.get('point_methods',{}).get(name,{})
            layer='solution' if name in fixture.get('result_points',[]) else 'construction'
            for view in initial_names:
                mark_paper_point(name,view,initial.project(view,points[name]),'确定 '+name,
                                 method.get('description','按前面的几何构造确定该点。'),'event-point-'+view+'-'+name,layer=layer)
            if not any(p['id']=='object-'+name for p in model['points']):
                model['points'].append(dict(id='object-'+name,at=list(points[name]),label=name,role='object' if layer=='solution' else 'construction',color=BLACK if layer=='solution' else BLUE,
                                            size_px=6,action_id=canvas.actions[-1]['id']))
        elif kind=='paper':
            item=paper_records[event['id']];view=item['plane'];identifier='paper-'+item['id'];layer=item.get('role','construction')
            if item['kind']=='point':
                mark_paper_point(item['point_name'],view,item['at'],item['title'],item['description'],identifier,layer=layer)
                if item['generation']>0:model['projection_stages'][item['generation']]['end_action_id']=canvas.actions[-1]['id']
                return
            if item['kind']=='circle':
                element=canvas.add(dict(id=identifier,type='circle',center=page(item['center']),radius=scale*item['radius'],
                                         layer=layer,view=view,stage=0,color=BLUE,width=1.5,line_type='visible'))
                xy=[_add(item['center'],[item['radius']*math.cos(i*math.tau/96),item['radius']*math.sin(i*math.tau/96)]) for i in range(97)]
            else:
                xy=item['points'];element=canvas.line(identifier,[page(p) for p in xy],layer,view)
            aid=canvas.action('draw-'+identifier,[element],[],item['title'],item['description'],layer,duration=1400)
            if not item.get('paper_only'):
                system=initial if item['generation']==0 else ProjectionSystem.from_dict(changes[item['generation']-1]['system'])
                add_model_line(dict(id=identifier+'-3d',points=[list(system.unproject(view,p)) for p in xy],role='projection' if layer=='solution' else 'construction',
                                    color=BLACK if layer=='solution' else BLUE,width_px=1.7,action_id=aid,plane_name=view,is_result=layer=='solution'))
            if item['generation']>0:model['projection_stages'][item['generation']]['end_action_id']=canvas.actions[-1]['id']
        elif kind=='inverse_change':
            index=event['inverse_index'];inverse=fixture['inverse_transforms'][index]
            change=changes[inverse['from_generation']-1]
            name=inverse['point_name'];keep,replace,new=change['retained_name'],change['replaced_name'],change['new_name']
            description=fixture.get('point_methods',{}).get(name,{}).get('description','从已求新投影按本轮有向距离回传。')
            for key,title,view in [('new_to_retained','由新投影回传保留投影',keep),('new_axis_distance','量取新投影到本轮新轴的距离',new),
                                   ('retained_to_previous','沿原投射对应线回传',replace),('old_axis_distance','把本轮距离量回原轴一侧',replace)]:
                path=inverse['paper_paths'][key]
                identifier=f'inverse-{index}-{key}'
                element=canvas.line(identifier,[page(p) for p in path],color=ORANGE if 'distance' in key else BLUE)
                source=scene_points.get((new,name))
                aid=canvas.action('draw-'+identifier,[element],[source] if source else [],title+' · '+name,description,duration=1000)
                if key in ('new_to_retained','retained_to_previous'):
                    model['projection_events'].append(dict(action_id=aid,
                        stage_index=inverse['from_generation']-(key=='retained_to_previous'),
                        label='逆向量距与回传' if key=='new_to_retained' else '恢复上一投影体系'))
                spatial=inverse.get('spatial_points')
                if spatial:
                    spatial_keys={
                        'new_to_retained':['new_projection_3d','point_3d','retained_projection_3d'],
                        'new_axis_distance':['new_axis_foot_3d','new_projection_3d'],
                        'retained_to_previous':['retained_projection_3d','point_3d','previous_projection_3d'],
                        'old_axis_distance':['old_axis_foot_3d','previous_projection_3d']}[key]
                    add_model_line(dict(id=identifier+'-3d',points=[spatial[k] for k in spatial_keys],role='construction',
                                        color=ORANGE if 'distance' in key else BLUE,width_px=1.8,action_id=aid,
                                        projection_stage=inverse['from_generation']-(key in ('retained_to_previous','old_axis_distance'))))
                if key=='new_to_retained':
                    mark_paper_point(name,keep,inverse['retained_2d'],'确定回传的 '+_label(name,keep),description,identifier+'-point',[element])
                if key=='old_axis_distance':
                    mark_paper_point(name,replace,inverse['recovered']['replaced_2d'],'恢复原图 '+_label(name,replace),description,identifier+'-point',[element])
        else:raise ValueError('Unknown textbook construction event: '+str(event))
    metadata_changes = []
    for sequence, (change, (axis, limits)) in enumerate(zip(changes, axes), 1):
        forward = fixture.get('forward_points', givens)
        if events:
            while event_position<len(events) and events[event_position]['kind']!='plane_change':
                render_event(events[event_position]);event_position+=1
            if event_position>=len(events) or events[event_position]['change_index']!=sequence:
                raise ValueError('The source construction sequence must account for every plane change')
            forward=events[event_position].get('point_names',forward);event_position+=1
        prefix = 'pc' + str(sequence)
        keep, replace, new_name = change['retained_name'], change['replaced_name'], change['new_name']
        axis_name = ('Z' if keep.startswith('W') else 'X') + str(sequence).translate(str.maketrans('0123456789', '₀₁₂₃₄₅₆₇₈₉'))
        axis_id = canvas.line(prefix + '-axis', [page(p) for p in axis], 'construction', 'guide', BLACK, 1.6)
        axis_label = canvas.text(prefix + '-axis-label', _add(page(axis[0]), [-27, 20]), axis_name,
                                 'construction', 'guide', BLACK)
        state_label = canvas.text(prefix + '-system-label', [1260, (80 if fixture.get('reserve_side_view') else 250) + (sequence - 1) * 58],
                                  f'第{sequence}次：{_plane_label(keep)} / {_plane_label(new_name)}',
                                  'construction', 'guide', BLUE, 26)
        axis_action = canvas.action(prefix + '-draw-axis', [axis_id, axis_label, state_label],
                                    [scene_points[(keep, n)] for n in forward if (keep, n) in scene_points],
                                    '选定新轴 ' + axis_name,
                                    '新面垂直保留面；新轴是两面的真实交线。三维中绕新轴立起新面，空间物体保持不动。',
                                    duration=1400, kind='draw')
        model['projection_events'].append(dict(action_id=axis_action,stage_index=sequence,label=''))
        # Keep labels on a draw action while the line alone controls path length.
        new_frame = PlaneFrame.from_dict(change['system']['planes'][new_name])
        samples = [p['projection_3d'] for p in change['points'].values()] + [p['new_axis_foot_3d'] for p in change['points'].values()]
        face, label = _plane_patch(new_frame, samples, _plane_label(new_name), axis_action)
        motion = dict(kind='erect_plane', origin=list(change['new_axis']['point_3d']),
                      axis=list(change['new_axis']['direction_3d']), start_angle=math.pi/2)
        face['motion'] = deepcopy(motion)
        label['motion'] = deepcopy(motion)
        model['faces'].append(face); model['points'].append(label)
        axis3d = change['new_axis']
        model['lines'].append(dict(id=prefix + '-axis-3d', points=[_add(axis3d['point_3d'], _mul(axis3d['direction_3d'], s)) for s in limits],
                                    role='construction', color=BLACK, width_px=1.4, action_id=axis_action,
                                    projection_stage=sequence))
        bindings = {'axis': axis_id, 'axis_action': axis_action, 'points': {}}
        order = [n for n in forward if n in change['points']]
        for name in order:
            p = change['points'][name]
            retained_id = scene_points.get((keep, name))
            replaced_id = scene_points.get((replace, name))
            # Unknown answers cannot be supplied as inputs to a forward change.
            for view, key in ((keep, 'retained_2d'), (replace, 'replaced_2d')):
                if (view, name) not in scene_points:
                    raise ValueError(f'{name} in {view} must be constructed before changing projection planes')
            retained_id, replaced_id = scene_points[(keep, name)], scene_points[(replace, name)]
            retained, foot, new = (page(p[key]) for key in ('retained_2d', 'new_axis_foot_2d', 'new_2d'))
            projector_id = canvas.line(prefix + '-' + name + '-projector', [retained, foot], view='guide')
            projector_action = canvas.action(prefix + '-' + name + '-draw-projector', [projector_id], [retained_id, axis_id],
                                              '由 ' + _label(name, keep) + ' 向新轴作垂线',
                                              '投射连线垂直新轴，保留投影的位置不变。', duration=1000)
            add_model_line(dict(id=prefix + '-' + name + '-on-retained',
                                        points=[p['retained_projection_3d'], p['new_axis_foot_3d']],
                                        role='construction', color=BLUE, width_px=1.2, action_id=projector_action,
                                        projection_stage=sequence))
            foot_id = canvas.point(prefix + '-' + name + '-axis-foot', foot, 'construction', 'guide')
            canvas.action(prefix + '-' + name + '-mark-foot', [foot_id], [axis_id, projector_id],
                          '确定新轴上的垂足', '此处是量取新投影距离的起点。', duration=400)
            old_foot = page(p['old_axis_foot_2d']); old = page(p['replaced_2d'])
            measure_id = canvas.line(prefix + '-' + name + '-old-distance', [old_foot, old], color=ORANGE)
            height = abs(p['signed_transfer_distance'])
            height_text=f'{height:.2f}'.rstrip('0').rstrip('.') if height else '0'
            measure_label = canvas.text(prefix + '-' + name + '-old-distance-label',
                                         _add([(a + b) / 2 for a, b in zip(old_foot, old)], [-44, -5]),
                                         height_text, 'construction', 'guide', ORANGE, 24)
            measure_action = canvas.action(prefix + '-' + name + '-measure', [measure_id, measure_label], [replaced_id],
                                            '量取 ' + _label(name, replace) + ' 到原轴的距离',
                                            f'本轮转移的是该点到保留面 {_plane_label(keep)} 的有向距离；本点距离为 {height:g}。',
                                            duration=900 if sequence == 1 and name == order[0] else 1400, kind='draw')
            add_model_line(dict(id=prefix + '-' + name + '-old-distance-3d',
                                        points=[p['old_axis_foot_3d'], p['replaced_projection_3d']],
                                        role='construction', color=ORANGE, width_px=1.4, action_id=measure_action,
                                        projection_stage=sequence))
            transfer_id = canvas.line(prefix + '-' + name + '-transfer', [foot, new], view=new_name)
            transfer_action = canvas.action(prefix + '-' + name + '-copy-distance', [transfer_id], [measure_id, foot_id],
                                             '从新轴量取相同距离',
                                             '沿刚画的垂线按统一展开方向量距。连续换面使用上一轮体系中的距离。',
                                             duration=900 if sequence == 1 and name == order[0] else 1600)
            for suffix, path in [('height', [p['new_axis_foot_3d'], p['projection_3d']]),
                                 ('normal-projector', p['projection_ray_3d'])]:
                if math.dist(*path) > 1e-9:
                    model['lines'].append(dict(id=prefix + '-' + name + '-' + suffix, points=deepcopy(path),
                                                role='construction', color=BLUE, width_px=1.4, action_id=transfer_action,
                                                projection_stage=sequence))
            new_layer='solution' if name in givens or name in fixture.get('result_points',[]) else 'construction'
            new_id = canvas.point(prefix + '-' + name + '-new', new, new_layer, new_name)
            new_label_id = canvas.text(prefix + '-' + name + '-new-label', label_xy(new),
                                        _label(name, new_name), new_layer, new_name)
            mark_action = canvas.action(prefix + '-' + name + '-mark-new', [new_id, new_label_id], [transfer_id],
                                        '得到新投影 ' + _label(name, new_name),
                                        '新投影与保留投影共用垂直新轴的投射线，且距新轴等于刚转移的距离。',
                                        new_layer, duration=400)
            model_new = prefix + '-' + name + '-new-3d'
            model['points'].append(dict(id=model_new, at=p['projection_3d'], label=_label(name, new_name),
                                         role='projection', color=BLUE, size_px=5, action_id=mark_action,
                                         is_result=new_layer=='solution', plane_name=new_name))
            scene_points[(new_name, name)] = new_id
            bindings['points'][name] = dict(retained=retained_id, replaced=replaced_id, new=new_id, foot=foot_id,
                                             projector_action=projector_action, measure_action=measure_action,
                                             transfer_action=transfer_action, mark_action=mark_action, model_new=model_new)
        new_edges = []
        for index, segment in enumerate(segments):
            if not all(name in order for name in segment):continue
            path = [page(change['points'][name]['new_2d']) for name in segment]
            element = canvas.line(prefix + '-result-edge-' + str(index), path, 'solution', new_name)
            aid = canvas.action(prefix + '-connect-' + str(index), [element],
                                [scene_points[(new_name, n)] for n in segment],
                                '连接新投影 ' + ''.join(_label(n, new_name) for n in segment),
                                '按原几何的邻接关系连接新点。是否反映真长、真形或积聚，需由新面与几何的位置关系核验。',
                                'solution', duration=1800)
            new_edges.append(element)
            result_path = [change['points'][n]['projection_3d'] for n in segment]
            if sum(math.dist(a, b) for a, b in zip(result_path, result_path[1:])) > 1e-9:
                model['lines'].append(dict(id=prefix + '-result-3d-' + str(index), points=result_path,
                                            role='projection', color=BLUE, width_px=2.1, action_id=aid,
                                            is_result=True, plane_name=new_name))
        bindings['result_edges'] = new_edges
        for face_index, face_names in enumerate(faces):
            if not all(name in order for name in face_names):continue
            projected=[change['points'][name]['projection_3d'] for name in face_names]
            u,v=_sub(projected[1],projected[0]),_sub(projected[2],projected[0])
            area2=math.hypot(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])
            if area2>1e-8:
                model['faces'].append(dict(id=f'{prefix}-projected-face-{face_index}',points=projected,
                                          role='projection',color='#4299ce',opacity=.24,is_result=True,
                                          plane_name=new_name,action_id=canvas.actions[-1]['id']))
        metadata_changes.append(dict(transformation=change, scene_bindings=bindings))
        model['projection_stages'].append(dict(id=prefix, label=f'第{sequence}次换面：{_plane_label(keep)} / {_plane_label(new_name)}',
                                               planes=[keep, new_name], start_action_id=axis_action,
                                               end_action_id=canvas.actions[-1]['id']))
    while event_position<len(events):
        render_event(events[event_position]);event_position+=1
    caption = result_caption or '换面作图完成 · 核对题设'
    caption_id = canvas.text('result-caption', [1255, 1070 if fixture.get('reserve_side_view') else 435], caption, 'solution', 'guide', BLACK, 26)
    canvas.action('check-result', [caption_id], [v for v in scene_points.values()], '核对作图结果',
                  '核对新轴、投射垂线、每个端点的绝对距离，以及最终新投影的度量。',
                  'solution', duration=1000, hold=1500)
    model['bounds'] = _model_bounds(model)
    all_checks = list(deepcopy(checks))
    for i, change in enumerate(changes, 1):
        for check in change['invariants']:
            all_checks.append(dict(name=f'换面{i} · ' + check['name'], measured=check['residual'],
                                   expected=f'残差 ≤ {check["tolerance"]:.2g}', passed=check['passed']))
    lesson = dict(version=1, title=spec['title'].split(' · ')[-1], subtitle=spec['goal'],
                  scene=dict(version=1, title=spec['title'], width=1760, height=1100, elements=canvas.elements),
                  steps=canvas.steps, timeline=dict(version=1, actions=canvas.actions), model3d=model, views=views,
                  initial_stage=0, auxiliary_visible=True,
                  note='沿用 x向右、y向后、z向上的世界坐标。图示参数为满足教材条件的教学参数，不冒充原图尺寸。',
                  teaching_metadata=dict(construction_type='plane_change', source_pages=spec['source_pages'],
                                           page_scale=scale, page_origin=origin, plane_changes=metadata_changes,
                                           parameters=dict(points=deepcopy(points), changes=changes), notes=list(notes)))
    lesson['projection_contract']=dict(version=1,kind='geometric',
        reason='Actual new-plane construction uses its own axes, perpendicular projections and signed distances; no ordinary third view is requested.',
        points=[],strokes=[])
    validate_lesson(lesson)
    if not all(c['passed'] for c in all_checks):
        raise ValueError('Plane-change lesson contains a failed geometric check')
    return lesson, all_checks


def build_line_change_lesson(spec):
    points = {'A': [-50, -40, 5], 'B': [-38, -24, 53]}
    change = change_plane(standard_system('VH'), points, keep='H', new_name='V1',
                          axis_point=(-44.4, -44.2, 0), axis_direction=(.6, .8, 0), unfold_sign=1)
    true_length = math.dist(change.points['A']['new_2d'], change.points['B']['new_2d'])
    angle = math.degrees(math.atan2(48, 20))
    checks = [dict(name='展开后的新投影确实反映真长', measured=true_length, expected=52,
                   passed=math.isclose(true_length, 52, abs_tol=1e-9))]
    return build_plane_change_lesson(spec, points, [change], [['A', 'B']], checks=checks,
                                    notes=['按教材印刷页101—102、图3-52，完整演示保留H、把V换成V₁的作图。',
                                           '新轴位于H与V₁的真实交线；分别转移端点高度5与53，而非只转移高差48。',
                                           '该图使用新投影面的展开坐标，不再套用45°转向补左视流程。'],
                                    result_caption=f'真长 {true_length:g}  ·  α = {angle:.2f}°')
