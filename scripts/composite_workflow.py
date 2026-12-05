"""Plan a single model-led lesson from CAD contours, known-view datums and spatial extents."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
from copy import deepcopy
from math import dist,hypot
from composite_axes import study_features,projected_axes,chart

VIEWS=('front','top','left')
NAMES={'front':'主视图','top':'俯视图','left':'左视图'}
POSE={'front':'正面','top':'上方','left':'左侧'}
AXES={'front':('长','高'),'top':('长','宽'),'left':('宽','高')}


def stroke_order(element):
    """Rank the actual projected locus; a 3D circle viewed edge-on is a straight line."""
    pts=element['points'];xs,ys=zip(*pts);w=max(xs)-min(xs);h=max(ys)-min(ys)
    tolerance=max(.0001,.00001*max(w,h))
    if min(w,h)<=tolerance:family=0
    else:
        x,y=pts[0];dx,dy=pts[-1][0]-x,pts[-1][1]-y;span=hypot(dx,dy)
        straight=span>tolerance and all(abs((u-x)*dy-(v-y)*dx)<=span*tolerance for u,v in pts)
        family=2 if straight else 1
    return (element.get('line_type')=='hidden',family,-max(w,h),min(xs),min(ys),element['id'])


def circle_caption(edge,features,view,origin,scale):
    """Name a circular contour by its geometric role and relative concentric radius."""
    points=edge['points']
    if len(points)<5:return None
    for feature in features:
        if hypot(*chart(view,feature['n']))>1e-6:continue
        center=paper(chart(view,feature['a']),origin,scale)
        radius=feature['r']*scale
        if not all(abs(dist(p,center)-radius)<max(.02,radius*.00015) for p in points):continue
        rings={round(f['r'],4) for f in features if hypot(*chart(view,f['n']))<1e-6 and
               dist(chart(view,f['a']),chart(view,feature['a']))<1e-4}
        r=round(feature['r'],4)
        location='最内圈' if r==min(rings) else '最外圈' if r==max(rings) else '中间圈'
        is_bore=any(f['kind']=='bore' and round(f['r'],4)==r and hypot(*chart(view,f['n']))<1e-6 and
                    dist(chart(view,f['a']),chart(view,feature['a']))<1e-4 for f in features)
        return ('孔口圆边' if is_bore else '圆形轮廓')+('（同心'+location+'）' if len(rings)>1 else '')
    return None


def view_box(bounds,view):
    x,y,z,X,Y,Z=bounds
    return {'front':(x,z,X,Z),'top':(x,y,X,Y),'left':(-Y,z,-y,Z)}[view]


def paper(p,origin,scale):
    return [origin[0]+p[0]*scale,origin[1]-p[1]*scale]


def rectangle(bounds,v,origin,scale):
    u,h,U,H=view_box(bounds,v)
    return [paper(p,origin,scale) for p in ((u,h),(U,h),(U,H),(u,H),(u,h))]


def transform(element,previous,origins,scale):
    e=deepcopy(element);v=e['view']
    if v not in VIEWS:return e
    o=previous['origins'][v];p=origins[v];ratio=scale/previous['scale']
    def project(xy):return [p[j]+(xy[j]-o[j])*ratio for j in range(2)]
    if 'points' in e:e['points']=[project(xy) for xy in e['points']]
    for attr in ('at','center'):
        if attr in e:e[attr]=project(e[attr])
    if 'radius' in e:e['radius']*=ratio
    return e


FRAME_INK=dict(line_type='hidden',color='#8493a0',width=.7,opacity=.82)
FINISH_ACTION='finish-drawing'
FINISH_NOTE='收起作图包围框，核对各视图的实体轮廓、遮挡边和孔中心线。'


def add_finished_sheet(doc):
    stage=len(doc['steps'])
    doc['steps'].append(dict(id=f'phase-{stage}',stage=stage,title='最终成图',description=FINISH_NOTE,disclosure='solution'))
    ref=doc['timeline']['actions'][-1]['sources'][0]
    doc['timeline']['actions'].append(dict(id=FINISH_ACTION,stage=stage,title='最终成图',description=FINISH_NOTE,
        kind='observe',targets=[],sources=[ref],disclosure='solution',duration_ms=280,hold_ms=700))


def compile_lesson(projected,*,given_views=None):
    from projection_constraints import constrain_projection_lesson
    from completion_datums import probes,guides,axis_probes,outline
    doc=deepcopy(projected)
    old=doc.pop('projection_contract')
    previous=doc.pop('drawing_workflow',{})
    doc.pop('dimension_contract',None)
    model=doc.get('model3d',{})
    bounds=model.get('bounds')
    given=set(old['given_views'] if given_views is None else given_views)
    if given and (len(given)!=2 or given-set(VIEWS)):raise ValueError('整视图补全需要两个不同的已知正投影视图')
    targets=[v for v in VIEWS if v not in given]
    candidates=doc.pop('candidate_views',[])
    if given and candidates:
        from completion_datums import check_candidates
        check_candidates(candidates,given,targets[0])
    scale,orig=old['scale'],old['origins']
    elems=doc['scene']['elements'];old_by={e['id']:e for e in elems}
    old_strokes={r['target']:r for r in old['strokes'] if r.get('role')!='construction'}
    if not given and bounds is None:raise ValueError('从轴测实体布图需要已核实的长、宽、高')
    model.pop('teaching_primitives',None)
    elems[:]=[]
    for e in old_by.values():
        if e['id'].startswith(('label-','title-')) and e['type']=='text' and e['view'] in (*VIEWS,'iso'):
            e['text']=NAMES.get(e['view'],'同源模型')+(' · 已知' if e['view'] in given else '')
            e.update(stage=0,layer='given');elems.append(e)
        elif e['view']=='iso' and e['type']=='polyline' and (e['layer']=='given' or any(k in e['id'] for k in ('fallback','reference'))):
            e.update(stage=0,layer='solution' if given else 'given');elems.append(e)
        elif e['view'] in given:
            if outline(e) or e['id'] in old_strokes and e['layer']=='solution':
                e.update(layer='given',stage=0);elems.append(e)
            elif e['layer']=='center':e.update(stage=0);elems.append(e)
    if 'axis_features' in previous:features=previous['axis_features']
    elif 'step_attachment' in model:features=study_features(model['step_attachment'])
    else:raise ValueError('需确认孔轴、孔深及遮挡关系，或提供能验证这些条件的实体。')
    frames={v:'layout-box-'+v for v in targets}
    controls=dict(version=4,layout_frames=frames,axis_features=features,centerlines={},guide_policy='per-stroke',
                  bounds=bounds,orientations={},given_views=[v for v in VIEWS if v in given],axis_evidence={})
    doc.update(drawing_workflow=controls,timeline=dict(version=1,actions=[]),steps=[],initial_stage=0,auxiliary_visible=True)
    doc['scene'].update(version=1,title=doc['title'])
    source=next(e['id'] for e in elems if e['view'] in given and outline(e)) if given else old['model_reference']
    actions=doc['timeline']['actions'];supports={}
    def phase(title,note):
        stage=len(doc['steps'])
        doc['steps'].append(dict(id=f'phase-{stage}',stage=stage,title=title,description=note,disclosure='given' if stage==0 else 'solution'))
        return stage
    def act(stage,key,title,note,kind='observe',items=(),sources=(),hold=300):
        for e in items:
            e['stage']=stage;elems.append(e)
        actions.append(dict(id=key,stage=stage,title=title,description=note,kind=kind,targets=[e['id'] for e in items],
                            sources=list(dict.fromkeys(sources or [source])),disclosure='solution',duration_ms=650 if kind=='draw' else 280,hold_ms=hold))
        return key
    def helper(key,points=None,text=None,at=None,**kw):
        common=dict(id=key,layer='construction',view='guide',color='#277b9d',**kw)
        if points is None:return dict(common,type='text',text=text,at=at,size=19,anchor='middle')
        return dict(common,type='polyline',points=points,width=1.05,line_type='visible')
    boxes={}
    layout=phase('由已知视图确定待补图位' if given else '按长、宽、高布置图位',
                '先传递两个已知视图的外形极限，定出待补视图的位置和范围。' if given else '按同一实体的长、宽、高和同一比例布置三个正投影视图。')
    act(layout,'place-views','辨认已知条件',doc['steps'][layout]['description'],hold=420)
    for v in targets:
        refs=[source]
        if given:
            box,rows=probes(elems,v,orig)
            refs=guides(rows,box,orig,'box-'+v,act,layout)
        else:box=rectangle(bounds,v,orig[v],scale)
        boxes[v]=box
        frame=helper(frames[v],box);frame.update(**FRAME_INK,hide_after_action_id=FINISH_ACTION)
        act(layout,'box-'+v,'画'+NAMES[v]+'的细虚线基准框','矩形只限定总体范围，每个特征仍需单独定位。','draw',[frame],refs,hold=380)
    for v in targets:
        name=NAMES[v];box=boxes[v]
        stage=phase('绘制'+name,'先转到'+POSE[v]+'，依据框边和已知条件定位，先定孔轴，再画轮廓。')
        datum=frames[v]
        key=act(stage,'orient-'+v,'从'+POSE[v]+'观察','按当前视向辨认孔、台阶及遮挡关系。',sources=[source,datum],hold=700)
        controls['orientations'][key]=v
        edges=[]
        for stroke in old['strokes']:
            e=old_by[stroke['target']]
            if e['view']==v and stroke.get('role')!='construction':
                edges.append(transform(e,old,orig,scale));supports[e['id']]=stroke['source_geometry']
        edges.sort(key=stroke_order)
        centerlines,requirements=projected_axes(features,v,orig[v],scale)
        controls['centerlines'][v]=requirements
        for e in centerlines:
            cross=any(req['mode']=='cross' and e['id'] in req['targets'] for req in requirements)
            title='定圆心 · 画横向中心线' if cross and abs(e['points'][0][1]-e['points'][1][1])<1e-6 else '定圆心 · 画竖向中心线' if cross else '沿孔轴画中心线'
            feature=features[next(req['feature'] for req in requirements if e['id'] in req['targets'])]
            midpoint=[(a+b)/2 for a,b in zip(feature['a'],feature['b'])]
            point=paper(chart(v,midpoint),orig[v],scale)
            horizontal=abs(e['points'][0][0]-e['points'][1][0])>abs(e['points'][0][1]-e['points'][1][1])
            axis=1 if horizontal else 0
            border=point.copy();border[axis]=box[0][axis]
            ref=[datum,source]
            if given:
                rows=axis_probes(elems,v,orig,midpoint,lambda view,p:paper(chart(view,p),orig[view],scale))
                controls['axis_evidence'][e['id']]=dict(point=point,rows=rows)
                ref.extend(guides(rows,box,orig,'axis-'+e['id'],act,stage,point))
            elif dist(border,point)>1e-5:
                witness=helper('axis-locate-'+e['id'],[border,point],until_stroke='axis-'+e['id'])
                offset=dist(border,point)/scale
                act(stage,'locate-'+e['id'],'从框边量取轴线位置',f'由包围框的'+('下边' if horizontal else '左边')+f'量取 {offset:.4g} mm，定出轴线经过的位置。','draw',[witness],ref,hold=160)
                ref.append(witness['id'])
            act(stage,'axis-'+e['id'],name+' · '+title,'沿确定的位置画细点画线。保留中心线，同轴、重合的部分共用一条线。','draw',[e],ref,hold=160)
        for e in edges:
            vis,family,*_=stroke_order(e)
            curve=circle_caption(e,features,v,orig[v],scale) if family==1 else None
            line=('虚线' if vis else '实线')+' · '+(curve or ('水平或竖直边','圆弧或曲线','斜边')[family])
            act(stage,'ink-'+e['id'],name+' · '+line,'由已定位的点画出图线。轮廓线完成时收起本笔辅助线。','draw',[e],[source,datum],hold=130)
    add_finished_sheet(doc)
    controls['orientations'][FINISH_ACTION]='iso'
    constrain_projection_lesson(doc,orig,scale,given_views=given,input_views=None if given else old['input_views'],source_paths=supports)
    return doc


def validate_workflow(doc):
    f=doc['drawing_workflow'];pc=doc['projection_contract'];actions=doc['timeline']['actions']
    elems={e['id']:e for e in doc['scene']['elements']}
    order={a['id']:i for i,a in enumerate(actions)}
    if f.get('guide_policy')!='per-stroke' or actions[0]['id']!='place-views':raise ValueError('Missing first-angle layout')
    o=pc['origins'];s=pc['scale'];bounds=f['bounds']
    if bounds!=doc.get('model3d',{}).get('bounds') or o['front'][0]!=o['top'][0] or o['front'][1]!=o['left'][1]:
        raise ValueError('Layout must use aligned true dimensions')
    owners={t:i for i,a in enumerate(actions) for t in a['targets']}
    expiry={t:order[e['until_stroke']] for t,e in elems.items() if 'until_stroke' in e}
    frames=f.get('layout_frames',{})
    current=f.get('version')==4
    given=set(pc.get('given_views',[])) if current else set()
    targets=[v for v in VIEWS if v not in given]
    if current:
        if (given!=set(f['given_views']) or len(given) not in (0,2) or 'dimension_contract' in doc or
            any(a['kind']=='dimension' for a in actions) or any(k.startswith(('size-','dim-ink-')) for k in elems)):
            raise ValueError('本版只生成题目要求的正投影图线')
    if frames!={v:'layout-box-'+v for v in targets} or actions[-1]['id']!=FINISH_ACTION or actions[-1]['kind']!='observe':
        raise ValueError('Layout datums must remain until the final drawing')
    last=0
    for v in targets:
        datum=frames[v];box=elems[datum]
        if given:
            from completion_datums import probes,validate_guides
            expected,rows=probes(list(elems.values()),v,o)
            validate_guides(doc,rows,expected,'box-'+v)
            if any(e['view'] in given and e['id'] in owners and e['layer'] in ('solution','given','center') for e in elems.values()):
                raise ValueError('题给视图被重画')
        else:expected=rectangle(bounds,v,o[v],s)
        frame_owner=owners[box['id']]
        if (box['points']!=expected or box['layer']!='construction' or any(box.get(k)!=val for k,val in FRAME_INK.items())
            or box.get('hide_after_action_id')!=FINISH_ACTION or 'until_stroke' in box or actions[frame_owner]['kind']!='draw'
            or actions[frame_owner]['targets']!=[box['id']] or frame_owner>=order['orient-'+targets[0]]):
            raise ValueError('Each measured envelope must be traced with a fine dashed line before the front view')
        camera='orient-'+v;orient=order[camera]
        sizes=[orient] if current else [order[a] for a in f['sizes'][v]]
        lines=[elems[r['target']] for r in pc['strokes'] if elems[r['target']]['view']==v]
        drawn=sorted(lines,key=lambda e:owners[e['id']])
        if f['orientations'].get(camera)!=v or not(last<orient<=sizes[0]<=sizes[-1]<owners[drawn[0]['id']]) or drawn!=sorted(lines,key=stroke_order):
            raise ValueError('Wrong order of view, major sizes or contour strokes')
        if datum not in actions[orient]['sources']:raise ValueError('The orientation must reuse the original layout datum')
        expected_lines,requirements=projected_axes(f['axis_features'],v,o[v],s)
        if f['centerlines'][v]!=requirements:raise ValueError('Missing a bore projection or projected circle')
        for e in expected_lines:
            actual=elems[e['id']];i=owners[e['id']]
            if given:
                from completion_datums import axis_probes
                req=next(r for r in requirements if e['id'] in r['targets'])
                feature=f['axis_features'][req['feature']]
                world=[(a+b)/2 for a,b in zip(feature['a'],feature['b'])]
                xy=paper(chart(v,world),o[v],s)
                rows=axis_probes(list(elems.values()),v,o,world,lambda view,p:paper(chart(view,p),o[view],s))
                if f['axis_evidence'][e['id']]!=dict(point=xy,rows=rows):raise ValueError('孔轴已知图依据错误')
                validate_guides(doc,rows,box['points'],'axis-'+e['id'],xy)
            if (actual['points']!=e['points'] or actual.get('line_type')!='center' or actual['layer']!='center'
                or 'until_stroke' in actual or 'hide_after_action_id' in actual or not sizes[-1]<i<owners[drawn[0]['id']]
                or datum not in actions[i]['sources'] or actions[i]['kind']!='draw'):
                raise ValueError('Draw permanent centerlines using the datum before any hole wall or circle')
        if any(datum not in actions[owners[e['id']]]['sources'] for e in drawn):raise ValueError('Missing layout datum')
        if any(len(r['targets'])!=(2 if r['mode']=='cross' else 1) for r in requirements):raise ValueError('Incomplete centerline')
        last=owners[drawn[-1]['id']]
    next_ink={}
    upcoming=None
    for i in reversed(range(len(actions))):
        if actions[i]['id'].startswith(('ink-','axis-center-')):upcoming=i
        next_ink[i]=upcoming
    for t,e in elems.items():
        if t.startswith(('constraint-','axis-locate-')) and expiry.get(t)!=next_ink[owners[t]]:
            raise ValueError('A per-stroke guide must clear when its own ink is complete')
        if e['layer'] in ('transfer','construction') and t not in frames.values() and e.get('hide_after_action_id')!='orient-front':
            if t not in expiry or not owners[t]<=expiry[t] or actions[expiry[t]]['kind']!='draw':
                raise ValueError('Every temporary aid must expire on a contour stroke')
    for i,a in enumerate(actions):
        if any(i>expiry[k] for k in a['sources'] if k in expiry):raise ValueError('A retired support is used again')
        if a['kind']=='dimension' and i<=last:raise ValueError('Annotation before completion of projection')
    return True
