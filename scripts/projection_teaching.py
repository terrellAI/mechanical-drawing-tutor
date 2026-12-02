#!/usr/bin/env python3
"""Generate offline chapter 3–4 projection teaching and a twenty-case lab.

Examples:
    python scripts/projection_teaching.py --out /absolute/output
    python scripts/projection_teaching.py --edition teaching --out /absolute/output

The existing world axes, camera and first-angle layout remain unchanged.
Teaching specimens are independently parameterized from the cited rules.
Regression specimens reuse or adapt identified complex textbook/skill models.
"""
from __future__ import annotations
import argparse
from copy import deepcopy
import hashlib
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import tempfile

from projection_curriculum import curriculum_specs, regression_specs
from projection_geometry import project_point, miter_route
from interactive_lesson import write_lesson, validate_lesson, _safe_json

ROOT = Path(__file__).resolve().parent.parent
BLACK, BLUE, ORANGE = '#18212b', '#1678b9', '#c88122'
VIEWS = ('front', 'top', 'left')
VIEW_LABELS = {'front':'主视图 · V', 'top':'俯视图 · H', 'left':'左视图 · W'}
_CACHE = {}


def _sub(a,b): return tuple(x-y for x,y in zip(a,b))
def _add(a,b): return tuple(x+y for x,y in zip(a,b))
def _mul(a,s): return tuple(x*s for x in a)
def _dot(a,b): return sum(x*y for x,y in zip(a,b))
def _cross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def _unit(a):
    size=math.sqrt(_dot(a,a))
    if size<=1e-12: raise ValueError('A teaching direction must not be zero')
    return _mul(a,1/size)


def _project(p, view):
    x,y,z=p
    if view=='front':return (x,z)
    if view=='top':return (x,y)
    if view=='left':return (-y,z)
    if view=='iso':return ((x+y)/math.sqrt(2),(-x+y+2*z)/math.sqrt(6))
    raise ValueError(view)


def _inside_convex(p, vertices, normal):
    values=[_dot(_cross(_sub(b,a),_sub(p,a)),normal)
            for a,b in zip(vertices,vertices[1:]+vertices[:1])]
    return min(values)>=-1e-7 or max(values)<=1e-7


def _face_normal(vertices):
    for i in range(1,len(vertices)-1):
        n=_cross(_sub(vertices[i],vertices[0]),_sub(vertices[i+1],vertices[0]))
        if _dot(n,n)>1e-16:return _unit(n)
    raise ValueError('Degenerate teaching face')


def _occluded(p, view, faces):
    toward={'front':(0,-1,0),'top':(0,0,1),'left':(-1,0,0),'iso':_unit((1,-1,1))}[view]
    for face in faces:
        vertices=face['points'];n=_face_normal(vertices);denom=_dot(n,toward)
        if abs(denom)<1e-10:continue
        distance=_dot(n,_sub(vertices[0],p))/denom
        if distance<=1e-7:continue
        if _inside_convex(_add(p,_mul(toward,distance)),vertices,n):return True
    return False


def _projected_edge_parameter(a,b,c,d):
    u=_sub(b,a);v=_sub(d,c);w=_sub(c,a)
    det=u[0]*v[1]-u[1]*v[0]
    if abs(det)<1e-12:return None
    t=(w[0]*v[1]-w[1]*v[0])/det
    q=(w[0]*u[1]-w[1]*u[0])/det
    return t if -1e-9<=q<=1+1e-9 and 1e-9<t<1-1e-9 else None


def _visible_paths(path,view,faces):
    """Split at actual plane crossings and finite projected polygon boundaries."""
    result=[]
    for a,b in zip(path,path[1:]):
        if math.dist(a,b)<1e-10:continue
        cut={0.,1.};d=_sub(b,a)
        for face in faces:
            vertices=face['points'];n=_face_normal(vertices)
            denom=_dot(n,d)
            if abs(denom)>1e-12:
                t=_dot(n,_sub(vertices[0],a))/denom
                if 1e-9<t<1-1e-9:cut.add(t)
            pa,pb=_project(a,view),_project(b,view)
            for c,e in zip(vertices,vertices[1:]+vertices[:1]):
                t=_projected_edge_parameter(pa,pb,_project(c,view),_project(e,view))
                if t is not None:cut.add(t)
        for lo,hi in zip(sorted(cut),sorted(cut)[1:]):
            start=_add(a,_mul(d,lo));end=_add(a,_mul(d,hi))
            pts=[_project(start,view),_project(end,view)]
            if math.dist(*pts)<1e-9:continue
            kind='hidden' if _occluded(_add(a,_mul(d,(lo+hi)/2)),view,faces) else 'visible'
            if result and result[-1][0]==kind and math.dist(result[-1][1][-1],pts[0])<1e-8:
                result[-1][1].append(pts[1])
            else:result.append([kind,pts])
    return result


