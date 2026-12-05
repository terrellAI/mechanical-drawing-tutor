"""Render solved textbook fixtures without replacing their task by a third view.

Given, construction and solution geometry are separate. Primitive lessons use
their actual ordered construction objects, and solids use exact BRep HLR.
The displayed coordinates, 3D objects and numerical checks share one fixture.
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
from pathlib import Path
import tempfile

from interactive_lesson import validate_lesson
from projection_geometry import project_point
from projection_constraints import constrain_projection_lesson, required_support_indices
from projection_textbook_lesson import ConstructionCanvas, _model_bounds, BLACK, BLUE, GRAY, ORANGE


VIEW_PLANES = {'front': 'V', 'top': 'H', 'left': 'W'}
VIEW_LABELS = {'front': '正面投影 · V', 'top': '水平投影 · H', 'left': '侧面投影 · W'}


def projection_label(name, view):
    return name.lower() + ('′' if view == 'front' else '″' if view == 'left' else '')


def _safe_parameters(case):
    keys = ('points', 'given_points', 'result_points', 'book_numeric_givens', 'parameter_note',
            'branches', 'measurements', 'rotation', 'inverse_transforms', 'method_category', 'subtasks')
    return {key: deepcopy(case[key]) for key in keys if key in case}


def build_primitive_textbook_lesson(case):
    from projection_teaching import _scene_layout, _visible_paths
    points = case['points']
    geometry_points = dict(points)
    for item in case.get('lines', []) + case.get('faces', []):
        for i, point in enumerate(item['points']):
            geometry_points[f"{item['id']}-{i}"] = point
    scale, origins, _, _ = _scene_layout(geometry_points)
    views = list(case.get('views', ['front', 'top']))
    given_views = list(case.get('given_views', ['front','left'] if case.get('initial_system')=='VW' else ['front','top']))
    page = lambda p, view: list(project_point(p, view, origins[view], scale))
    canvas = ConstructionCanvas()
    model = dict(version=2, kind='primitives', label=case['title'], unit='mm', source_mode='proportional',
                 points=[], lines=[], faces=[])
    view_bounds = {'front': [50, 25, 660, 505], 'top': [50, 550, 660, 505],
                   'left': [810, 25, 430, 505], 'iso': [1250, 575, 465, 465],
                   'guide': [50, 25, 1660, 1030]}
    declared_views = {v: dict(label=VIEW_LABELS.get(v, '同源空间几何'), bounds=view_bounds[v])
                      for v in views + ['guide', 'iso']}
    for view in views:
        x, y, _, _ = view_bounds[view]
        canvas.text('title-' + view, [x+40, y+37], VIEW_LABELS[view], view=view, size=25)
    if 'left' not in views:
        canvas.text('answer-region', [870, 120], '按题设关系作图', view='guide', size=31)
        canvas.text('answer-source', [870, 172], '教材图 ' + '、'.join(case['source_figures']), view='guide', color=GRAY, size=24)
    canvas.text('title-iso', [1260, 547], '同源点线面 · 拖动旋转', view='iso', color=GRAY, size=24)
    given = set(case.get('given_points', points))
    results = set(case.get('result_points', []))
    partial = case.get('given_projections', {})
    ids = {}
    occupied = {v: [] for v in views}
    def label_position(xy, name, view):
        width = max(30, len(name)*13)
        for dx, dy in [(10,-11),(10,27),(-width-10,-11),(-width-10,27),(15,-35),(-width-18,49)]:
            box = [xy[0]+dx, xy[1]+dy-22, width, 25]
            if not any(box[0] < r[0]+r[2]+3 and box[0]+box[2]+3 > r[0] and box[1] < r[1]+r[3]+3 and box[1]+box[3]+3 > r[1] for r in occupied[view]):
                occupied[view].append(box)
                return [xy[0]+dx, xy[1]+dy]
        return [xy[0]+10, xy[1]+25+len(occupied[view])%3*15]
    def mark_point(name, layer, description='', after=None, only_views=None):
        targets=[]
        for view in (only_views or (given_views if layer=='given' else views)):
            if view not in views:continue
            if (view, name) in ids:
                continue
            xy=page(points[name],view)
            identifier=f'point-{view}-{name}'
            ids[(view,name)]=canvas.point(identifier,xy,layer,view)
            title=projection_label(name,view)
            targets += [identifier,canvas.text(identifier+'-label',label_position(xy,title,view),title,layer,view,
                                                BLUE if layer=='construction' else BLACK,23)]
        aid=None
        if layer!='given' and targets:
            method=case.get('point_methods',{}).get(name,{})
            source_ids=[ids[(v,n)] for n in method.get('depends_on',[]) for v in views if (v,n) in ids]
            if after:source_ids.extend(after)
            aid=canvas.action('locate-'+name+('-'+'-'.join(only_views) if only_views else ''),targets,source_ids,'确定 '+name,
                              description or method.get('description') or '用前一步的交点、垂足或比例关系确定这个点。',
                              'solution' if layer=='solution' else 'construction',duration=300,hold=650)
        primitive=dict(id='world-'+name,at=list(points[name]),label=name,role='construction' if layer=='construction' else 'object',
                       color=BLUE if layer=='construction' else BLACK,size_px=6)
        if aid:primitive['action_id']=aid
        if not any(p['id']==primitive['id'] for p in model['points']):model['points'].append(primitive)
        return aid
    # Fully known points are safe in 3D; partial givens are only paper marks.
    for name in points:
        if name in given:mark_point(name,'given')
    for view in views:
        for name, coordinate in partial.get(VIEW_PLANES[view],{}).items():
            if (view,name) in ids:continue
            xy=page(points[name],view)
            identifier=f'partial-{view}-{name}'
            ids[(view,name)]=canvas.point(identifier,xy,'given',view)
            title=projection_label(name,view)
            canvas.text(identifier+'-label',label_position(xy,title,view),title,'given',view,size=23)
    source_ids=list(ids.values())
    if not source_ids:
        source_ids=[canvas.text('given-statement',[100,120],'已知条件见题目','given','guide')]
    canvas.action('observe-givens',[],source_ids,'观察题设条件','；'.join(case['known']),'given',duration=800,hold=500)
    processed=set()
    binding={}
    projection_sources={}
    projection_point_sources={}
    foot_transfers=[]
    def transfer_feet(recipe, source_stroke, source_view, target_view):
        located=[]
        for foot in recipe['points']:
            name=foot['name']
            mark_point(name,'construction','由本视图中的垂直或积聚关系确定垂足。',[source_stroke],only_views=[source_view])
            source=ids[source_view,name]
            a=canvas.by_id[source]['at']
            b=page(points[name],target_view)
            if abs(a[0]-b[0])>1e-6:
                raise ValueError('Paired views must share their length datum')
            guide=canvas.line('project-'+name+'-'+target_view,[a,b],'construction','guide')
            canvas.action('draw-'+guide,[guide],[source],'过垂足向对应视图作投影线','沿共长方向将垂足的横坐标传到另一视图。')
            if 'level' in foot:
                ref=ids[target_view,foot['level']]
                start=canvas.by_id[ref]['at']
                if abs(start[1]-b[1])>1e-6:
                    raise ValueError('Perpendicular foot must lie on the supplied level')
                locus=canvas.line('level-'+name+'-'+target_view,[start,b],'construction',target_view)
                canvas.action('draw-'+locus,[locus],[ref],'传递已确定的同高或同深坐标','由本视图的已知点引水平线，与对应投影线相交。')
            else:
                locus='line-'+foot['edge']+'-'+target_view
            mark_point(name,'solution','两项约束相交后标出垂足。',[guide,locus],only_views=[target_view])
            located.append(ids[target_view,name])
            foot_transfers.append(dict(source=source,guide=guide,locus=locus,target=located[-1]))
        return located
    def draw_item(item, kind):
        layer=item.get('role','construction')
        if layer not in ('given','construction','solution'):layer='construction'
        vertices=deepcopy(item['points'])
        path=vertices+[vertices[0]] if kind=='face' else vertices
        element_ids=[];first_action=None
        recipe=item.get('orthographic_feet')
        ordered_views=([recipe['source']]+[v for v in views if v!=recipe['source']]) if recipe else views
        for view in ordered_views:
            supports=source_ids
            if recipe and view!=recipe['source']:
                supports=transfer_feet(recipe,element_ids[0],recipe['source'],view)
            # Pure geometric planes are drawn by their finite boundaries. Solids
            # use the BRep path below for exact hidden-line classification.
            xy=[page(p,view) for p in path]
            view_layer='solution' if layer=='given' and view not in given_views else layer
            identifier=f'{kind}-{item["id"]}-{view}'
            element=canvas.line(identifier,xy,view_layer,view)
            if canvas.by_id[element]['type']=='polyline':
                projection_sources[element]=dict(points=deepcopy(path),
                    curve_type='line' if len(path)==2 else 'polyline',source_id=item['id'])
            else:
                projection_point_sources[element]=deepcopy(path[0])
            element_ids.append(element)
            if view_layer!='given':
                aid=canvas.action('draw-'+identifier,[element],supports,
                                  item.get('title',item['id'])+' · '+VIEW_LABELS[view],
                                  item.get('description') or '根据题设关系绘制这一辅助构造。',
                                  view_layer,duration=1000 if len(xy)<12 else 1600,hold=400)
                first_action=first_action or aid
        primitive=dict(id='world-'+item['id'],points=vertices,role='construction' if layer=='construction' else 'object')
        if kind=='face':primitive.update(color='#8badc2' if layer=='construction' else '#9baebd',opacity=.15 if layer=='construction' else .3)
        else:primitive.update(color=BLUE if layer=='construction' else BLACK,width_px=1.4 if layer=='construction' else 2.2)
        if first_action and layer!='given':primitive['action_id']=first_action
        if kind=='face' or sum(math.dist(a,b) for a,b in zip(vertices,vertices[1:]))>1e-9:
            model['faces' if kind=='face' else 'lines'].append(primitive)
        binding[item['id']]=element_ids
        processed.add(item['id'])
        for name,method in case.get('point_methods',{}).items():
            if method.get('after_line')==item['id']:
                mark_point(name,'solution' if name in results else 'construction',method['description'],element_ids)
    lines={item['id']:item for item in case.get('lines',[])}
    faces={item['id']:item for item in case.get('faces',[])}
    if set(VIEW_PLANES).issubset(views):
        # The shared constraint pass constructs the missing projection before
        # these named marks and lines.  A single compound L-shaped stroke does
        # not expose the intersection with the 45-degree transfer baseline.
        for name in points:
            if name not in given:continue
            missing=[view for view in views if view not in given_views]
            if missing:
                mark_point(name,'solution','由两个已知投影的独立对应关系确定缺失投影。',only_views=missing)
    for kind,items in [('line',lines),('face',faces)]:
        for item in items.values():
            if item.get('role')=='given':draw_item(item,kind)
    if case.get('construction_sequence'):
        for event in case['construction_sequence']:
            kind,identifier=event['kind'],event['id']
            if kind=='point':mark_point(identifier,'solution' if identifier in results else 'construction')
            elif identifier not in processed:draw_item((lines if kind=='line' else faces)[identifier],kind)
    for kind,items in [('line',lines),('face',faces)]:
        for item in items.values():
            if item['id'] not in processed:draw_item(item,kind)
    for name in points:
        if not any((v,name) in ids for v in views) or name in results and not any(p['id']=='world-'+name for p in model['points']):
            mark_point(name,'solution' if name in results else 'construction')
    answer=canvas.text('answer-label',[870,410],'核对结果与题设条件','solution','guide',size=28)
    canvas.action('check-answer',[answer],list(ids.values()),'核对完整解答',case['answer_summary'],'solution',duration=500,hold=1000)
    model['bounds']=_model_bounds(model)
    lesson=dict(version=1,title=case['title'],subtitle=case['goal'],
                scene=dict(version=1,title=case['title'],width=1760,height=1100,elements=canvas.elements),
                steps=canvas.steps,timeline=dict(version=1,actions=canvas.actions),views=declared_views,model3d=model,
                initial_stage=0,auxiliary_visible=True,note=case['parameter_note'],
                teaching_metadata=dict(construction_type='textbook_geometry',source_pages=case['source_pages'],
                                       parameters=_safe_parameters(case),notes=case.get('solution_steps',[]),
                                       page_scale=scale,page_origins=origins,scene_point_bindings={v+':'+n:i for (v,n),i in ids.items()}))
    if set(VIEW_PLANES).issubset(views):
        constrain_projection_lesson(lesson,origins,scale,given_views=given_views,source_paths=projection_sources,
            point_sources={**projection_point_sources,**{identifier:points[name] for (view,name),identifier in ids.items()}})
    else:
        lesson['projection_contract']=dict(version=1,kind='geometric',
            reason='本题在题设投影体系内按交点、垂足、比例或旋转关系作图，不作第三视图宽度转移。')
    if foot_transfers:
        lesson['projection_contract']['paired_transfers']=foot_transfers
    validate_lesson(lesson)
    checks=deepcopy(case['checks'])
    for (view,name),identifier in ids.items():
        xy=canvas.by_id[identifier]['at'];expected=page(points[name],view)
        residual=math.dist(xy,expected)
        checks.append(dict(name=f'{name} 的 {VIEW_PLANES[view]} 图与同源空间点一致',measured=residual,expected='误差 ≤ 1e-8 px',passed=residual<1e-8))
    if not checks or any(not c['passed'] for c in checks):raise ValueError('Textbook geometry validation failed: '+case['id'])
    return lesson,checks


def _solid_model(case, overlay=None):
    from mesh_export import attach_step_model
    from step_export import export_step
    if case.get('verified_step'):
        model=attach_step_model({},case['verified_step'])['model3d']
    else:
        with tempfile.TemporaryDirectory(prefix='textbook-step-') as directory:
            path=Path(directory)/(case['id']+'.step')
            export_step(case['shape'],path,backend='ocp',source_mode=case.get('source_mode','proportional'),
                        assumptions=[case['parameter_note']],expected_solids=1)
            model=attach_step_model({},path)['model3d']
    model['label']=case['title']
    if overlay and any(overlay[k] for k in ('points','lines','faces')):
        overlay['bounds']=_model_bounds(overlay)
        model['teaching_primitives']=overlay
    return model


def _native_project(point, view):
    """Coordinates in the exact HLR's unscaled, Cartesian drawing plane."""
    x,y,z=point
    return [x,z] if view=='front' else [x,y] if view=='top' else [-y,z]


