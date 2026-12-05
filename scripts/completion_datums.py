"""Construct the missing first-angle rectangle from the ink of the two given views."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
from math import dist

# For each target paper axis: other view, other paper axis, depth-turn direction.
ROUTES={
    'front':(('top',0,0),('left',1,0)),
    'top':(('front',0,0),('left',0,1)),
    'left':(('top',1,-1),('front',1,0)),
}


def outline(e):
    return e['layer']=='given' and e['type'] in ('polyline','circle') and e.get('line_type','visible') in ('visible','hidden')


def vertices(e):
    if e['type']=='polyline':return e['points']
    x,y=e['center'];r=e['radius']
    return [[x-r,y],[x+r,y],[x,y-r],[x,y+r]]


def probes(elements,target,orig):
    """All witnesses belong to finite given body edges, including split CAD arcs."""
    out=[];offset=orig['top'][1]-orig['left'][0]
    for j,(view,axis,turn) in enumerate(ROUTES[target]):
        pts=[(p,e['id']) for e in elements if e['view']==view and outline(e) for p in vertices(e)]
        if not pts:raise ValueError('缺少已知视图的实体轮廓：'+view)
        for fn in (min,max):
            p,key=fn(pts,key=lambda pair:pair[0][axis])
            out.append(dict(view=view,axis=j,turn=turn,source=key,point=list(p),value=p[axis]+turn*offset))
    lo,hi,up,down=[w['value'] for w in out]
    if hi<=lo or down<=up:raise ValueError('给定轮廓不能确定非退化的待补包围框')
    return [[lo,down],[hi,down],[hi,up],[lo,up],[lo,down]],out


def route_geometry(row,end,offset):
    p=row['point'];turn=row['turn']
    if not turn:return [('直传',p,end)]
    q=[p[1]-offset,p[1]] if turn<0 else [p[0],p[0]+offset]
    return [('入线',p,q),('转折点',q,q),('出线',q,end)]


def guides(rows,box,orig,owner,act,stage,aim=None):
    """Draw the common 45° line, transfer legs and corners before their consumer."""
    refs=[];offset=orig['top'][1]-orig['left'][0]
    def emit(key,label,a,b,sources):
        identifier=owner+'-guide-'+key
        item=dict(id=identifier,view='guide',layer='transfer',color='#698da1',until_stroke=owner)
        if dist(a,b)<1e-7:item.update(type='point',at=a,radius=2.3)
        else:item.update(type='polyline',points=[a,b],width=.8,line_type='visible')
        act(stage,'make-'+identifier,label,'从已知视图取得对应坐标，依次传递到待补图位。',
            'mark' if item['type']=='point' else 'draw',[item],sources,hold=140)
        refs.append(identifier)
        return identifier
    turns=[r['value'] if r['turn']<0 else r['point'][0] for r in rows if r['turn']]
    baseline=None
    if turns:
        a,b=min(turns)-10,max(turns)+10
        baseline=emit('miter','布置 45° 折转基线',[a,a+offset],[b,b+offset],[r['source'] for r in rows if r['turn']])
    for i,row in enumerate(rows):
        point=row['point'];j=row['axis'];value=row['value']
        end=aim if aim is not None else ([value,box[0][1]] if j==0 else [box[0][0],value])
        src=[row['source']]
        if row['turn']:src.append(baseline)
        for n,(label,a,b) in enumerate(route_geometry(row,end,offset)):
            src=[emit(str(i)+'-'+str(n),label+' · '+('定位特征' if aim is not None else '传递外形极限'),a,b,src)]
    return refs


def axis_probes(elements,target,orig,world,chart):
    """Intersect the required coordinate levels with given centerlines/contours."""
    rows=[];offset=orig['top'][1]-orig['left'][0]
    for j,(view,axis,turn) in enumerate(ROUTES[target]):
        desired=chart(view,world);value=desired[axis];rest=1-axis;candidates=[]
        for e in elements:
            if e['view']!=view or e['type']!='polyline' or not (outline(e) or e['layer']=='center'):continue
            for a,b in zip(e['points'],e['points'][1:]):
                span=b[axis]-a[axis]
                if abs(span)<1e-7:
                    if abs(a[axis]-value)>1e-5:continue
                    p=list(a);p[rest]=max(min(a[rest],b[rest]),min(desired[rest],max(a[rest],b[rest])))
                else:
                    t=(value-a[axis])/span
                    if not -1e-7<=t<=1+1e-7:continue
                    p=[a[k]+t*(b[k]-a[k]) for k in (0,1)]
                candidates.append((e['layer']!='center',dist(p,desired),e['id'],p))
        if not candidates:raise ValueError('孔轴坐标缺少已知图线的投影依据：'+view)
        _,_,key,p=min(candidates)
        rows.append(dict(view=view,axis=j,turn=turn,source=key,point=p,value=p[axis]+turn*offset))
    return rows


def validate_guides(doc,rows,box,owner,aim=None):
    from projection_constraints import _on_element
    pc=doc['projection_contract'];offset=pc['origins']['top'][1]-pc['origins']['left'][0]
    elements={e['id']:e for e in doc['scene']['elements']}
    actions=doc['timeline']['actions'];ix={t:i for i,a in enumerate(actions) for t in a['targets']}
    consumer=next(i for i,a in enumerate(actions) if a['id']==owner)
    def close(a,b):return dist(a,b)<1e-5
    def check(key,a,b,sources):
        item=elements[key];i=ix[key];stroke=actions[i]
        if item['type']=='point':good=close(a,b) and close(item['at'],a)
        else:good=len(item['points'])==2 and close(item['points'][0],a) and close(item['points'][1],b)
        if not good or item.get('until_stroke')!=owner or i>=consumer or key not in actions[consumer]['sources']:
            raise ValueError('传递线不对应当前作图笔')
        if any(k not in stroke['sources'] or ix.get(k,-1)>=i for k in sources):raise ValueError('传递先后或来源错误')
    prefix=owner+'-guide-'
    turns=[r['value'] if r['turn']<0 else r['point'][0] for r in rows if r['turn']]
    if turns:check(prefix+'miter',[min(turns)-10,min(turns)-10+offset],[max(turns)+10,max(turns)+10+offset],[r['source'] for r in rows if r['turn']])
    for i,r in enumerate(rows):
        e=elements[r['source']]
        if e['view']!=r['view'] or not _on_element(r['point'],e) or e['layer'] not in ('given','center'):
            raise ValueError('定位依据必须在题给图线上')
        end=aim if aim is not None else ([r['value'],box[0][1]] if r['axis']==0 else [box[0][0],r['value']])
        src=[r['source']]+([prefix+'miter'] if r['turn'] else [])
        for n,(_,a,b) in enumerate(route_geometry(r,end,offset)):
            key=prefix+str(i)+'-'+str(n);check(key,a,b,src);src=[key]


def check_candidates(candidates,given,target,tolerance=.05):
    """Compare independently projected alternatives in common coordinates and visibility classes."""
    from ch56_regression import discrepancy
    def same(a,b,view):
        for pen in ('visible','hidden'):
            p,q=a[view][pen],b[view][pen]
            if bool(p)!=bool(q) or (p and discrepancy(p,q)>tolerance):return False
        return True
    first,*others=candidates
    for alternative in others:
        if not all(same(first,alternative,v) for v in given):
            raise ValueError('候选实体与已知视图的轮廓或遮挡关系不一致。')
        if not same(first,alternative,target):
            directions={'front':'长度位置与高度','top':'长度位置与前后深度','left':'前后深度与高度'}
            raise ValueError('两张已知图相同，候选实体在待补图中的轮廓或显隐不同。需补充'+directions[target]+'的特征对应关系，或给出剖视。')
