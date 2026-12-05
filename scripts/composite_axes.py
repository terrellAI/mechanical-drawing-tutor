"""Derive bore and circular-projection centerlines from the same STEP used for HLR."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import base64
import math
import tempfile
from pathlib import Path


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def unit(a):
    length=math.sqrt(dot(a,a))
    return tuple(x/length for x in a)


def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])


def canonical(a):
    n=unit(a)
    return tuple(-v for v in n) if next(v for v in n if abs(v)>1e-7)<0 else n


def study_features(attachment):
    """Use analytic surfaces for bore depth and analytic edges for circular profiles."""
    import cadquery as cq
    with tempfile.TemporaryDirectory() as directory:
        path=Path(directory)/'model.step'
        path.write_bytes(base64.b64decode(attachment['base64'],validate=True))
        shape=cq.importers.importStep(str(path)).val()
    return shape_features(shape)


def shape_features(shape):
    from OCP.BRepAdaptor import BRepAdaptor_Surface,BRepAdaptor_Curve
    from OCP.TopAbs import TopAbs_REVERSED
    features=[]
    for face in shape.Faces():
        if face.geomType()!='CYLINDER' or face.wrapped.Orientation()!=TopAbs_REVERSED:continue
        surface=BRepAdaptor_Surface(face.wrapped,True);cyl=surface.Cylinder()
        p=cyl.Location().Coord();n=cyl.Axis().Direction().Coord()
        a,b=([x+t*y for x,y in zip(p,n)] for t in (surface.FirstVParameter(),surface.LastVParameter()))
        features.append(dict(kind='bore',a=a,b=b,r=cyl.Radius(),n=list(n)))
    rings={}
    for edge in shape.Edges():
        if edge.geomType()!='CIRCLE':continue
        curve=BRepAdaptor_Curve(edge.wrapped);circle=curve.Circle()
        c=circle.Location().Coord();n=canonical(circle.Axis().Direction().Coord());r=circle.Radius()
        key=tuple(round(x,5) for x in (*c,*n,r))
        entry=rings.setdefault(key,(c,n,r,[]))
        # Recover angular coverage in a shared frame even when STEP splits a ring at seams.
        base=min(((1,0,0),(0,1,0),(0,0,1)),key=lambda u:abs(dot(u,n)))
        u=unit(cross(n,base));v=cross(n,u)
        start,end=curve.FirstParameter(),curve.LastParameter()
        count=max(2,math.ceil((end-start)/(math.pi/3)))
        angles=[]
        for i in range(count+1):
            p=curve.Value(start+(end-start)*i/count).Coord()
            delta=tuple(x-y for x,y in zip(p,c));angles.append(math.atan2(dot(delta,v),dot(delta,u)))
        for s,t in zip(angles,angles[1:]):
            diff=(t-s+math.pi)%math.tau-math.pi
            low=min(s,s+diff)%math.tau;high=low+abs(diff)
            entry[3].append((low,min(high,math.tau)))
            if high>math.tau:entry[3].append((0,high-math.tau))
    for c,n,r,intervals in rings.values():
        last=0.
        for a,b in sorted(intervals):
            if a>last+1e-5:break
            last=max(last,b)
        if last>=math.tau-1e-5:features.append(dict(kind='circle',a=list(c),b=list(c),n=list(n),r=r))
    return features


def chart(view,p):
    x,y,z=p
    return {'front':(x,z),'top':(x,y),'left':(-y,z)}[view]


def projected_axes(features,view,origin,scale):
    """Union only overlapping collinear intervals. Retain their feature identities."""
    groups={};needs={}
    def page(point):
        x,y=chart(view,point)
        return (origin[0]+scale*x,origin[1]-scale*y)
    def interval(a,b,i):
        dx,dy=b[0]-a[0],b[1]-a[1];u=canonical((dx,dy));v=(-u[1],u[0])
        offset=dot(v,a);key=tuple(round(k,5) for k in (*u,offset))
        axis=groups.setdefault(key,(u,v,offset,[]))
        axis[3].append((*sorted((dot(u,a),dot(u,b))),i))
    for i,f in enumerate(features):
        a,b=page(f['a']),page(f['b'])
        if math.hypot(*chart(view,f['n']))<1e-7:
            rad=f['r']*scale+4
            interval((a[0]-rad,a[1]),(a[0]+rad,a[1]),i)
            interval((a[0],a[1]-rad),(a[0],a[1]+rad),i)
            needs[i]='cross'
        elif f['kind']=='bore':
            u=unit([b[0]-a[0],b[1]-a[1]])
            interval([a[k]-4*u[k] for k in (0,1)],[b[k]+4*u[k] for k in (0,1)],i)
            needs[i]='axial'
    lines=[];targets={i:[] for i in needs}
    for u,v,offset,spans in groups.values():
        merged=[]
        for start,end,i in sorted(spans):
            if merged and start<=merged[-1][1]+1e-5:
                merged[-1][1]=max(end,merged[-1][1]);merged[-1][2].add(i)
            else:merged.append([start,end,{i}])
        for start,end,owners in merged:
            identifier=f'center-{view}-{len(lines)+1}'
            pts=[[t*u[k]+offset*v[k] for k in (0,1)] for t in (start,end)]
            lines.append(dict(id=identifier,type='polyline',view=view,layer='center',line_type='center',color='#465768',width=.85,points=pts))
            for i in owners:targets[i].append(identifier)
    return lines,[dict(feature=i,mode=needs[i],targets=targets[i]) for i in sorted(needs)]