def _given_projection_paths(case, view, projection):
    """Keep the original supplied strokes, removing only missing answers.

    Source masks are finite, view-specific physical curves. The coincidence
    helper trims shared intervals, not a broad buffer around crossing lines.
    """
    from projection_path_mask import mask_projected_paths
    records=case.get('given_solution_mask_paths',{}).get(view,[])
    if not records:return projection
    masks=[[_native_project(p,view) for p in item['points']] for item in records]
    tolerance=max(item.get('coincidence_tolerance_mm',.18) for item in records)
    return {visibility:mask_projected_paths(projection[visibility],masks,tolerance=tolerance)
            for visibility in ('hidden','visible')}


def _projected_line_paths(item, view, projection):
    """Return exact visible/hidden 2D strokes for physical boundary answers.

    Surface marks have independently ray-tested intervals. Physical edges are
    selected from the final solid's HLR so a later dashed outline never sits
    underneath an earlier, incorrectly solid hand-drawn answer curve.
    """
    from projection_path_mask import select_projected_paths
    if item.get('boundary_curve'):
        mask=[[_native_project(p,view) for p in item['points']]]
        return [(visibility=='visible',path) for visibility in ('hidden','visible')
                for path in select_projected_paths(projection[visibility],mask,tolerance=.18)]
    runs=item.get('visibility_runs',{}).get(view)
    if runs:
        return [(run['visible'],[_native_project(p,view) for p in item['points'][run['start']:run['end']+1]])
                for run in runs]
    return [(True,[_native_project(p,view) for p in item['points']])]


