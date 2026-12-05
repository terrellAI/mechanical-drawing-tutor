"""Keep each step's paper constructions visible next to the interactive CAD panel."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import math


def _crosses(a, b, rect):
    enter, leave = 0., 1.
    for axis in (0, 1):
        low, high = rect[axis], rect[axis] + rect[axis + 2]
        delta = b[axis] - a[axis]
        if abs(delta) < 1e-9:
            if not low <= a[axis] <= high:
                return False
            continue
        first, last = sorted(((low-a[axis])/delta, (high-a[axis])/delta))
        enter, leave = max(enter, first), min(leave, last)
    return enter <= leave


def _covered(element, bounds):
    # Allow the drawn line or point its actual half-width at the CAD border.
    pad = element.get('radius', 3) if element['type']=='point' else element.get('width', 1)/2
    x, y, w, h = bounds
    rect = [x-pad, y-pad, w+2*pad, h+2*pad]
    if element['type']=='circle':
        cx,cy = element['center']
        nearest = [max(rect[i],min(rect[i]+rect[i+2],v)) for i,v in enumerate((cx,cy))]
        farthest = max(math.hypot(cx-px,cy-py) for px in (rect[0],rect[0]+rect[2]) for py in (rect[1],rect[1]+rect[3]))
        return math.dist(nearest,(cx,cy)) <= element['radius'] <= farthest
    path = element.get('points') or [element['at'],element['at']]
    return any(_crosses(a,b,rect) for a,b in zip(path,path[1:]))


def _guides(lesson):
    return [e for e in lesson['scene']['elements'] if e.get('view')!='iso'
            and e.get('layer') in ('construction','transfer') and e['type'] in ('polyline','point','circle')]


def validate_auxiliary_guides(lesson):
    guides = _guides(lesson)
    for e in guides:
        flow=lesson.get('drawing_workflow',{})
        is_frame=e['id'] in flow.get('layout_frames',{}).values() and e.get('hide_after_action_id')=='finish-drawing'
        if (e.get('hide_after_action_id') and not is_frame) or e.get('opacity',1)<=0:
            raise ValueError('A completed projection guide must stay visible: '+e['id'])
    panel = lesson.get('views',{}).get('iso',{}).get('bounds')
    if panel and lesson.get('model3d'):
        for e in guides:
            if _covered(e,panel):
                raise ValueError('CAD covers projection guide: '+e['id'])


def reserve_cad_space(lesson):
    panel = lesson.get('views',{}).get('iso',{}).get('bounds')
    if not panel or not lesson.get('model3d') or not any(_covered(e,panel) for e in _guides(lesson)):
        return
    scene = lesson['scene']
    edge = scene['width']
    for e in scene['elements']:
        if e.get('view')=='iso':
            continue
        if e['type']=='circle':
            edge=max(edge,e['center'][0]+e['radius'])
        else:
            edge=max(edge, *(p[0] for p in (e.get('points') or [e.get('at',[0,0])])))
    shift = edge + 24 - panel[0]
    lesson['views']['iso']['bounds'] = [panel[0]+shift,*panel[1:]]
    for e in scene['elements']:
        if e.get('view')=='iso':
            for key in ('at','center'):
                if key in e:
                    e[key]=[e[key][0]+shift,e[key][1]]
            if 'points' in e:
                e['points']=[[x+shift,y] for x,y in e['points']]
    scene['width'] = math.ceil(edge+24+panel[2]+24)


def validate_paired_transfers(lesson, records):
    elements={e['id']:e for e in lesson['scene']['elements']}
    owners={target:(i,a) for i,a in enumerate(lesson['timeline']['actions']) for target in a['targets']}
    for row in records:
        source,guide,locus,target=(elements[row[key]] for key in ('source','guide','locus','target'))
        a,b=source['at'],target['at']
        def requires(item, references):
            step,action=owners[item['id']]
            if any(e['id'] not in action['sources'] or owners.get(e['id'],(-1,None))[0]>=step for e in references):
                raise ValueError('Paired-view construction is out of order')
        if {source['view'],target['view']}!={'front','top'} or abs(a[0]-b[0])>1e-6:
            raise ValueError('Paired-view projector must share the length coordinate')
        if guide.get('points')!=[a,b] or guide['layer']!='construction' or owners[guide['id']][1]['kind']!='draw':
            raise ValueError('The finite paired-view projector must be drawn')
        if locus['view']!=target['view']:
            raise ValueError('Receiving locus must belong to the target view')
        hit=False
        for u,v in zip(locus.get('points',[]),locus.get('points',[])[1:]):
            if abs(v[0]-u[0])>1e-8:
                f=(b[0]-u[0])/(v[0]-u[0])
                if -1e-8<=f<=1+1e-8 and abs(u[1]+f*(v[1]-u[1])-b[1])<1e-6:
                    hit=True
        if not hit and not (locus['type']=='point' and math.dist(locus['at'],b)<1e-6):
            raise ValueError('The finite receiving locus must intersect the projector at the target')
        requires(guide,[source])
        requires(target,[guide,locus])