def _primitive_projections(geometry):
    lines=list(geometry.get('lines',[]))
    faces=geometry.get('faces',[])
    for face in faces:
        vertices=face['points']
        if face['id']=='circle_disk':
            # The polygon approximates one sampled analytic curve, not 96
            # unrelated straight construction strokes.
            lines.append({'id':'circle-boundary','points':vertices+[vertices[0]]})
            continue
        for i,(a,b) in enumerate(zip(vertices,vertices[1:]+vertices[:1])):
            lines.append({'id':face['id']+'-boundary-'+str(i),'points':[a,b]})
    result={}
    for view in (*VIEWS,'iso'):
        paths={'visible':[],'hidden':[]}
        seen={}
        for line in lines:
            for kind,path in _visible_paths(line['points'],view,faces):
                key=tuple(tuple(round(v,7) for v in p) for p in path)
                key=min(key,tuple(reversed(key)))
                if key not in seen or kind=='visible':seen[key]=(kind,path)
        for kind,path in seen.values():paths[kind].append(path)
        result[view]=paths
    return result


def _check(name, measured, expected, passed):
    return dict(name=name,measured=measured,expected=expected,passed=bool(passed))


def _scene_layout(points, shape=None):
    coordinates=list(points.values())
    if shape is not None:
        b=shape.BoundingBox()
        coordinates += [(b.xmin,b.ymin,b.zmin),(b.xmax,b.ymax,b.zmax)]
    low=[min(p[i] for p in coordinates) for i in range(3)]
    high=[max(p[i] for p in coordinates) for i in range(3)]
    spans=[max(high[i]-low[i],30) for i in range(3)]
    scale=min(6.0,520/spans[0],360/spans[1],390/spans[2])
    # Reserve a separate strip for the 45-degree transfer, left of the 3D box.
    x_start=100+(520-scale*(high[0]-low[0]))/2
    z_start=110+(390-scale*(high[2]-low[2]))/2
    depth_offset=(360-scale*(high[1]-low[1]))/2
    origins={'front':(x_start-scale*low[0],z_start+scale*high[2]),
             'top':(x_start-scale*low[0],620+depth_offset+scale*high[1]),
             'left':(860+depth_offset+scale*high[1],z_start+scale*high[2])}
    return scale,origins,low,high


def _line_element(identifier, points, layer, view, stage=0, kind='visible', color=None):
    return dict(id=identifier,type='polyline',points=[list(p) for p in points],
                layer=layer,view=view,stage=stage,color=color or (BLUE if layer=='construction' else BLACK),
                width=1.8 if kind=='hidden' else (1.45 if layer=='construction' else 2.6),
                line_type=kind,opacity=1)


def _point_element(identifier, point, layer, view, stage=0):
    return dict(id=identifier,type='point',at=list(point),radius=3.8,layer=layer,
                view=view,stage=stage,color=BLUE if layer=='construction' else BLACK)


def _text_element(identifier, point, text, layer, view, stage=0, size=22, color=BLACK):
    return dict(id=identifier,type='text',at=list(point),text=text,layer=layer,
                view=view,stage=stage,size=size,color=color)


def _geometry_bounds(model):
    pts=[p['at'] for p in model['points']]
    pts += [p for item in model['lines']+model['faces'] for p in item['points']]
    return [min(p[i] for p in pts) for i in range(3)]+[max(p[i] for p in pts) for i in range(3)]