def _source_for_fragment(path, view, records):
    """Carry exact HLR samples through finite 2D clipping.

    Clipped endpoints can lie inside a rendered sampling chord. Interpolate
    that same chord in 3D, rather than binding a cropped answer to an unrelated
    complete edge or inventing its missing coordinate.
    """
    segments=[]
    for record_index,record in enumerate(records):
        world=record['points']
        projected=[_native_project(p,view) for p in world]
        for index,(a,b) in enumerate(zip(projected,projected[1:])):
            d=[b[i]-a[i] for i in range(2)];length2=sum(v*v for v in d)
            segments.append((record_index,index,a,d,length2))
    result=[];used=[]
    for point in path:
        closest=None
        for record_index,index,a,d,length2 in segments:
            fraction=max(0.,min(1.,sum((point[i]-a[i])*d[i] for i in range(2))/length2)) if length2 else 0.
            residual=math.dist(point,[a[i]+fraction*d[i] for i in range(2)])
            if closest is None or residual<closest[0]:
                closest=(residual,record_index,index,fraction)
        if closest is None or closest[0]>1e-6:
            raise ValueError('A clipped projection must retain a matching source curve sample')
        _,record_index,index,fraction=closest
        a,b=records[record_index]['points'][index:index+2]
        result.append([a[i]+fraction*(b[i]-a[i]) for i in range(3)])
        used.append(record_index)
    record=records[used[0]]
    return dict(points=result,curve_type=record.get('curve_type','polyline') if len(set(used))==1 else 'polyline',
                source_id=record.get('source_id','finite-projected-curve'))


