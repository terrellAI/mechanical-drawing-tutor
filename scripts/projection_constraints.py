"""Executable construction contracts for ordinary orthographic completion.

The solid/geometry solver determines topology and visibility. This module
requires the *displayed construction* to establish every answer stroke's
coordinates before drawing it. Coordinate witnesses are selected only from
completed finite paper geometry; a new computed coordinate is never a given.
Height and depth witnesses may be different points of a supplied outline.
They are coordinate levels, not a claim that their other coordinates coincide.

This module intentionally uses only the standard library: installed compressed
lessons must be verifiable without the optional CAD generation environment.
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

if __package__:
    from .projection_guides import reserve_cad_space, validate_auxiliary_guides, validate_paired_transfers
else:
    # Installation checks may load this file by path under Python -I.
    import importlib.util
    from pathlib import Path
    _spec=importlib.util.spec_from_file_location('drawing_projection_guides',Path(__file__).with_name('projection_guides.py'))
    _guides=importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_guides)
    reserve_cad_space=_guides.reserve_cad_space
    validate_auxiliary_guides=_guides.validate_auxiliary_guides
    validate_paired_transfers=_guides.validate_paired_transfers

TOLERANCE = 1e-5
CANONICAL = ('front', 'top', 'left')


def _close(a, b, tolerance=TOLERANCE):
    return len(a) == len(b) and math.dist(a, b) <= tolerance


def _distance(point, a, b):
    dx, dy = b[0]-a[0], b[1]-a[1]
    length = dx*dx+dy*dy
    t = max(0., min(1., ((point[0]-a[0])*dx+(point[1]-a[1])*dy)/length)) if length else 0.
    return math.hypot(point[0]-a[0]-t*dx, point[1]-a[1]-t*dy)


def _on_element(point, element, tolerance=TOLERANCE):
    kind = element.get('type')
    if kind == 'point':return _close(point, element['at'], tolerance)
    if kind == 'circle':return abs(math.dist(point, element['center'])-element['radius']) <= tolerance
    if kind == 'polyline':
        return any(_distance(point, a, b) <= tolerance for a,b in zip(element['points'], element['points'][1:]))
    return False


def _anchored(point, element):
    """A finite edge endpoint or an actual change of direction fixes both coordinates."""
    if element['type']=='point':
        return _close(point,element['at'])
    if element['type']!='polyline':
        return False
    path=element['points']
    closed=_close(path[0],path[-1])
    if not closed and any(_close(point,p) for p in (path[0],path[-1])):
        return True
    vertices=path[:-1] if closed else path
    for i in (range(len(vertices)) if closed else range(1,len(vertices)-1)):
        if not _close(point,vertices[i]):
            continue
        a,b,c=vertices[i-1],vertices[i],vertices[(i+1)%len(vertices)]
        u=[b[j]-a[j] for j in (0,1)]
        v=[c[j]-b[j] for j in (0,1)]
        if math.hypot(*u)*math.hypot(*v)>TOLERANCE and sum(x*y for x,y in zip(u,v)) < math.cos(math.radians(25))*math.hypot(*u)*math.hypot(*v):
            return True
    return False


def _transverse(point, element, axis):
    """True when a finite curve crosses the constant-coordinate projector."""
    if element['type']=='polyline':
        return any(abs(b[axis]-a[axis])>TOLERANCE and _distance(point,a,b)<=TOLERANCE
                   for a,b in zip(element['points'],element['points'][1:]))
    if element['type']=='circle':
        return _on_element(point,element) and abs(point[1-axis]-element['center'][1-axis])>TOLERANCE
    return False


def required_support_indices(path):
    """Endpoints, extrema, sharp corners and quarter-arclength curve samples.

    Collinear tessellation vertices do not add constraints. Curved outlines keep
    their complete original sampling; these are the points used to construct the
    curve, not replacement geometry or an arbitrary cap on all required points.
    """
    if len(path) < 2:raise ValueError('A stroke needs a finite path')
    indices={0,len(path)-1}
    if all(_distance(p,path[0],path[-1]) <= TOLERANCE for p in path):return sorted(indices)
    for axis in (0,1):
        indices.update((min(range(len(path)),key=lambda i:path[i][axis]),
                        max(range(len(path)),key=lambda i:path[i][axis])))
    lengths=[math.dist(a,b) for a,b in zip(path,path[1:])]
    total=sum(lengths)
    for fraction in (.25,.5,.75):
        reached=0.
        for i,length in enumerate(lengths):
            if reached+length >= total*fraction:
                indices.add(i if total*fraction-reached < length/2 else i+1)
                break
            reached+=length
    for i in range(1,len(path)-1):
        a,b,c=path[i-1:i+2]
        u=[b[j]-a[j] for j in (0,1)];v=[c[j]-b[j] for j in (0,1)]
        norm=math.hypot(*u)*math.hypot(*v)
        if norm and (u[0]*v[0]+u[1]*v[1])/norm < math.cos(math.radians(25)):
            indices.add(i)
    return sorted(indices)


def _path(element):
    if element['type']=='polyline':return element['points']
    if element['type']=='circle':
        x,y=element['center'];r=element['radius']
        return [[x+r,y],[x,y+r],[x-r,y],[x,y-r],[x+r,y]]
    raise ValueError('Construction stroke must be a polyline or circle')


def _layout(lesson, origins, scale, aliases):
    if not isinstance(scale,(int,float)) or isinstance(scale,bool) or not math.isfinite(scale) or scale<=0:
        raise ValueError('Projection scale must be finite and positive')
    aliases=aliases or {v:v for v in CANONICAL}
    if set(aliases)!=set(CANONICAL) or len(set(aliases.values()))!=3:
        raise ValueError('Projection view aliases must identify three distinct views')
    for canonical,actual in aliases.items():
        if actual not in (canonical,{'front':'V','top':'H','left':'W'}[canonical]):
            raise ValueError('Projection view aliases must preserve actual plane identity')
        if canonical in lesson.get('views',{}) and actual!=canonical:
            raise ValueError('A declared ordinary view cannot be excluded through an alias')
    if any(v not in origins or len(origins[v])!=2 or not all(math.isfinite(x) for x in origins[v]) for v in CANONICAL):
        raise ValueError('Each projection needs a finite paper origin')
    if abs(origins['front'][0]-origins['top'][0])>TOLERANCE or abs(origins['front'][1]-origins['left'][1])>TOLERANCE:
        raise ValueError('Ordinary projection layout must align common x and z datums')
    return aliases


def constrain_projection_lesson(lesson, origins, scale, *, given_views=(), input_views=None, view_aliases=None, source_paths=None, point_sources=None):
    """Insert supported construction before answers and attach its certificate.

    Existing element/action IDs remain stable for 3D animation bindings. All
    inserted actions share the consuming action's stage, but occur earlier in
    its actual ordered timeline. The function never promotes geometry to given.
    """
    aliases=_layout(lesson,origins,scale,view_aliases)
    if 'projection_contract' in lesson:
        # A genuine new-plane lesson can subsequently acquire an ordinary side
        # view. Its original scope must then be upgraded, never inherited as an
        # exemption for that newly appended projection.
        if lesson['projection_contract'].get('kind')=='geometric' and all(v in lesson['views'] for v in aliases.values()):
            del lesson['projection_contract']
        else:return validate_projection_contract(lesson,require=True)
    if not all(v in lesson['views'] for v in aliases.values()):
        lesson['projection_contract']=dict(version=1,kind='geometric',reason='Only two ordinary views; use the declared geometric or new-plane construction.',points=[],strokes=[])
        return validate_projection_contract(lesson,require=True)
    inverse={value:key for key,value in aliases.items()}
    given_views={inverse.get(v,v) for v in given_views}
    source_paths=source_paths or {}
    elements=lesson['scene']['elements'];by_id={e['id']:e for e in elements}
    original=list(lesson['timeline']['actions']);actions=[]
    owners={t:a for a in original for t in a['targets']}
    available={e['id'] for e in elements if e.get('stage',0)==0 and e['id'] not in owners}
    completed_actions=set();point_rules={};stroke_rules={};counter=0;stage=0;disclosure='construction'
    contract=dict(version=1,kind='orthographic',views=deepcopy(aliases),origins=deepcopy(origins),scale=scale,
                  source_points=deepcopy(point_sources or {}),given_views=sorted(given_views),points=[],strokes=[])
    from drawing_capabilities import axonometric_only
    spatial=axonometric_only(input_views)
    if spatial:
        evidence=next((e['id'] for e in elements if e.get('view') in {'iso',*input_views} and e['type']=='polyline' and e.get('layer')=='given'),None)
        if not evidence or given_views:raise ValueError('An axonometric-only task requires a pictorial source and three blank views')
        contract.update(input_views=list(input_views),model_reference=evidence)
    lesson['projection_contract']=contract
    if 'guide' not in lesson['views']:
        lesson['views']['guide']=dict(label='投影对应与深度转移',bounds=[0,0,lesson['scene']['width'],lesson['scene']['height']])

    scoped=lesson.get('drawing_workflow',{}).get('guide_policy')=='per-stroke'
    original_ids={a['id'] for a in original}

    def unique(prefix):
        nonlocal counter
        while True:
            counter+=1;identifier=f'constraint-{prefix}-{counter}'
            if identifier not in by_id and identifier not in original_ids:return identifier

    def add(kind,view,**fields):
        identifier=unique(kind)
        e=dict(id=identifier,type=kind,view=aliases.get(view,view),layer='construction',stage=stage,color='#1678b9',**fields)
        elements.append(e);by_id[identifier]=e
        return identifier

    def emit(targets,sources,title,description,kind=None):
        kind=kind or ('draw' if by_id[targets[0]]['type'] in ('polyline','circle') else 'mark')
        identifier=unique('action')
        action=dict(id=identifier,stage=stage,kind=kind,targets=targets,sources=list(dict.fromkeys(sources)),
                    title=title,description=description,disclosure=disclosure,duration_ms=850 if kind=='draw' else 180,hold_ms=160)
        actions.append(action);available.update(targets);completed_actions.add(identifier)
        return action

    def record(rule):
        point_rules[rule['target']]=rule;contract['points'].append(rule)

    def finite_candidates(view):
        actual=aliases[view]
        for identifier in sorted(available):
            e=by_id[identifier]
            if e.get('view')!=actual or e['type'] not in ('point','polyline','circle'):continue
            if e.get('opacity',1)<=0 or (e.get('radius',3)<=0 if e['type']=='point' else e.get('width',1)<=0):continue
            if e.get('hide_after_action_id') in completed_actions:continue
            if e['type']=='point' and e.get('layer')!='given' and identifier not in point_rules:continue
            if e['type']!='point' and e.get('layer')!='given' and identifier not in stroke_rules and not (e.get('layer')=='center' and identifier not in owners):continue
            yield e

    def known_point(view,xy,allow_sample=False):
        return next((e['id'] for e in finite_candidates(view) if e['type']=='point' and _close(e['at'],xy)
                     and (allow_sample or point_rules.get(e['id'],{}).get('method')!='coordinate_sample')),None)

    def mark_on(view,xy,support):
        existing=known_point(view,xy,allow_sample=True)
        if existing:return existing
        target=add('point',view,at=list(xy),radius=3.2)
        emit([target],[support],'在已完成投影上取坐标依据','该点位于引用的有限图线上；它提供本次传递所需的坐标。')
        record(dict(target=target,method='on_path' if _anchored(xy,by_id[support]) else 'coordinate_sample',source=support))
        return target

    def witness(view,axis,value,preferred=None,optional=False):
        candidates=[]
        for e in finite_candidates(view):
            hits=[]
            if e['type']=='point':
                if abs(e['at'][axis]-value)<=TOLERANCE:hits=[e['at']]
            elif e['type']=='polyline':
                for a,b in zip(e['points'],e['points'][1:]):
                    if abs(b[axis]-a[axis])<=TOLERANCE:
                        if abs(a[axis]-value)<=TOLERANCE:
                            p=list(a);other=1-axis
                            if preferred is not None:p[other]=max(min(a[other],b[other]),min(max(a[other],b[other]),preferred))
                            hits.append(p)
                    else:
                        t=(value-a[axis])/(b[axis]-a[axis])
                        if -1e-9<=t<=1+1e-9:hits.append([a[j]+max(0.,min(1.,t))*(b[j]-a[j]) for j in (0,1)])
            else:
                d=value-e['center'][axis];r=e['radius']
                if abs(d)<=r+TOLERANCE:
                    for sign in (-1,1):
                        p=list(e['center']);p[axis]=value;p[1-axis]+=sign*math.sqrt(max(0,r*r-d*d));hits.append(p)
            for p in hits:
                score=(0 if e['type']=='point' else 1,abs(p[1-axis]-(preferred if preferred is not None else 0)),e['id'])
                candidates.append((score,p,e['id']))
        if not candidates:
            if optional:return None
            raise ValueError(f"Projection construction has no completed finite {view} geometry at axis {axis}={value:.9g}; answer coordinates cannot become givens")
        _,p,ref=min(candidates,key=lambda row:row[0])
        return mark_on(view,p,ref)

    miter_id=None
    def miter():
        nonlocal miter_id
        if miter_id:return miter_id
        c=origins['top'][1]-origins['left'][0]
        positions=[]
        for e in elements:
            view=inverse.get(e.get('view'))
            if view not in ('top','left') or e['type'] not in ('point','polyline','circle'):continue
            pts=[e['at']] if e['type']=='point' else _path(e)
            positions += [p[0] if view=='left' else p[1]-c for p in pts]
        low=min(positions or [origins['left'][0]])-18;high=max(positions or [origins['left'][0]])+18
        points=[[low,low+c],[high,high+c]]
        existing=by_id.get('miter-45')
        if existing and existing['id'] in available and existing['type']=='polyline':
            existing['points']=points;miter_id=existing['id']
            label=by_id.get('miter-45-label')
            if label:label['at']=[high+9,high+c+4]
        else:
            miter_id=add('polyline','guide',points=points,width=1.5,line_type='visible')
            by_id[miter_id].update(layer='transfer',color='#c88122')
            emit([miter_id],[],'绘制45°深度转向基线','基线由等比例的俯视、侧视布局确定，覆盖所有需要转移的深度。')
            label=add('text','guide',at=[high+8,high+c],text='45°',size=20)
            emit([label],[miter_id],'标明45°','所有深度转向点都必须落在这条有限基线上。')
        return miter_id

    def leg(a,b,sources,title):
        if _close(a,b):
            target=add('point','guide',at=list(a),radius=2.2)
            emit([target],sources,title+'（重合）','传递距离为零，保留明确的重合关系。')
        else:
            target=add('polyline','guide',points=[list(a),list(b)],width=1.1,line_type='visible')
            emit([target],sources,title,'沿规定的水平或竖直方向传递一个坐标，再与另一条约束相交。')
        return target

    def world_at(geometry):
        if not geometry:return None
        if 'point' in geometry:return contract['source_points'][geometry['point']]
        return source_paths[geometry['stroke']]['points'][geometry['index']]

    def ensure(view,xy,target=None,geometry=None):
        old=known_point(view,xy)
        if old:
            if target is None:return old
            rule=dict(target=target,method='coincident',source=old)
            if geometry:rule['geometry']=geometry
            record(rule);return [old]
        # Reuse an already supplied contour or a previously certified stroke.
        for e in finite_candidates(view):
            if e['type']=='point':continue
            if e.get('layer')=='given' or e['id'] in stroke_rules or (e.get('layer')=='center' and e['id'] not in owners):
                if _anchored(xy,e):
                    if target is None:
                        point=add('point',view,at=list(xy),radius=3.2)
                        emit([point],[e['id']],'重用已定位的端点或折点','此有限图线上的特征点已经确定两个坐标。')
                        record(dict(target=point,method='on_path',source=e['id']))
                        return point
                    rule=dict(target=target,method='on_path',source=e['id'])
                    if geometry:rule['geometry']=geometry
                    record(rule);return [e['id']]
        created=target is None
        if created:target=add('point',view,at=list(xy),radius=3.2)
        world=world_at(geometry)
        preferred_x=origins['front'][0]+scale*world[0] if world else None
        preferred_z=origins['front'][1]-scale*world[2] if world else None
        if spatial and view in ('front','top'):
            if world is None:raise ValueError('A projected feature requires world-space provenance')
            datum=lesson['drawing_workflow']['layout_frames'][view] if scoped else None
            origin=by_id[datum]['points'][0] if datum else origins[view]
            references=[evidence,datum] if datum else [evidence]
            if view=='front':
                corner=[xy[0],origin[1]]
                one=leg(origin,corner,references,'沿长度基准量取横坐标')
                two=leg(corner,xy,[evidence,one],'由基准高度量取特征点的高度')
                refs=[evidence,one,two]
            else:
                front=witness('front',0,xy[0],preferred_z)
                corner=[origin[0],xy[1]]
                one=leg(origin,corner,references,'沿深度基准量取实体的深度')
                two=leg(corner,xy,[evidence,one],'过深度位置作水平辅助线')
                projector=leg(by_id[front]['at'],xy,[front],'从已画主视图向下传递长度')
                refs=[evidence,one,two,front,projector]
            record(dict(target=target,method='model_projection',geometry=geometry,sources=refs))
            if created:
                emit([target],refs,'确定正投影特征点','按实体坐标和当前视向定位。')
                return target
            return refs
        # A point inside an actually supplied view can use a projector and an
        # already supplied coordinate in that same view. No third-view depth
        # transfer is claimed here: the width is already present in this view.
        if world is not None:
            correspondences={'front':[('top',0),('left',1)],'top':[('front',0)],'left':[('front',1)]}
            for other,axis in correspondences[view]:
                if other not in given_views:
                    continue
                curve=next((e for e in finite_candidates(view) if _transverse(xy,e,axis) and
                            (view in given_views or stroke_rules.get(e['id'],{}).get('role')=='construction')),None)
                if curve is None:
                    continue
                preferred=origins['top'][1]-scale*world[1] if other=='top' else (
                    origins['left'][0]-scale*world[1] if other=='left' else preferred_z if axis==0 else preferred_x)
                if view in given_views:
                    ref=witness(other,axis,xy[axis],preferred,optional=True)
                else:
                    # A known corresponding point and an already constructed edge locate the
                    # target without transferring a width the drawn edge already determines.
                    ref=next((e['id'] for e in finite_candidates(other) if e['type']=='point'
                              and e['id'] in contract['source_points'] and _close(contract['source_points'][e['id']],world)
                              and e.get('layer')=='given' and geometry.get('point')),None)
                if ref is None:
                    continue
                projector=leg(by_id[ref]['at'],xy,[ref],'将已知坐标传到有限轮廓的交点')
                sources=[ref,curve['id'],projector]
                record(dict(target=target,method='curve_transfer',sources=sources,geometry=geometry))
                if created:
                    emit([target],sources,'标出投影线与已有轮廓的交点','有限轮廓和跨视图投影线共同确定这一点。')
                    return target
                return sources
        if view in given_views and world is not None:
            if view=='top':
                first=witness('front',0,xy[0],preferred_z);second=witness('top',1,xy[1],xy[0]);mode='front-to-top'
            elif view=='front':
                first=witness('top',0,xy[0],origins['top'][1]-scale*world[1]);second=witness('front',1,xy[1],xy[0]);mode='top-to-front'
            else:
                first=witness('front',1,xy[1],preferred_x);second=witness('left',0,xy[0],xy[1]);mode='front-to-left'
            one=leg(by_id[first]['at'],xy,[first],'沿已知投影传递对应坐标')
            two=leg(by_id[second]['at'],xy,[second],'传递本视图已经给出的另一坐标')
            record(dict(target=target,method='same_view',direction=mode,sources=[first,second],legs=[one,two],geometry=geometry))
            sources=[first,second,one,two]
            if created:
                emit([target],sources,'确定本视图内的构造交点','一项坐标来自对应视图，另一项坐标来自本视图已有的有限几何。')
                return target
            return sources
        if view=='left':
            first=witness('front',1,xy[1],preferred_x);second=witness('top',1,xy[0]+origins['top'][1]-origins['left'][0],preferred_x if world else by_id[first]['at'][0])
            direction='top-to-left';q=[xy[0],by_id[second]['at'][1]]
        elif view=='top':
            first=witness('front',0,xy[0],preferred_z);second=witness('left',0,xy[1]+origins['left'][0]-origins['top'][1],preferred_z if world else by_id[first]['at'][1])
            direction='left-to-top';q=[by_id[second]['at'][0],xy[1]]
        else:
            first=witness('top',0,xy[0]);second=witness('left',1,xy[1]);direction='top-and-left';q=None
        first_xy=by_id[first]['at'];second_xy=by_id[second]['at']
        if world is None:
            compatible=(abs(first_xy[0]-second_xy[0]) if view=='left' else abs(first_xy[1]-second_xy[1]) if view=='top'
                        else abs(first_xy[1]-second_xy[0]-origins['top'][1]+origins['left'][0]))
            if compatible>TOLERANCE:raise ValueError('Source projections do not identify the same point; coordinate-level transfer requires explicit source geometry')
        height=leg(first_xy,xy,[first],'传递高度' if view=='left' else '传递长度')
        rule=dict(target=target,method='transfer',direction=direction,sources=[first,second])
        if geometry:rule['geometry']=geometry
        if q is not None:
            baseline=miter();incoming=leg(second_xy,q,[second,baseline],'将深度传到45°基线')
            turn=add('point','guide',at=q,radius=3.1)
            emit([turn],[incoming,baseline],'确定45°转向点','只在深度传递线与45°基线的交点转向。')
            outgoing=leg(q,xy,[turn,height],'转向并与另一坐标线相交')
            rule.update(miter=baseline,turn=turn,legs=[height,incoming,outgoing])
            sources=[first,second,height,outgoing,turn]
        else:
            other=leg(second_xy,xy,[second],'传递高度')
            rule.update(legs=[height,other]);sources=[first,second,height,other]
        record(rule)
        if created:
            emit([target],sources,'定位待求投影点','两个独立坐标约束都完成后，标出交点。')
            return target
        return sources

    for action in original:
        stage=action['stage'];disclosure='solution' if action['disclosure']=='solution' else 'construction'
        start=len(elements)
        sources=list(action['sources'])
        for target in action['targets']:
            e=by_id[target];view=inverse.get(e.get('view'))
            if view is None:continue
            if e['type']=='point' and e.get('layer') in ('construction','solution'):
                sources.extend(ensure(view,e['at'],target,{'point':target} if target in contract['source_points'] else None))
            elif e['type']=='polyline' and e.get('layer')=='construction':
                path=e['points'];indices=required_support_indices(path)
                support=[known_point(view,path[i]) for i in indices]
                if indices==[0,len(path)-1] and all(ref and ref in action['sources'] for ref in support):
                    rule=dict(target=target,indices=indices,supports=support,role='construction')
                    if target in source_paths:rule['source_geometry']=deepcopy(source_paths[target])
                    contract['strokes'].append(rule);stroke_rules[target]=rule
            elif e['type'] in ('polyline','circle') and e.get('layer')=='solution' and e.get('line_type','visible')!='center':
                path=_path(e);indices=required_support_indices(path)
                support=[ensure(view,path[i],geometry={'stroke':target,'index':i} if target in source_paths else None) for i in indices]
                sources.extend(support)
                rule=dict(target=target,indices=indices,supports=support)
                if target in source_paths:rule['source_geometry']=deepcopy(source_paths[target])
                contract['strokes'].append(rule);stroke_rules[target]=rule
        if scoped and len(elements)>start:
            if len(action['targets'])!=1 or action['targets'][0] not in stroke_rules:
                raise ValueError('Temporary supports require a consuming contour stroke')
            for temporary in elements[start:]:
                temporary['until_stroke']=action['id']
                available.discard(temporary['id'])
            miter_id=None
        action['sources']=list(dict.fromkeys(sources))
        actions.append(action);available.update(action['targets']);completed_actions.add(action['id'])
    lesson['timeline']['actions']=actions
    reserve_cad_space(lesson)
    return validate_projection_contract(lesson,require=True)


def validate_projection_contract(lesson,require=False):
    """Independently check certificate geometry, coverage and execution order."""
    contract=lesson.get('projection_contract')
    if contract is None:
        if require:raise ValueError('Missing projection construction contract')
        return dict(status='not-declared',points=0,strokes=0,transfers=0)
    if not isinstance(contract,dict) or contract.get('version')!=1:
        raise ValueError('Unsupported projection construction contract version')
    validate_auxiliary_guides(lesson)
    if 'drawing_workflow' in lesson:
        from composite_workflow import validate_workflow
        validate_workflow(lesson)
    views=lesson.get('views',{})
    if contract.get('kind')=='geometric':
        if any(v in views for v in ('front','V')) and any(v in views for v in ('top','H')) and any(v in views for v in ('left','right','W')):
            raise ValueError('A three-view lesson cannot bypass the ordinary projection contract')
        validate_paired_transfers(lesson,contract.get('paired_transfers',[]))
        if not contract.get('reason'):raise ValueError('Geometric construction needs its scope reason')
        return dict(status='passed',points=0,strokes=0,transfers=0)
    if contract.get('kind')!='orthographic':raise ValueError('Unknown projection construction kind')
    aliases=_layout(lesson,contract.get('origins',{}),contract.get('scale'),contract.get('views'))
    if not all(v in views for v in aliases.values()):raise ValueError('Contract views must be declared')
    inverse={v:k for k,v in aliases.items()};origins=contract['origins']
    elements={e['id']:e for e in lesson['scene']['elements']};actions=lesson['timeline']['actions']
    owners={};action_by_id={}
    for i,action in enumerate(actions):
        if action['id'] in action_by_id:raise ValueError('Duplicate contract timeline action')
        action_by_id[action['id']]=i
        for t in action['targets']:
            if t not in elements or t in owners:raise ValueError('Invalid construction target ownership')
            owners[t]=i
    points={};strokes={}
    for field,records in (('points',points),('strokes',strokes)):
        if not isinstance(contract.get(field),list):raise ValueError('Contract records must be lists')
        for r in contract[field]:
            if not isinstance(r,dict) or r.get('target') in records or r.get('target') not in elements:
                raise ValueError('Invalid or duplicate construction certificate target')
            records[r['target']]=r

    def element(identifier):
        if identifier not in elements:raise ValueError('Construction references absent geometry: '+str(identifier))
        return elements[identifier]
    def earlier(ref,target):
        e=element(ref)
        if e['type'] in ('point','polyline','circle') and (e.get('opacity',1)<=0 or (e.get('radius',3)<=0 if e['type']=='point' else e.get('width',1)<=0)):
            raise ValueError('Construction cannot use an invisible finite source')
        if ref==target or owners.get(ref,-1)>=owners.get(target,-1):raise ValueError('Construction source must be completed before its target')
        if ref not in owners and e.get('stage',0)!=0:raise ValueError('Undrawn construction source')
        if e.get('hide_after_action_id') in action_by_id and action_by_id[e['hide_after_action_id']]<=owners.get(target,-1):
            raise ValueError('A construction source must still be visible when it is used')
    def dependencies(target,refs):
        if target not in owners:raise ValueError('Constructed target lacks an action')
        actual=actions[owners[target]]['sources']
        for ref in refs:
            earlier(ref,target)
            if ref not in actual:raise ValueError('Construction action omits its geometric dependency')
    def point(identifier):
        e=element(identifier)
        if e['type']!='point':raise ValueError('A point constraint must reference a point')
        if e.get('opacity',1)<=0 or e.get('radius',3)<=0:raise ValueError('A projection point used for construction must be visible')
        if e.get('layer')!='given' and identifier not in points:raise ValueError('Uncertified computed projection point')
        return e['at']
    def segment(identifier,a,b):
        e=element(identifier)
        if e.get('opacity',1)<=0 or e.get('width',1)<=0:raise ValueError('Required transfer geometry must be visible')
        if identifier not in owners:raise ValueError('Every transfer leg requires its own drawing action')
        action=actions[owners[identifier]]
        if _close(a,b):
            if e['type']!='point' or not _close(e['at'],a):raise ValueError('Zero-distance transfer needs explicit coincidence')
            if action['kind']!='mark':raise ValueError('A coincident transfer must be explicitly marked')
        elif e['type']!='polyline' or len(e['points'])!=2 or not _close(e['points'][0],a) or not _close(e['points'][-1],b):
            raise ValueError('Transfer leg must be one exact ordered finite segment')
        elif action['kind']!='draw' or action['targets']!=[identifier] or action['duration_ms']<=0:
            raise ValueError('A nonzero transfer leg must be an actual pen stroke')

    def geometry_point(rule,view,xy):
        geometry=rule.get('geometry')
        if geometry is None:return False
        try:
            if 'point' in geometry:
                if geometry['point']!=rule['target']:raise ValueError('Point geometry must bind its own original target')
                world=contract['source_points'][geometry['point']]
            else:
                source=strokes[geometry['stroke']]['source_geometry']['points']
                index=geometry['index']
                if type(index) is not int or index<0:raise ValueError('Invalid source curve sample index')
                world=source[index]
            if len(world)!=3 or not all(isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) for x in world):
                raise ValueError('Source geometry point must be finite')
            x,y,z=world;u,v={'front':(x,z),'top':(x,y),'left':(-y,z)}[view]
            origin=origins[view];scale=contract['scale']
            if not _close(xy,[origin[0]+scale*u,origin[1]-scale*v],max(TOLERANCE,scale*1e-6)):
                raise ValueError('Constructed point disagrees with its source geometry')
        except (KeyError,IndexError,TypeError) as exc:
            raise ValueError('Point construction has no valid source geometry') from exc
        return True

    if contract.get('input_views'):
        from drawing_capabilities import axonometric_only
        evidence=element(contract.get('model_reference'))
        if (not axonometric_only(contract['input_views']) or contract['given_views'] or evidence['type']!='polyline'
            or evidence.get('view') not in {'iso',*contract['input_views']} or evidence['layer']!='given' or evidence['id'] in owners):
            raise ValueError('The axonometric source must be available at the start')
        sequence=[]
        for e in elements.values():
            if e.get('view') in inverse and e['type'] in ('point','polyline','circle') and e['id'] not in owners:
                raise ValueError('Premature orthographic geometry in axonometric task')
        for a in actions:
            for t in a['targets']:
                if t in strokes and strokes[t].get('role')!='construction':sequence.append(inverse[element(t)['view']])
        if list(dict.fromkeys(sequence))!=list(CANONICAL) or sequence!=sorted(sequence,key=CANONICAL.index):
            raise ValueError('Construct all three views in projection order')
    # Ownership is part of coverage. A computed answer cannot be made initial
    # geometry to evade a validator that only scans timeline targets.
    for identifier,e in elements.items():
        if e.get('view') in inverse and e.get('layer')=='solution' and e['type'] in ('point','polyline','circle'):
            if identifier not in owners:raise ValueError('Ordinary answer geometry must have a construction action')

    source_points=contract.get('source_points',{})
    if not isinstance(source_points,dict):raise ValueError('Named source geometry must be a point mapping')
    for target in source_points:
        e=element(target);view=inverse.get(e.get('view'))
        if e['type']!='point' or view is None:raise ValueError('Named source geometry must bind an actual projection point')
        geometry_point(dict(target=target,geometry={'point':target}),view,e['at'])

    if any(points.get(ref,{}).get('method')=='coordinate_sample' for stroke in strokes.values() for ref in stroke.get('supports',[])):
        raise ValueError('A stroke requires located points, not coordinate samples')

    for target,r in points.items():
        xy=point(target);view=inverse.get(element(target).get('view'));method=r.get('method')
        if view is None:raise ValueError('Certified projection point must belong to its ordinary view')
        has_geometry=geometry_point(r,view,xy)
        if method in ('on_path','coincident','coordinate_sample'):
            ref=r.get('source');source=element(ref);dependencies(target,[ref])
            if source.get('layer')!='given' and ref not in points and ref not in strokes and not (source.get('layer')=='center' and ref not in owners):
                raise ValueError('A computed source curve must itself have a construction certificate')
            if source.get('view')!=element(target).get('view') or not _on_element(xy,source):
                raise ValueError('Point is not on its claimed finite source geometry')
            if method!='coincident' and source['type']=='point':
                raise ValueError('A point datum must reference an already located coincident point')
            if method=='on_path' and not _anchored(xy,source):
                raise ValueError('An arbitrary interior point cannot locate a projection')
            if method=='coincident':
                point(ref)
                if points.get(ref,{}).get('method')=='coordinate_sample':
                    raise ValueError('A coordinate sample alone cannot locate a projection')
            if method=='coordinate_sample' and (target in source_points or element(target)['layer']=='solution'):
                raise ValueError('A coordinate sample cannot replace a constructed answer')
        elif method=='model_projection':
            refs=r.get('sources',[])
            if not contract.get('input_views') or not has_geometry or view not in ('front','top') or len(refs)!=(3 if view=='front' else 5):
                raise ValueError('Invalid spatial projection')
            evidence,one,two=refs[:3]
            if evidence!=contract.get('model_reference'):raise ValueError('Missing axonometric source')
            datum=lesson.get('drawing_workflow',{}).get('layout_frames',{}).get(view)
            origin=element(datum)['points'][0] if datum else origins[view]
            if datum:dependencies(one,[datum])
            corner=[xy[0],origin[1]] if view=='front' else [origin[0],xy[1]]
            segment(one,origin,corner);segment(two,corner,xy)
            dependencies(one,[evidence]);dependencies(two,[evidence,one])
            if view=='top':
                source,projector=refs[3:]
                if element(source)['view']!=aliases['front'] or abs(point(source)[0]-xy[0])>TOLERANCE:raise ValueError('Incorrect length transfer')
                segment(projector,point(source),xy);dependencies(projector,[source])
            dependencies(target,refs)
        elif method=='curve_transfer':
            if not has_geometry or len(r.get('sources',[]))!=3:
                raise ValueError('A curve transfer needs supplied geometry and a finite locus')
            ref,curve,projector=r['sources']
            other=inverse.get(element(ref).get('view'))
            axis={('front','top'):0,('top','front'):0,('front','left'):1,('left','front'):1}.get((view,other))
            locus=element(curve)
            if view not in contract['given_views']:
                world=source_points.get(r['geometry'].get('point'))
                if (world is None or ref not in source_points or not _close(source_points[ref],world)
                    or element(ref).get('layer')!='given' or strokes.get(curve,{}).get('role')!='construction'):
                    raise ValueError('An unsupplied view requires a corresponding given point and an already constructed edge')
            if other not in contract['given_views'] or axis is None or abs(point(ref)[axis]-xy[axis])>TOLERANCE:
                raise ValueError('Incorrect projection direction for curve transfer')
            if locus.get('view')!=aliases[view] or not _transverse(xy,locus,axis) or (locus.get('layer') not in ('given','center') and curve not in strokes):
                raise ValueError('Projector must cross a known finite curve')
            segment(projector,point(ref),xy)
            dependencies(projector,[ref]);dependencies(target,[ref,curve,projector])
        elif method=='same_view':
            if view not in contract.get('given_views',[]) or not has_geometry:
                raise ValueError('Same-view coordinate construction requires supplied geometry and source identity')
            refs=r.get('sources',[]);legs=r.get('legs',[])
            if len(refs)!=2 or len(legs)!=2:raise ValueError('Same-view intersection needs two independent coordinates')
            a,b=map(point,refs)
            wanted={'top':('front-to-top','front'),'front':('top-to-front','top'),'left':('front-to-left','front')}[view]
            if r.get('direction')!=wanted[0] or [element(ref).get('view') for ref in refs]!=[aliases[wanted[1]],aliases[view]]:
                raise ValueError('Wrong same-view coordinate sources')
            valid=(abs(a[0]-xy[0])<=TOLERANCE and abs(b[1]-xy[1])<=TOLERANCE) if view!='left' else (abs(a[1]-xy[1])<=TOLERANCE and abs(b[0]-xy[0])<=TOLERANCE)
            if not valid:raise ValueError('Same-view guides do not intersect at the target')
            segment(legs[0],a,xy);segment(legs[1],b,xy)
            dependencies(legs[0],[refs[0]]);dependencies(legs[1],[refs[1]])
            dependencies(target,[*refs,*legs])
        elif method=='transfer':
            refs=r.get('sources',[])
            if len(refs)!=2 or len(set(refs))!=2:raise ValueError('Projection point needs two independent coordinate sources')
            a,b=map(point,refs);legs=r.get('legs',[])
            if not has_geometry:
                compatible=(abs(a[0]-b[0]) if view=='left' else abs(a[1]-b[1]) if view=='top' else abs(a[1]-b[0]-origins['top'][1]+origins['left'][0]))
                if compatible>TOLERANCE:raise ValueError('Coordinate sources are not projections of the same point')
            direction=r.get('direction')
            wanted={'left':('top-to-left','front','top'),'top':('left-to-top','front','left'),'front':('top-and-left','top','left')}[view]
            if direction!=wanted[0] or [element(ref).get('view') for ref in refs]!=[aliases[v] for v in wanted[1:]]:
                raise ValueError('Projection transfer direction disagrees with its actual source views')
            if view=='left':
                if abs(a[1]-xy[1])>TOLERANCE or abs(b[1]-xy[0]-origins['top'][1]+origins['left'][0])>TOLERANCE:
                    raise ValueError('Side-view height/depth correspondence is false')
                q=[xy[0],b[1]]
            elif view=='top':
                if abs(a[0]-xy[0])>TOLERANCE or abs(b[0]-xy[1]-origins['left'][0]+origins['top'][1])>TOLERANCE:
                    raise ValueError('Top-view length/depth correspondence is false')
                q=[b[0],xy[1]]
            else:
                if abs(a[0]-xy[0])>TOLERANCE or abs(b[1]-xy[1])>TOLERANCE:raise ValueError('Front-view correspondence is false')
                q=None
            if len(legs)!=(3 if q is not None else 2):raise ValueError('Projection needs separate coordinate-transfer legs')
            segment(legs[0],a,xy);dependencies(legs[0],[refs[0]])
            if q is not None:
                baseline=element(r.get('miter'));turn=element(r.get('turn'))
                if baseline['type']!='polyline' or len(baseline['points'])!=2:raise ValueError('Missing finite 45-degree baseline')
                if baseline.get('opacity',1)<=0 or baseline.get('width',1)<=0 or baseline.get('layer') not in ('construction','transfer'):
                    raise ValueError('The 45-degree reference must be visible construction geometry')
                if r['miter'] in owners and (actions[owners[r['miter']]]['kind']!='draw' or actions[owners[r['miter']]]['duration_ms']<=0):
                    raise ValueError('The 45-degree reference must be drawn before use')
                p0,p1=baseline['points'];c=origins['top'][1]-origins['left'][0]
                if math.dist(p0,p1)<=TOLERANCE or any(abs(p[1]-p[0]-c)>TOLERANCE for p in (p0,p1)) or not _on_element(q,baseline):
                    raise ValueError('Turn must lie on the correctly placed finite 45-degree baseline')
                if turn['type']!='point' or not _close(turn['at'],q):raise ValueError('Wrong 45-degree turn intersection')
                if turn.get('opacity',1)<=0 or turn.get('radius',3)<=0:raise ValueError('The 45-degree turn must be a visible point')
                if r['turn'] not in owners or actions[owners[r['turn']]]['kind']!='mark':raise ValueError('The turn must be separately marked')
                segment(legs[1],b,q);dependencies(legs[1],[refs[1],r['miter']])
                dependencies(r['turn'],[legs[1],r['miter']])
                segment(legs[2],q,xy);dependencies(legs[2],[r['turn'],legs[0]])
                dependencies(target,[*refs,legs[0],legs[2],r['turn']])
            else:
                segment(legs[1],b,xy);dependencies(legs[1],[refs[1]])
                dependencies(target,[*refs,*legs])
        else:raise ValueError('Unknown point construction method')

    expected=set()
    for action in actions:
        for target in action['targets']:
            e=element(target)
            if e.get('view') not in inverse:continue
            if e['type']=='point' and e.get('layer') in ('construction','solution') and target not in points:
                raise ValueError('Computed projection point has no construction certificate')
            certified_helper=target in strokes and strokes[target].get('role')=='construction'
            if certified_helper:
                if e['type']!='polyline' or e.get('layer')!='construction' or required_support_indices(e['points'])!=[0,len(e['points'])-1]:
                    raise ValueError('A constructed source edge must join already located endpoints by one straight line')
            elif e['type'] not in ('polyline','circle') or e.get('layer')!='solution' or e.get('line_type','visible')=='center':continue
            expected.add(target)
            if target not in strokes:raise ValueError('Answer stroke has no construction certificate')
            if action['kind']!='draw' or action['targets']!=[target] or action['duration_ms']<=0:
                raise ValueError('A certified stroke must be an actual drawing action')
            r=strokes[target];path=_path(e);indices=required_support_indices(path);supports=r.get('supports',[])
            if r.get('indices')!=indices or len(supports)!=len(indices):raise ValueError('Answer stroke is missing endpoint or curve support')
            dependencies(target,list(dict.fromkeys(supports)))
            for i,ref in zip(indices,supports):
                if element(ref).get('view')!=e['view'] or not _close(path[i],point(ref)):
                    raise ValueError('Stroke support must coincide with its actual endpoint or curve sample')
            geometry=r.get('source_geometry')
            if geometry:
                world=geometry.get('points',[])
                if len(world)!=len(path):raise ValueError('Source curve samples must match the complete rendered curve')
                view=inverse[e['view']];origin=origins[view];scale=contract['scale']
                for p,xy in zip(world,path):
                    x,y,z=p;u,v={'front':(x,z),'top':(x,y),'left':(-y,z)}[view]
                    if not _close(xy,[origin[0]+scale*u,origin[1]-scale*v],max(TOLERANCE,scale*1e-6)):
                        raise ValueError('Answer curve lost its source geometry correspondence')
    if expected!=set(strokes):raise ValueError('Construction certificate must cover exactly the answer strokes')
    return dict(status='passed',points=len(points),strokes=len(strokes),
                transfers=sum(r['method']=='transfer' for r in points.values()))