def _primitive_model(geometry, action_for_point, span, auxiliary_actions=None):
    model=dict(version=2,kind='primitives',label='真实点、直线与零厚度面',unit='mm',
               source_mode='dimensioned',points=[],lines=[],faces=[])
    for name,p in geometry['points'].items():
        model['points'].append(dict(id='object-'+name,at=list(p),label=name,
                                    role='object',color=BLACK,size_px=6.5))
    for i,line in enumerate(geometry.get('lines',[])):
        model['lines'].append(dict(id='object-line-'+str(i),points=deepcopy(line['points']),
                                  role='object',color=BLACK,width_px=2.1))
    for i,face in enumerate(geometry.get('faces',[])):
        model['faces'].append(dict(id='object-face-'+str(i),points=deepcopy(face['points']),
                                  role='object',color='#9daaba',opacity=.48))
    extent=max(65,span+8)
    planes=[('V',[[-extent,0,0],[0,0,0],[0,0,extent],[-extent,0,extent]],'#8fbed8'),
            ('H',[[-extent,-extent,0],[0,-extent,0],[0,0,0],[-extent,0,0]],'#a7c5ba'),
            ('W',[[0,-extent,0],[0,0,0],[0,0,extent],[0,-extent,extent]],'#d2c0a6')]
    for name,vertices,color in planes:
        model['faces'].append(dict(id='projection-plane-'+name,points=vertices,role='construction',color=color,opacity=.12))
        model['points'].append(dict(id='plane-label-'+name,at=vertices[0],label=name,role='construction',color=BLUE,size_px=2))
    for name,p in geometry['points'].items():
        targets={'front':[p[0],0,p[2]],'top':[p[0],p[1],0],'left':[0,p[1],p[2]]}
        for view,q in targets.items():
            identifier='ray-'+name+'-'+view
            if math.dist(p,q)>1e-9:
                item=dict(id=identifier,points=[list(p),q],role='construction',color=BLUE,width_px=1.1)
                if view=='left':item['action_id']=action_for_point[name]
                model['lines'].append(item)
            item=dict(id='projection-'+name+'-'+view,at=q,role='projection',color=BLUE,size_px=4)
            if view=='left':item['action_id']=action_for_point[name]
            model['points'].append(item)
    extra=geometry.get('auxiliary',{})
    for key in ('points','lines','faces'):
        for item in extra.get(key,[]):
            item=deepcopy(item)
            if key=='lines' and item['id'] in (auxiliary_actions or {}):
                item['action_id']=auxiliary_actions[item['id']]
            item['id']='extra-'+item['id'];item['role']='construction'
            model[key].append(item)
    model['bounds']=_geometry_bounds(model)
    return model