def _line_source(item, view, path, projection, visible):
    if item.get('boundary_curve'):
        records=projection['source_paths']['visible' if visible else 'hidden']
    else:
        records=[dict(points=item['points'],curve_type='line' if len(item['points'])==2 else 'polyline',source_id=item['id'])]
    return _source_for_fragment(path,view,records)


def _prepare_contour_points(canvas, projections, view_pairs, native, point_sources):
    """Locate all contour characteristics while the supplied outlines remain.

    Final-outline replacement is a separate phase.  Once it starts, a retained
    certified point carries the coordinate; no later step needs to borrow an
    original-body outline which has already disappeared from the sheet.
    """
    seen=set()
    for view,alias in view_pairs:
        for visibility in ('hidden','visible'):
            for index,path in enumerate(projections[view][visibility]):
                xy=[native(point,view) for point in path]
                source=projections[view]['source_paths'][visibility][index]
                for position in required_support_indices(xy):
                    key=(view,*(round(value,7) for value in xy[position]))
                    if key in seen:continue
                    seen.add(key)
                    identifier=f'final-support-{view}-{visibility}-{index}-{position}'
                    target=canvas.point(identifier,xy[position],'construction',alias)
                    canvas.by_id[target]['radius']=2.8
                    canvas.action('locate-'+identifier,[target],[],
                        '确定'+VIEW_LABELS[view]+'轮廓特征点',
                        '在已知轮廓退出前，完成端点、极值点和曲线中间点的投影构造。',
                        'solution',duration=220,hold=100)
                    point_sources[target]=deepcopy(source['points'][position])


def _draw_given_vertex_edges(canvas, shape, points, ids, given_views, page, overlay, source_paths, point_sources):
    """Construct actual body edges whose two projected vertices are given.

    A view can supply named vertices without its whole outline. Connecting
    those vertices requires the body's true edge topology; it does not turn
    the missing outline into a new given or assume an arbitrary auxiliary line.
    """
    for index,edge in enumerate(shape.Edges()):
        if edge.geomType()!='LINE':continue
        world=[list(edge.positionAt(t).toTuple()) for t in (0,1)]
        names=[next((name for name,p in points.items() if math.dist(p,endpoint)<1e-7),None) for endpoint in world]
        if any(name is None for name in names):continue
        first=None
        for view in VIEW_PLANES:
            if view in given_views:continue
            endpoints=[ids.get((view,name)) for name in names]
            if any(identifier is None or canvas.by_id[identifier]['layer']!='given' for identifier in endpoints):continue
            identifier=f'known-body-edge-{view}-{index}'
            target=canvas.line(identifier,[page(p,view) for p in world],'construction',view)
            if canvas.by_id[target]['type']=='polyline':
                source_paths[target]=dict(points=deepcopy(world),curve_type='line',source_id='original-body-edge-'+str(index))
            else:point_sources[target]=deepcopy(world[0])
            action=canvas.action('draw-'+identifier,[target],endpoints,
                '连接已知顶点的实际原体棱线',
                '两个端点的本视图投影已经给出；按同源原体的真实邻接关系连成有限棱线。',duration=650,hold=150)
            first=first or action
        if first:
            overlay['lines'].append(dict(id='known-body-edge-'+str(index),points=world,
                role='construction',color=BLUE,width_px=1.2,action_id=first))