def build_teaching_lesson(spec):
    """Return (validated lesson, measured checks), from one source geometry."""
    key=spec['id']
    if key in _CACHE:return deepcopy(_CACHE[key])
    if spec.get('family') == 'textbook_solved':
        from projection_textbook_cases import build_textbook_lesson
        return build_textbook_lesson(spec)
    if key == 'change-plane-line':
        from projection_textbook_lesson import build_line_change_lesson
        result = build_line_change_lesson(spec)
        _CACHE[key] = deepcopy(result)
        return result
    if key == 'change-plane-shape':
        from projection_textbook_ch3_transform import build_transform_case
        from projection_textbook_lesson import build_plane_change_lesson
        case=build_transform_case('ch3_fig_3_62')
        result=build_plane_change_lesson(spec,case['points'],case['plane_changes'],case['segments'],
                  faces=[f['point_names'] for f in case['faces']],checks=case['checks'],notes=case['solution_steps'],
                  given_points=case['given_points'],fixture=case,result_caption='第一次积聚 · 第二次真形')
        _CACHE[key]=deepcopy(result)
        return result
    if spec['kind']=='solid':
        from cad_projection import project_shape
        from mesh_export import mesh_from_shape
        if spec.get('family')=='textbook_complex':
            from projection_complex_textbook import build_textbook_complex_case
            geometry=build_textbook_complex_case(spec['recipe'])
        elif spec.get('family')=='skill_complex':
            from projection_complex_skill import build_skill_complex_case
            geometry=build_skill_complex_case(spec['recipe'])
        else:
            from projection_solid_cases import build_solid_case
            geometry=build_solid_case(spec['recipe'])
        shape=geometry['shape']
        source_mode=geometry.get('source_mode','dimensioned')
        projections={v:project_shape(shape,v,deflection=.12) for v in (*VIEWS,'iso')}
        model=mesh_from_shape(shape,deflection=.18)
        model['source_mode']=source_mode;model['label']=spec['title'].split(' · ')[-1]
        # Preserve exact same-BRep STEP identity for each complete solid lesson.
        from step_export import export_step
        from mesh_export import attach_step_model
        with tempfile.TemporaryDirectory(prefix='projection-step-') as tmp:
            step=Path(tmp)/(key+'.step')
            report=export_step(shape,step,backend='ocp',source_mode=source_mode,
                               assumptions=geometry.get('assumptions',[]),expected_solids=1)
            model=attach_step_model({'model3d':model},step)['model3d']
        geometry['checks'].append(_check('同源 STEP 导出与回读',report['status'],'passed',report['status']=='passed'))
    else:
        from projection_primitive_cases import build_primitive_case
        geometry=build_primitive_case(spec['recipe']);shape=None
        projections=_primitive_projections(geometry);model=None
    points={str(k):list(v) for k,v in geometry['points'].items()}
    # Keep a readable set of construction anchors; all source points were already
    # checked by the geometry factory and the complete BRep supplies every curve.
    preferred=geometry.get('selected_point_names')
    if preferred:
        if any(name not in points for name in preferred):raise ValueError('Unknown preferred construction point')
        points={name:points[name] for name in preferred}
    point_limit=12 if spec.get('family') in ('textbook_complex','skill_complex') else 8
    if spec['kind']=='solid' and len(points)>point_limit:
        names=list(points)
        selected=[names[round(i*(len(names)-1)/(point_limit-1))] for i in range(point_limit)]
        points={name:points[name] for name in dict.fromkeys(selected)}
    if not points:raise ValueError('Each teaching case needs actual source points')
    scale,origins,low,high=_scene_layout(points,shape)
    def page(p,v):return list(project_point(p,v,origins[v],scale))
    def native(p,v):return [origins[v][0]+scale*p[0],origins[v][1]-scale*p[1]]
    elements=[];actions=[];steps=[];occupied={v:[] for v in (*VIEWS,'iso')}
    stage=0
    def add(e):elements.append(e);return e['id']
    def label_at(p,text,v):
        # Keep point names away from neighboring point names without moving geometry.
        width=max(21,len(text)*12)
        options=[(10,-12),(10,25),(-width-10,-12),(-width-10,25),(16,-32),(-width-16,42)]
        for dx,dy in options:
            box=(p[0]+dx,p[1]+dy-20,width,24)
            if not any(box[0]<r[0]+r[2]+3 and box[0]+box[2]+3>r[0] and box[1]<r[1]+r[3]+3 and box[1]+box[3]+3>r[1] for r in occupied[v]):
                occupied[v].append(box);return [p[0]+dx,p[1]+dy]
        return [p[0]+10,p[1]-12]
    for v,pos in [('front',(100,62)),('top',(100,572)),('left',(860,62))]:
        add(_text_element('label-'+v,pos,VIEW_LABELS[v]+(' · 已知' if v!='left' else ' · 逐笔定位'),'note',v,size=25))
    add(_text_element('label-iso',(1260,548),'同源三维 · 可旋转','note','iso',size=25))
    # Original front/top projection is given. The third projection is constructed.
    for v in ('front','top'):
        for kind in ('hidden','visible'):
            for i,path in enumerate(projections[v][kind]):
                add(_line_element(f'{v}-{kind}-{i}',[native(p,v) for p in path],'given',v,kind=kind))
    # Exact default-camera line reference remains available when 3D rendering fails.
    iso_paths=projections['iso']['visible']
    iso_pts=[p for path in iso_paths for p in path]+[_project(p,'iso') for p in points.values()]
    i_min=[min(p[i] for p in iso_pts) for i in range(2)];i_max=[max(p[i] for p in iso_pts) for i in range(2)]
    iscale=min(400/max(i_max[0]-i_min[0],20),400/max(i_max[1]-i_min[1],20))
    def iso(p):return [1490+iscale*(p[0]-(i_min[0]+i_max[0])/2),800-iscale*(p[1]-(i_min[1]+i_max[1])/2)]
    for i,path in enumerate(iso_paths):add(_line_element('iso-fallback-'+str(i),[iso(p) for p in path],'solution','iso'))
    for name,p in points.items():add(_point_element('iso-point-'+name,iso(_project(p,'iso')),'solution','iso'))
    # Group genuinely coincident source projections, keeping the closest label first.
    source_ids={};deferred_targets={};derived=geometry.get('derived_points',{})
    for v in ('front','top'):
        groups={}
        for name,p in points.items():
            group_key=(tuple(round(t,7) for t in page(p,v)),name in derived)
            groups.setdefault(group_key,[]).append(name)
        for group_index,((xy,delayed),names) in enumerate(groups.items()):
            depth=lambda name:points[name][1] if v=='front' else -points[name][2]
            names=sorted(names,key=depth)
            # A given projection point remains part of the drawing when helpers
            # are hidden, including a whole line that collapses to one point.
            point_id=add(_point_element(f'{v}-anchor-{group_index}',xy,'solution' if delayed else 'given',v,1 if delayed else 0))
            title=names[0]+('（'+','.join(names[1:])+'）' if len(names)>1 else '')
            label_id=add(_text_element(f'{v}-anchor-label-{group_index}',label_at(xy,title,v),title,
                                      'solution' if delayed else 'construction',v,1 if delayed else 0,size=21,color=BLACK if delayed else BLUE))
            for name in names:
                source_ids[(name,v)]=point_id
                if delayed:deferred_targets[(name,v)]=[point_id,label_id]
    for v in ('front','top'):
        for i,path in enumerate(geometry.get('centerlines',[])):
            pts=[page(p,v) for p in path]
            if sum(math.dist(a,b) for a,b in zip(pts,pts[1:]))>1e-8:
                add(_line_element(f'{v}-axis-{i}',pts,'center',v,kind='center',color='#536171'))
    depths=[page(p,'top')[1] for p in points.values()]
    c=origins['top'][1]-origins['left'][0]
    miter=[[min(depths)-c-16,min(depths)-16],[max(depths)-c+16,max(depths)+16]]
    add(_line_element('miter-45',miter,'transfer','guide',color=ORANGE))
    add(_text_element('miter-45-label',[miter[-1][0]+9,miter[-1][1]+4],'45°','transfer','guide',size=20,color=ORANGE))
    def action(identifier,kind,targets,sources,title,description,disclosure='construction',duration=0):
        actions.append(dict(id=identifier,stage=stage,kind=kind,targets=targets,sources=list(dict.fromkeys(sources)),
                            title=title,description=description,disclosure=disclosure,duration_ms=duration,hold_ms=420))
    first=next(iter(points))
    action('observe-source','observe',[],[source_ids[(first,'front')],source_ids[(first,'top')]],
           '先辨认已知投影',spec['goal'],'given')
    steps.append(dict(id='source',title='观察已知条件',description=spec['goal'],stage=0,disclosure='given'))
    if derived:
        stage+=1
        steps.append(dict(id='derive-intersections',title='利用积聚投影求交点',
                          description='先在具有积聚性的视图中求交，再沿对应关系确定另一投影。',
                          stage=stage,disclosure='construction'))
        for name,method in derived.items():
            first_view=method['first_view'];second_view='top' if first_view=='front' else 'front'
            sources=[source_ids[(n,first_view)] for n in method['sources']]
            action('derive-'+name+'-'+first_view,'mark',deferred_targets[(name,first_view)],sources,
                   '在积聚投影中求 '+name,method['description'],'solution')
            path=[page(points[name],first_view),page(points[name],second_view)]
            target=add(_line_element('derive-correspondence-'+name,path,'construction','guide',stage))
            action('derive-transfer-'+name,'draw',[target],[source_ids[(name,first_view)]],
                   '由 '+name+' 传递另一投影','沿同 x 的投影对应线，与原直线或面的对应投影求交。',
                   duration=min(3600,max(1200,round(math.dist(*path)*2.3))))
            action('derive-'+name+'-'+second_view,'mark',deferred_targets[(name,second_view)],
                   [source_ids[(name,first_view)]],'确定 '+name+' 的另一投影',
                   '两个投影属于刚刚求出的同一空间交点；接下来再作左视投影。','solution')
    # Construction curves are geometric objects in their own right. Use their
    # real projections and the same action for their 3D reveal, never a screen
    # decoration or a fabricated thickened body.
    auxiliary=geometry.get('teaching_auxiliary',geometry.get('auxiliary',{}))
    auxiliary_actions={}
    if auxiliary.get('lines'):
        stage+=1
        steps.append(dict(id='surface-method',title='建立辅助构造',
                          description='蓝色辅助线来自同一组三维坐标，用于解释定位方法。',
                          stage=stage,disclosure='construction'))
        for index,line in enumerate(auxiliary['lines']):
            for v in ('front','top'):
                pts=[page(p,v) for p in line['points']]
                length=sum(math.dist(a,b) for a,b in zip(pts,pts[1:]))
                if length<1e-8:continue
                target=add(_line_element(f'method-{index}-{v}',pts,'construction',v,stage))
                aid=f'draw-method-{index}-{v}'
                auxiliary_actions.setdefault(line['id'],aid)
                action(aid,'draw',[target],[],
                       line.get('title','绘制辅助构造')+' · '+VIEW_LABELS[v],
                       line.get('explanation','按同一空间辅助线生成投影；蓝线用于定位，不改变最终轮廓。'),
                       duration=min(3600,max(1000,round(length*2.3))))
    located=[];action_for_point={};checks=list(geometry.get('checks',[]))
    left_label_groups={}
    for name,p in points.items():
        left_label_groups.setdefault(tuple(round(v,7) for v in page(p,'left')),[]).append(name)
    for name,p in points.items():
        stage+=1
        f,t,l=page(p,'front'),page(p,'top'),page(p,'left')
        q=[l[0],t[1]]
        sources=[source_ids[(name,'front')],source_ids[(name,'top')]]
        steps.append(dict(id='locate-'+name,title='定位 '+name,description='同一点的高度和深度分别传递。',stage=stage,disclosure='construction'))
        routes=[('height',[f,l],'从主视水平传高度','主视与左视保留同一高度 z。'),
                ('depth',[t,q],'从俯视传深度','从俯投影水平到达45°转向线。'),
                ('turn',[q,l],'转向后传到左视','转向只传递深度 y，与已画出的等高线相交。')]
        for suffix,path,title,desc in routes:
            if math.dist(*path)<1e-8:continue
            target=add(_line_element(name+'-'+suffix,path,'construction','guide',stage))
            duration=min(3600,max(1000,round(math.dist(*path)*2.3)))
            action('draw-'+name+'-'+suffix,'draw',[target],sources,title+' · '+name,desc,duration=duration)
        pt=add(_point_element('left-anchor-'+name,l,'construction','left',stage))
        targets=[pt]
        group=left_label_groups[tuple(round(v,7) for v in l)]
        if name==group[-1]:
            ordered=sorted(group,key=lambda n:points[n][0])
            title=ordered[0]+('（'+','.join(ordered[1:])+'）' if len(ordered)>1 else '')
            targets.append(add(_text_element('left-anchor-label-'+name,label_at(l,title,'left'),title,'construction','left',stage,size=21,color=BLUE)))
        aid='mark-left-'+name;action_for_point[name]=aid
        action(aid,'mark',targets,sources,'确定 '+name+' 的左视投影','等高线与深度传递线交会于同一点；真正重合的投影共用一个标签。')
        located.append(pt)
        residual=max(abs(f[0]-t[0]),abs(f[1]-l[1]),abs(q[1]-q[0]-c))
        checks.append(_check(name+'：长对正 / 高平齐 / 深度转向',round(residual,12),'残差 ≤ 1e-8 px',residual<1e-8))
    if key=='circle-projection':
        stage+=1
        steps.append(dict(id='ellipse-axes',title='确定左视椭圆的长短轴',
                          description='E、F为左视长轴端点，G、H为短轴端点。',
                          stage=stage,disclosure='construction'))
        for names,title in [('EF','长轴'),('GH','短轴')]:
            pts=[page(points[name],'left') for name in names]
            target=add(_line_element('left-ellipse-axis-'+names,pts,'construction','left',stage))
            action('draw-left-ellipse-axis-'+names,'draw',[target],['left-anchor-'+name for name in names],
                   '连接左视椭圆'+title,'两轴互相垂直，并与同一空间圆的左视投影相符；随后连续绘制曲线。',duration=1600)
    stage+=1
    steps.append(dict(id='outline',title='连接与判定显隐',description='轮廓由同一源几何生成，可见与隐藏分段判断。',stage=stage,disclosure='solution'))
    def path_sources(path):
        # Highlight only construction points actually lying on this path.
        # HLR curve sampling may deviate by the declared 0.12 mm deflection.
        matched=[]
        for name,p in points.items():
            xy=page(p,'left')
            distances=[]
            for a,b in zip(path,path[1:]):
                d=_sub(b,a);den=_dot(d,d)
                t=max(0,min(1,_dot(_sub(xy,a),d)/den)) if den else 0
                distances.append(math.dist(xy,_add(a,_mul(d,t))))
            if distances and min(distances)<=max(.75,scale*.2):
                matched.append('left-anchor-'+name)
        return matched
    for kind in ('hidden','visible'):
        for i,path in enumerate(projections['left'][kind]):
            pts=[native(p,'left') for p in path]
            length=sum(math.dist(a,b) for a,b in zip(pts,pts[1:]))
            if length<1e-8:continue
            target=add(_line_element('left-'+kind+'-'+str(i),pts,'solution','left',stage,kind=kind))
            action('draw-left-'+kind+'-'+str(i),'draw',[target],path_sources(pts),
                   '连接'+('隐藏线' if kind=='hidden' else '可见线'),
                   '按真实空间邻接和当前视向的遮挡关系连线；投影交叉不自动新增顶点。',
                   'solution',duration=min(3600,max(900,round(length*3))))
    # A collapsed projection is an actual point, not a zero-length drawing action.
    projected_left={}
    for name,p in points.items():projected_left.setdefault(tuple(round(v,7) for v in page(p,'left')),[]).append(name)
    for i,(xy,names) in enumerate(projected_left.items()):
        target=add(_point_element('left-result-point-'+str(i),xy,'solution','left',stage))
        action('mark-left-result-'+str(i),'mark',[target],[located[list(points).index(names[0])]],
               '保留已确定的投影点','重合端点使用同一投影位置；辅助线关闭后投影点仍保留。','solution')
    for i,path in enumerate(geometry.get('centerlines',[])):
        pts=[page(p,'left') for p in path];length=sum(math.dist(a,b) for a,b in zip(pts,pts[1:]))
        if length<1e-8:continue
        target=add(_line_element('left-axis-'+str(i),pts,'solution','left',stage,kind='center',color='#536171'))
        action('draw-left-axis-'+str(i),'draw',[target],path_sources(pts),'绘制中心线','中心线采用细点画线；斜切后的轴线表示原立体的轴，不当作实体棱线。','solution',duration=1200)
    if model is None:
        model=_primitive_model(geometry,action_for_point,max(abs(v) for p in points.values() for v in p),auxiliary_actions)
    else:
        overlay=dict(version=2,kind='primitives',label='表面取点辅助构造',unit='mm',
                     source_mode=model['source_mode'],points=[],lines=[],faces=[])
        for name,p in points.items():
            overlay['points'].append(dict(id='source-point-'+name,at=list(p),label=name,
                                           role='construction',color=BLUE,size_px=6))
        for item in auxiliary.get('points',[]):
            overlay['points'].append(dict(id='surface-'+item['id'],at=list(item['at']),
                                           label=item.get('label',item['id']),role='construction',color=BLUE,size_px=5))
        for line in auxiliary.get('lines',[]):
            item=dict(id='surface-'+line['id'],points=deepcopy(line['points']),role='construction',color=BLUE,width_px=2)
            if line['id'] in auxiliary_actions:item['action_id']=auxiliary_actions[line['id']]
            overlay['lines'].append(item)
        overlay['bounds']=_geometry_bounds(overlay)
        model['teaching_primitives']=overlay
    notes=geometry.get('notes',[])
    source_note=('尺寸依据教材印刷页174—175表4-3，整体平移用于教学布局。' if key=='cone_cylinder_union'
                 else '教学数值自拟。')
    if spec.get('source_label'):
        source_note=spec['source_label']+'。'+spec.get('source_basis','')
        source_reference=''
    else:
        source_reference='依据教材第'+spec['section']+'节。'
    if model.get('source_mode')=='proportional':
        source_note+='本例采用名义比例尺寸，不代表题图的实测或制造尺寸。'
    lesson=dict(version=1,title=spec['title'].split(' · ')[-1],subtitle=spec['goal'],
                scene=dict(version=1,title=spec['title'],width=1760,height=1100,elements=elements),
                steps=steps,timeline=dict(version=1,actions=actions),model3d=model,
                views={'front':dict(label='主视图',bounds=[50,25,660,505]),
                       'top':dict(label='俯视图',bounds=[50,550,660,505]),
                       'left':dict(label='左视图',bounds=[810,25,430,505]),
                       'iso':dict(label='同源三维',bounds=[1250,575,465,465]),
                       'guide':dict(label='深度传递',bounds=[710,550,535,505])},
                initial_stage=0,auxiliary_visible=True,
                note='沿用现有坐标与视向：x向右、y向后、z向上。'+source_note+source_reference,
                teaching_metadata=dict(parameters=deepcopy(geometry.get('parameters',{})),notes=deepcopy(notes)))
    validate_lesson(lesson)
    checks.append(_check('非退化逐笔路径',len(actions),'每个 draw 的路径长度 > 0',all(
        a['kind']!='draw' or any(e['id'] in a['targets'] and sum(math.dist(x,y) for x,y in zip(e['points'],e['points'][1:]))>1e-8
                                for e in elements if e['type']=='polyline') for a in actions)))
    if not all(c['passed'] for c in checks):
        raise ValueError('Case validation failed: '+key+' '+str([c for c in checks if not c['passed']]))
    _CACHE[key]=(deepcopy(lesson),deepcopy(checks))
    return lesson,checks


def write_course(specs,out_path,edition='teaching'):
    if edition not in ('teaching','regression','textbook'):raise ValueError('Unknown course edition')
    cases=[]
    with tempfile.TemporaryDirectory(prefix='projection-lessons-') as tmp:
        for index,spec in enumerate(specs,1):
            lesson,checks=build_teaching_lesson(spec)
            path=Path(tmp)/(spec['id']+'.html');write_lesson(lesson,path)
            record={k:deepcopy(spec[k]) for k in ('id','title','section','source_pages','goal','explanation','pitfall')}
            for field in ('source_group','source_label','source_basis','complexity_features','test_focus','usage_examples',
                          'source_figures','example_number','category','known','solution_steps','answer_summary'):
                if field in spec:record[field]=deepcopy(spec[field])
            record['explanation']+=lesson['teaching_metadata']['notes']
            record.update(document=path.read_text(encoding='utf-8'),checks=checks,
                          parameters=lesson['teaching_metadata']['parameters'])
            cases.append(record)
            print(f'[{edition}] {index}/{len(specs)} {spec["id"]}: passed',flush=True)
    payload=dict(edition=edition,title='第3—4章 · 基本投影原理' if edition=='teaching' else '复杂模型 · 20个可选测试案例',
                 subtitle='从空间点、直线和平面，到立体的截交与相贯。' if edition=='teaching' else '教材复杂截交、相贯结构与 Skill 复杂模型：逐笔补图、显隐核验、同源三维和使用示例。',
                 source=dict(title='《机械制图》第7版 · 何铭新、钱可强、徐祖茂主编' if edition=='teaching' else '《机械制图》第7版第3—4章规则与结构、mechanical-drawing-tutor 原例及明确标注的结构变体',
                             printed_pages=[67,175] if edition=='teaching' else []),cases=cases)
    if edition=='textbook':
        numbers=[c['example_number'] for c in cases if c.get('example_number')]
        payload.update(title='第3—4章 · 完整解答与方法测试',
                       subtitle=f'{len(numbers)}道编号例题与{len(cases)-len(numbers)}组补充构造：已知条件、逐步作图、真实三维与几何核验。',
                       source=dict(title='《机械制图》第7版 · 何铭新、钱可强、徐祖茂主编',printed_pages=[67,175]),
                       coverage=dict(numbered_examples=len(numbers),supplemental_families=len(cases)-len(numbers),
                                     chapter3_numbers=[n for n in numbers if n.startswith('3-')],
                                     chapter4_numbers=[n for n in numbers if n.startswith('4-')]))
    template=(ROOT/'assets/projection-course.html').read_text(encoding='utf-8')
    if template.count('__COURSE_DATA__')!=1:raise ValueError('The course template data marker must be unique')
    output=Path(out_path);output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(template.replace('__COURSE_DATA__',_safe_json(payload)),encoding='utf-8')
    return output