def build_solid_textbook_lesson(case):
    """Construct exactly the missing views/marks specified by the textbook.

    Outlines and silhouettes come from the final BRep. Surface-mark visibility
    uses the fixture's independently ray-tested runs, never a guessed face type.
    Original-body givens retire when the completed cut-body view is drawn.
    """
    from cad_projection import project_shape
    from projection_teaching import _scene_layout
    from drawing_capabilities import axonometric_only
    spatial=axonometric_only(case.get('input_views'))
    if spatial:
        if case.get('given_views'):raise ValueError('An axonometric-only problem cannot supply orthographic givens')
        case=dict(case,given_views=[])
    shape=case['shape'];points=case['points']
    geometry_points=dict(points)
    for item in case.get('lines',[]):
        for i,p in enumerate(item['points']):geometry_points[f"{item['id']}-{i}"]=p
    scale,origins,_,_=_scene_layout(geometry_points,shape)
    page=lambda p,v:list(project_point(p,v,origins[v],scale))
    native=lambda p,v:[origins[v][0]+scale*p[0],origins[v][1]-scale*p[1]]
    canvas=ConstructionCanvas()
    views={v:dict(label=VIEW_LABELS[v],bounds=b) for v,b in
           [('front',[50,25,660,505]),('top',[50,550,660,505]),('left',[810,25,430,505])]}
    views.update(iso=dict(label='同源实体与构造',bounds=[1250,575,465,465]),guide=dict(label='投影对应',bounds=[50,25,1660,1030]))
    overlay=dict(version=2,kind='primitives',label='实体上的定位与作图',unit='mm',source_mode=case.get('source_mode','proportional'),
                 points=[],lines=[],faces=[])
    projections={v:project_shape(shape,v,deflection=.12,include_sources=v!='iso') for v in ('front','top','left','iso')}
    projection_sources={}
    projection_point_sources={}
    source_by_view=case.get('given_shape_by_view',{v:'final' for v in case['given_views']})
    original_projections={}
    original_ids={v:[] for v in ('front','top','left')}
    given_outline_ids=[]
    for view in ('front','top','left'):
        bx,by,_,_=views[view]['bounds']
        canvas.text('title-'+view,[bx+40,by+37],VIEW_LABELS[view],view=view,size=25)
        if view not in case['given_views']:continue
        original=source_by_view.get(view)=='original'
        if original:
            original_projections[view]=project_shape(case.get('original_shape',shape),view,deflection=.12)
        paths=_given_projection_paths(case,view,original_projections[view] if original else projections[view])
        for visibility in ('hidden','visible'):
            for index,path in enumerate(paths[visibility]):
                identifier=f'given-outline-{view}-{visibility}-{index}'
                canvas.line(identifier,[native(p,view) for p in path],'given',view)
                canvas.by_id[identifier]['line_type']=visibility
                given_outline_ids.append(identifier)
                if original:original_ids[view].append(identifier)
    # Exact fallback reference when no GPU is available; excluded in exercises.
    iso_paths=projections['iso']['visible']
    if spatial and 'iso' not in case['input_views']:
        from ch56_catalog import solid_view
        iso_paths=solid_view(shape,'cabinet')['visible']
    iso_points=[p for path in iso_paths for p in path]
    bounds=[min(p[i] for p in iso_points) for i in range(2)]+[max(p[i] for p in iso_points) for i in range(2)]
    iscale=min(400/max(1,bounds[2]-bounds[0]),400/max(1,bounds[3]-bounds[1]))
    for index,path in enumerate(iso_paths):
        canvas.line('iso-reference-'+str(index),[[1490+iscale*(p[0]-(bounds[0]+bounds[2])/2),800-iscale*(p[1]-(bounds[1]+bounds[3])/2)] for p in path],'given' if spatial else 'solution','iso')
    canvas.text('title-iso',[1260,547],'同源实体 · 可旋转','given','iso',GRAY,24)
    ids={};point_action={};label_counts={}
    initial=case.get('initial_point_views',{})
    given=set(case.get('given_points',[]));results=set(case.get('result_points',[]))
    def label_xy(xy):
        key=tuple(round(t,2) for t in xy);count=label_counts.get(key,0);label_counts[key]=count+1
        return [xy[0]+10,xy[1]-11+count*24]
    def mark(name,view,layer,source_ids=(),description=''):
        if (view,name) in ids:return ids[(view,name)]
        xy=page(points[name],view);identifier=f'point-{view}-{name}'
        point_id=canvas.point(identifier,xy,layer,view)
        text=projection_label(name,view)
        if case.get('point_visibility',{}).get(name,{}).get(view) is False:text='('+text+')'
        label_id=canvas.text(identifier+'-label',label_xy(xy),text,layer,view,BLUE if layer=='construction' else BLACK,22)
        ids[(view,name)]=point_id
        if layer!='given':
            aid=canvas.action('mark-'+identifier,[point_id,label_id],list(source_ids),'确定 '+text,
                              description or case.get('point_methods',{}).get(name,{}).get('description','按实际曲面与投影关系定位。'),
                              layer,duration=300,hold=450)
            point_action.setdefault(name,aid)
        return point_id
    for name,p in points.items():
        for view in ('front','top','left'):
            if VIEW_PLANES[view] in initial.get(name,[]):mark(name,view,'given')
        if name in given:
            overlay['points'].append(dict(id='world-'+name,at=list(p),label=name,role='object',color=BLACK,size_px=6))
    initial_point_ids=list(ids.values())
    sources=given_outline_ids+initial_point_ids
    if spatial:sources=['iso-reference-'+str(i) for i in range(len(iso_paths))]
    if not sources:sources=[canvas.text('source-note',[100,100],'由题设几何开始','given','guide')]
    canvas.action('observe-givens',[],sources[:12],'观察题设与所属曲面','；'.join(case['known']),'given',duration=800)
    _draw_given_vertex_edges(canvas,case.get('original_shape',shape),points,ids,case['given_views'],page,
                             overlay,projection_sources,projection_point_sources)
    line_records={item['id']:item for item in case.get('lines',[])}
    line_bindings={};processed_lines=set();processed_points=set()
    def paths_for(item,view):
        return _projected_line_paths(item,view,projections[view])
    # A given surface mark is confined to the projections actually supplied.
    for item in line_records.values():
        if item.get('role')=='given':
            for view in item.get('views',case.get('initial_line_views',{}).get(item['id'],[])):
                if view not in VIEW_PLANES:continue
                identifier=f'given-line-{item["id"]}-{view}'
                canvas.line(identifier,[page(p,view) for p in item['points']],'given',view)
                line_bindings[(item['id'],view)]=[identifier]
            processed_lines.add(item['id'])
            continue
        names=item.get('point_names',[])
        if item.get('role')!='solution':continue
        for view in ('front','top','left'):
            if view not in case.get('initial_line_views',{}).get(item['id'],[]):continue
            if item['id'] in case.get('given_solution_mask_by_view',{}).get(view,[]):continue
            for run_index,(visible,path) in enumerate(paths_for(item,view)):
                identifier=f'given-mark-{item["id"]}-{view}-{run_index}'
                canvas.line(identifier,[native(p,view) for p in path],'given',view)
                canvas.by_id[identifier]['line_type']='visible' if visible else 'hidden'
                line_bindings.setdefault((item['id'],view),[]).append(identifier)
    def draw_line(item,selected_views=None):
        if item['id'] in processed_lines:return
        processed_lines.add(item['id']);layer=item.get('role','construction');first=None
        order=[v for v in ('front','top','left') if not selected_views or v in selected_views]
        for view in order:
            if (item['id'],view) in line_bindings:continue
            for run_index,(visible,path) in enumerate(paths_for(item,view)):
                if len(path)<2:continue
                identifier=f'line-{item["id"]}-{view}-{run_index}'
                element=canvas.line(identifier,[native(p,view) for p in path],layer,view)
                canvas.by_id[element]['line_type']='visible' if visible else 'hidden'
                source=_line_source(item,view,path,projections[view],visible)
                if canvas.by_id[element]['type']=='polyline':
                    projection_sources[element]=source
                else:projection_point_sources[element]=source['points'][0]
                aid=canvas.action('draw-'+identifier,[element],[],item.get('title',item['id'])+' · '+VIEW_LABELS[view],
                                  item.get('description','依据原题方法作图。'),layer,duration=1400 if len(path)>16 else 900,hold=400)
                first=first or aid;line_bindings.setdefault((item['id'],view),[]).append(element)
        if first and sum(math.dist(a,b) for a,b in zip(item['points'],item['points'][1:]))>1e-8:
            overlay['lines'].append(dict(id='world-'+item['id'],points=deepcopy(item['points']),role='object' if layer=='solution' else 'construction',
                                        color=BLACK if layer=='solution' else BLUE,width_px=2 if layer=='solution' else 1.3,action_id=first))
    def solve_point(name,description=''):
        if name in processed_points:return
        # A known world point may still lack one paper projection.  Complete
        # each (view, point) pair, prioritizing the views actually supplied.
        order=list(dict.fromkeys([*case['given_views'],*VIEW_PLANES]))
        for view in order:
            if (view,name) in ids:continue
            source_ids=[ids[(other,name)] for other in order if (other,name) in ids]
            layer='solution' if name in results or view not in case['given_views'] else 'construction'
            mark(name,view,layer,source_ids,description)
        if name in point_action and not any(p['id']=='world-'+name for p in overlay['points']):
            overlay['points'].append(dict(id='world-'+name,at=list(points[name]),label=name,role='object' if name in results else 'construction',
                                         color=BLACK if name in results else BLUE,size_px=6,action_id=point_action[name]))
        processed_points.add(name)
    for event in case.get('sequence',[]):
        event_lines=[line_records[k] for k in event.get('line_ids',[]) if k in line_records]
        for item in event_lines:
            if item.get('role')!='solution':draw_line(item)
        for name in event.get('point_ids',[]):solve_point(name,event.get('description',''))
        for item in event_lines:
            if item.get('role')=='solution':draw_line(item,[v for v in event.get('view_ids',[]) if v in VIEW_PLANES] or None)
    for item in line_records.values():
        if item['id'] not in processed_lines and item.get('role')!='solution':draw_line(item)
    for name in points:solve_point(name)
    for item in line_records.values():
        if item['id'] not in processed_lines:draw_line(item)
    point_sources={**projection_point_sources,**{identifier:points[name] for (view,name),identifier in ids.items()}}
    final_views=[view for view in VIEW_PLANES if not (view in case['given_views'] and not original_ids[view]
                 and not case.get('given_solution_mask_paths',{}).get(view))]
    if not spatial:_prepare_contour_points(canvas,projections,[(v,v) for v in final_views],native,point_sources)
    for view in final_views:
        if spatial:_prepare_contour_points(canvas,projections,[(view,view)],native,point_sources)
        first_action=None
        for visibility in ('hidden','visible'):
            for index,path in enumerate(projections[view][visibility]):
                identifier=f'final-outline-{view}-{visibility}-{index}'
                target=canvas.line(identifier,[native(p,view) for p in path],'solution',view)
                canvas.by_id[target]['line_type']=visibility
                if canvas.by_id[target]['type']=='polyline':
                    projection_sources[target]=deepcopy(projections[view]['source_paths'][visibility][index])
                aid=canvas.action('draw-'+identifier,[target],[], '完成'+VIEW_LABELS[view]+'轮廓',
                                  '轮廓及实虚线由本例最终实体的真实遮挡关系确定。','solution',duration=1000,hold=200)
                first_action=first_action or aid
        if first_action:
            for identifier in original_ids[view]:canvas.by_id[identifier]['hide_after_action_id']=first_action
    answer=canvas.text('check-result',[1260,1050],'核对截线、所属面与显隐','solution','guide',size=22)
    canvas.action('check-result',[answer],list(ids.values())[:12] or sources[:1],'核对教材完整解答',case['answer_summary'],'solution',duration=500,hold=1000)
    model=_solid_model(case,overlay)
    lesson=dict(version=1,title=case['title'],subtitle=case['goal'],scene=dict(version=1,title=case['title'],width=1760,height=1100,elements=canvas.elements),
                steps=canvas.steps,timeline=dict(version=1,actions=canvas.actions),views=views,model3d=model,
                initial_stage=0,auxiliary_visible=True,note=case['parameter_note'],
                teaching_metadata=dict(construction_type='textbook_solid',source_pages=case['source_pages'],notes=case['solution_steps'],
                    parameters={**_safe_parameters(case),'model_parameters':deepcopy(case.get('parameters',{}))},
                    page_scale=scale,page_origins=origins,scene_point_bindings={v+':'+n:i for (v,n),i in ids.items()},
                    source_shapes=source_by_view))
    if spatial:
        stages=[canvas.steps[0]]
        for v in final_views:
            stage=next(a['stage'] for a in canvas.actions if any(t.startswith(('final-support-'+v,'final-outline-'+v)) for t in a['targets']))
            stages.append(dict(id='phase-'+v,stage=stage,title='绘制'+{'front':'主视图','top':'俯视图','left':'左视图'}[v],
                               description={'front':'从轴测实体量取长度和高度。','top':'将长度从主视图传下，向深度基准量取宽度。','left':'主视平高、俯视经 45° 基线转宽。'}[v],disclosure='solution'))
        lesson['steps']=[*stages,canvas.steps[-1]]
    constrain_projection_lesson(lesson,origins,scale,given_views=case['given_views'],input_views=case.get('input_views'),source_paths=projection_sources,
                                point_sources=point_sources)
    ordinary=not any(case.get(k) for k in ('points','lines','sequence','given_solution_mask_paths','given_solution_mask_by_view'))
    if ordinary and (spatial or len(case['given_views'])==2 and len(final_views)==1 and not any(original_ids.values())):
        from composite_workflow import compile_lesson
        lesson=compile_lesson(lesson)
    validate_lesson(lesson)
    checks=deepcopy(case['checks'])
    checks.append(dict(name='同源实体 STEP 已回读核验',measured=model['step_attachment']['verification_status'],expected='passed',
                       passed=model['step_attachment']['verification_status']=='passed'))
    if not checks or any(not c['passed'] for c in checks):raise ValueError('Textbook solid validation failed: '+case['id'])
    return lesson,checks


def build_solid_plane_change_lesson(case):
    """Solve a real solid's section, then change planes for its true shape.

    The original V/H charts and the new chart use one unfolded coordinate
    system. W is aligned to the same height datum. The full BRep remains the
    3D object, with the actual plane-change construction rendered on top.
    """
    from cad_projection import project_shape
    from projection_plane_change import ProjectionSystem
    from projection_textbook_lesson import build_plane_change_lesson
    shape=case['shape'];initial=ProjectionSystem.from_dict(case['plane_changes'][0]['previous_system'])
    final_system=ProjectionSystem.from_dict(case['plane_changes'][-1]['system'])
    new_plane=case['plane_changes'][-1]['new_name']
    source_by_view=case.get('given_shape_by_view',{v:'final' for v in case['given_views']})
    original=case.get('original_shape',shape)
    final_projections={v:project_shape(shape,v,deflection=.12,include_sources=True) for v in ('front','top','left')}
    prepared={k:deepcopy(v) for k,v in case.items() if k not in ('shape','original_shape')}
    prepared.update(reserve_side_view=True,initial_paths=[],construction_sequence=[],paper_constructions=[])
    for view,plane in [('front','V'),('top','H')]:
        if view not in case['given_views']:continue
        context=_given_projection_paths(case,view,project_shape(original if source_by_view.get(view)=='original' else shape,view,deflection=.12))
        for visibility in ('hidden','visible'):
            for index,path in enumerate(context[visibility]):
                prepared['initial_paths'].append(dict(id=f'body-source-{view}-{visibility}-{index}',view=plane,
                    points=[[p[0],-p[1]] for p in path],line_type=visibility))
    for item in case.get('given_lines',[]):
        for view in item.get('views',[]):
            if view not in ('front','top'):continue
            plane=VIEW_PLANES[view]
            prepared['initial_paths'].append(dict(id=f'given-trace-{item["id"]}-{view}',view=plane,
                points=[list(initial.project(plane,p)) for p in item['points']],line_type='visible'))
    # Initial V/H solution curves follow the same exact visibility as the
    # standalone solid lessons; new-plane true-shape curves remain complete.
    for item in prepared.get('lines',[]):
        if item.get('boundary_curve') or item.get('visibility_runs'):
            item['projected_paths']={plane:[dict(points=[[p[0],-p[1]] for p in path],
                 line_type='visible' if visible else 'hidden')
                 for visible,path in _projected_line_paths(item,view,final_projections[view])]
                 for view,plane in [('front','V'),('top','H')]}
    line_records={item['id']:item for item in prepared.get('lines',[])}
    seen_lines=set();seen_points=set(case['given_points'])
    for event in case.get('sequence',[]):
        construction=[identifier for identifier in event.get('line_ids',[]) if line_records[identifier].get('role')=='construction']
        solution=[identifier for identifier in event.get('line_ids',[]) if line_records[identifier].get('role')=='solution']
        for identifier in construction:
            if identifier not in seen_lines:
                prepared['construction_sequence'].append(dict(kind='line',id=identifier));seen_lines.add(identifier)
        for name in event.get('point_ids',[]):
            if name not in seen_points:
                prepared['construction_sequence'].append(dict(kind='point',id=name));seen_points.add(name)
        for identifier in solution:
            if identifier not in seen_lines:
                prepared['construction_sequence'].append(dict(kind='line',id=identifier));seen_lines.add(identifier)
    forward=list(case['plane_changes'][0]['points'])
    for name in forward:
        if name not in seen_points:prepared['construction_sequence'].append(dict(kind='point',id=name));seen_points.add(name)
    prepared['forward_points']=forward
    for index,change in enumerate(case['plane_changes'],1):
        prepared['construction_sequence'].append(dict(kind='plane_change',change_index=index,point_names=list(change['points'])))
    # The full source curve, not chords between a handful of sample points,
    # supplies the true-shape answer (especially the cone's complete ellipse).
    for item in case.get('solution_lines',[]):
        if not item.get('boundary_curve'):continue
        identifier='true-shape-'+item['id']
        prepared['paper_constructions'].append(dict(id=identifier,kind='polyline',generation=len(case['plane_changes']),plane=new_plane,
            points=[list(final_system.project(new_plane,p)) for p in item['points']],role='solution',title='绘制断面真形',
            description='把同一条真实截交曲线正投影到平行截面的新面，曲线完整保留，不以折线连少量特征点代替。'))
        prepared['construction_sequence'].append(dict(kind='paper',id=identifier))
    if not prepared['paper_constructions']:
        raise ValueError('A section true-shape lesson requires its complete verified boundary curve')
    lesson,checks=build_plane_change_lesson(case,case['points'],case['plane_changes'],[],checks=case['checks'],
        notes=case['solution_steps'],given_points=case['given_points'],fixture=prepared,result_caption='实际截线 · 换面求真形')
    metadata=lesson['teaching_metadata'];scale=metadata['page_scale'];origin=metadata['page_origin']
    page=lambda xy:[origin[0]+scale*xy[0],origin[1]+scale*xy[1]]
    bounds=original.BoundingBox();side_x=1260+(430-scale*bounds.ylen)/2+scale*bounds.ymax
    side=lambda p:[side_x-scale*p[1],origin[1]-scale*p[2]]
    canvas=ConstructionCanvas();canvas.elements=lesson['scene']['elements'];canvas.by_id={e['id']:e for e in canvas.elements}
    canvas.actions=lesson['timeline']['actions'];canvas.steps=lesson['steps']
    projection_sources={}
    projection_point_sources={}
    # The base renderer keeps the complete initial-chart curves. Bind those
    # real targets as well as the appended final HLR, including clipped runs.
    for item in case.get('lines',[]):
        for view,plane in [('front','V'),('top','H')]:
            paths=_projected_line_paths(item,view,final_projections[view])
            for index,(visible,path) in enumerate(paths):
                identifier=f'event-{item["id"]}-{plane}'+('' if index==0 else '-'+str(index))
                if identifier in canvas.by_id:
                    source=_line_source(item,view,path,final_projections[view],visible)
                    if canvas.by_id[identifier]['type']=='polyline':projection_sources[identifier]=source
                    else:projection_point_sources[identifier]=source['points'][0]
    lesson['views']['left']=dict(label='侧面投影 · W',bounds=[1250,30,465,520])
    canvas.text('side-view-label',[1260,45],'侧面投影 · W','given','left',size=25)
    left_source=[]
    if 'left' in case['given_views']:
        context=_given_projection_paths(case,'left',project_shape(original if source_by_view.get('left')=='original' else shape,'left',deflection=.12))
        for visibility in ('hidden','visible'):
            for index,path in enumerate(context[visibility]):
                identifier=f'body-source-left-{visibility}-{index}'
                canvas.line(identifier,[[side_x+scale*p[0],origin[1]-scale*p[1]] for p in path],'given','left')
                canvas.by_id[identifier]['line_type']=visibility;left_source.append(identifier)
    for name in case['result_points']:
        xy=side(case['points'][name]);identifier='side-result-'+name
        point=canvas.point(identifier,xy,'solution','left')
        label=canvas.text(identifier+'-label',[xy[0]+9,xy[1]-10],projection_label(name,'left'),'solution','left',size=20)
        canvas.action('mark-'+identifier,[point,label],[],'确定截点的侧投影 '+name,'从同一空间截点传递高度和深度。','solution',duration=300)
    point_sources=dict(projection_point_sources)
    for name,point in case['points'].items():
        identifiers=['side-result-'+name]+[prefix+plane+'-'+name for prefix in ('initial-','event-point-') for plane in ('V','H')]
        point_sources.update({identifier:point for identifier in identifiers if identifier in canvas.by_id})
    final_views=[(view,plane) for view,plane in [('front','V'),('top','H'),('left','left')]
                 if not (view in case['given_views'] and source_by_view.get(view)=='final'
                         and not case.get('given_solution_mask_paths',{}).get(view))]
    native=lambda p,v:page([p[0],-p[1]]) if v!='left' else [side_x+scale*p[0],origin[1]-scale*p[1]]
    _prepare_contour_points(canvas,final_projections,final_views,native,point_sources)
    for view,plane in final_views:
        first_action=None
        for visibility in ('hidden','visible'):
            for index,path in enumerate(final_projections[view][visibility]):
                xy=([page([p[0],-p[1]]) for p in path] if view!='left' else [[side_x+scale*p[0],origin[1]-scale*p[1]] for p in path])
                identifier=f'final-solid-{view}-{visibility}-{index}'
                target=canvas.line(identifier,xy,'solution',plane)
                canvas.by_id[target]['line_type']=visibility
                if canvas.by_id[target]['type']=='polyline':
                    projection_sources[target]=deepcopy(final_projections[view]['source_paths'][visibility][index])
                aid=canvas.action('draw-'+identifier,[target],[],'完成切后实体的'+VIEW_LABELS[view],
                                  '以实际保留实体的遮挡关系判定实线与虚线；原体参考轮廓退出。','solution',duration=1000,hold=250)
                first_action=first_action or aid
        if first_action:
            for identifier in [e['id'] for e in canvas.elements if e['id'].startswith('body-source-'+view+'-')]:
                canvas.by_id[identifier]['hide_after_action_id']=first_action
    overlay=lesson['model3d']
    lesson['model3d']=_solid_model(case,overlay)
    metadata['construction_type']='solid_plane_change'
    metadata['parameters']={**_safe_parameters(case),'model_parameters':case.get('parameters',{}),'changes':case['plane_changes']}
    # Adding W changes the scope: the base two-view/new-plane certificate must
    # be replaced by an ordinary three-view contract for this appended work.
    if lesson.get('projection_contract',{}).get('kind')=='geometric':
        del lesson['projection_contract']
    constrain_projection_lesson(lesson,
        {'front':origin,'top':origin,'left':[side_x,origin[1]]},scale,
        given_views=case['given_views'],view_aliases={'front':'V','top':'H','left':'left'},source_paths=projection_sources,
        point_sources=point_sources)
    validate_lesson(lesson)
    checks.append(dict(name='同源实体 STEP 已回读核验',measured=lesson['model3d']['step_attachment']['verification_status'],
                       expected='passed',passed=lesson['model3d']['step_attachment']['verification_status']=='passed'))
    return lesson,checks