class _CourseParser(HTMLParser):
    def __init__(self):super().__init__();self.capture=False;self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag=='script' and dict(attrs).get('id')=='course-data':self.capture=True
    def handle_endtag(self,tag):
        if tag=='script':self.capture=False
    def handle_data(self,data):
        if self.capture:self.parts.append(data)


def read_course_payload(path):
    parser=_CourseParser();parser.feed(Path(path).read_text(encoding='utf-8'))
    return json.loads(''.join(parser.parts))


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',required=True,type=Path)
    parser.add_argument('--edition',choices=('both','all','teaching','regression','textbook'),default='both')
    args=parser.parse_args(argv);args.out.mkdir(parents=True,exist_ok=True)
    outputs=[]
    if args.edition in ('both','all','teaching'):
        outputs.append(write_course(curriculum_specs(),args.out/'projection_teaching_ch3_ch4.html','teaching'))
    if args.edition in ('both','all','regression'):
        outputs.append(write_course(regression_specs(),args.out/'projection_test_cases_20.html','regression'))
    if args.edition in ('all','textbook'):
        from projection_textbook_cases import textbook_specs
        outputs.append(write_course(textbook_specs(),args.out/'projection_textbook_cases_ch3_ch4.html','textbook'))
    report=dict(status='passed',source_printed_pages=[67,175],coordinate_convention='existing skill: x right, y back, z up',outputs=[])
    for path in outputs:
        data=read_course_payload(path)
        report['outputs'].append(dict(file=path.name,bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                      case_count=len(data['cases']),check_count=sum(len(c['checks']) for c in data['cases']),
                                      all_checks_passed=all(c['passed'] for case in data['cases'] for c in case['checks'])))
    (args.out/'projection_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
    return 0


if __name__=='__main__':raise SystemExit(main())
