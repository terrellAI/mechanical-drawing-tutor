"""Exercise the shipped projection players with Chromium at desktop and mobile widths."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright
from builtin_projection import BUILTIN_FILES, _embedded_json, decode_case_document

ROOT=Path(__file__).resolve().parents[1]/'assets'/'builtin'

# Inspect the real SVG and the opaque CAD panel in the lesson iframe.
LEGACY=r"""root=>{
  const doc=root.ownerDocument, lesson=JSON.parse(doc.querySelector('#lesson-data').textContent);
  const api=doc.defaultView.mechanicalLesson, svg=doc.querySelector('#drawing');
  const guides=lesson.scene.elements.filter(e=>['construction','transfer'].includes(e.layer)&&['point','polyline','circle'].includes(e.type));
  const actions=lesson.timeline.actions;
  const nodes=new Map([...doc.querySelectorAll('#scene-elements [data-element-id]')].map(n=>[n.dataset.elementId,n]));
  const toggle=doc.querySelector('#aux-toggle'), frames=new Set(Object.values(lesson.drawing_workflow?.layout_frames||{}));
  const owners=new Map(), times=new Map();
  let total=0;
  for(const action of actions){
    const window={start:total,end:total+action.duration_ms};
    times.set(action.id,window);
    for(const id of action.targets)owners.set(id,window);
    total=window.end+action.hold_ms;
  }
  if(!toggle.checked||total!==api.getState().durationMs)throw Error('Unexpected initial playback state');
  const groups=new Map();
  function sample(time,record){
    time=Math.min(total,Math.max(0,time));
    if(!groups.has(time))groups.set(time,new Set());
    groups.get(time).add(record);
  }
  const records=guides.map(e=>{
    if(!nodes.has(e.id))throw Error('Missing SVG guide '+e.id);
    const owner=owners.get(e.id), frame=frames.has(e.id);
    const born=owner?owner.start:(e.stage??0)===0?-Infinity:Infinity;
    const startRemoval=e.hide_after_action_id?times.get(e.hide_after_action_id):null;
    const endRemoval=e.until_stroke?times.get(e.until_stroke):null;
    if((e.hide_after_action_id&&!startRemoval)||(e.until_stroke&&!endRemoval))throw Error('Unknown retirement action '+e.id);
    const record={id:e.id,node:nodes.get(e.id),born,frame,startRemoval,endRemoval};
    if(startRemoval||endRemoval){
      const cutoff=startRemoval?startRemoval.start:endRemoval.end;
      if(!owner||born>=cutoff)throw Error('Guide has no visible interval '+e.id);
      for(const t of [born,born+1,cutoff-1,cutoff,cutoff+1])sample(t,record);
    }
    return record;
  });
  function check(time,entries,helpers){
    for(const r of entries){
      const live=time>r.born && (!r.startRemoval||(r.frame?time<r.startRemoval.start:time<=r.startRemoval.start)) &&
        (!r.endRemoval||time<r.endRemoval.end) && (helpers||r.frame);
      const displayed=r.node.getAttribute('display')!=='none' && +getComputedStyle(r.node).opacity>0;
      if(displayed!==live)throw Error('Expected '+(live?'visible ':'hidden ')+r.id+' at '+time+'ms, helpers='+helpers);
    }
  }
  const stamps=[...groups.keys()].sort((a,b)=>a-b);
  // Re-enter the same lifetime boundaries in reverse to expose stale SVG visibility after rewind.
  for(const t of [...stamps,...stamps.reverse()]){
    api.seek(t);check(t,groups.get(t),true);
  }
  for(const fraction of [0,.23,.51,.77,1,.51,0,1]){
    const t=total*fraction;
    api.seek(t);check(t,records,true);
    if(!toggle.disabled){
      toggle.click();check(t,records,false);
      toggle.click();check(t,records,true);
    }
  }
  const panel=doc.querySelector('#cad-host'),rect=panel.getBoundingClientRect(),matrix=svg.getScreenCTM();
  function covers(a,b){
    let t0=0,t1=1;
    for(const [k,lo,hi] of [['x',rect.left+1,rect.right-1],['y',rect.top+1,rect.bottom-1]]){
      const delta=b[k]-a[k];
      if(Math.abs(delta)<1e-8){if(a[k]<lo||a[k]>hi)return false;}
      else{const u=(lo-a[k])/delta,v=(hi-a[k])/delta;t0=Math.max(t0,Math.min(u,v));t1=Math.min(t1,Math.max(u,v));}
    }
    return t1>=t0;
  }
  for(const e of guides.filter(e=>rect.width&&e.view!=='iso'&&e.points)){
    const p=e.points.map(([x,y])=>new DOMPoint(x,y).matrixTransform(matrix));
    if(p.slice(1).some((b,i)=>covers(p[i],b)))throw Error('CAD covers '+e.id);
  }
  return guides.length;
}"""

EXAMPLES=r"""()=>{
 const select=(id,value,event='change')=>{const e=document.getElementById(id);e.value=value;e.dispatchEvent(new Event(event));};
 const paths=()=>new Set([...document.querySelectorAll('#step-fig [data-role="transfer"],#step-fig [data-role="axis-transfer"]')].map(e=>e.getAttribute('points')));
 const equal=(a,b)=>a.size===b.size&&[...a].every(x=>b.has(x));
 let checked=0;
 for(const [i,c] of data.cases.entries()){
   select('case',i);
   for(const [j,g] of c.geometry.entries()){
     select('variant',j);
     for(const option of [...document.querySelector('#target').options]){
       const v=option.value;select('target',v);
       const seek=n=>select('stroke',n,'input'),n=+document.querySelector('#stroke').max;
       const doc=g.construction[v], mid=Math.floor(n/2);
       const fmt=points=>points.map(p=>p.map(x=>x.toFixed(2)).join(',')).join(' ');
       // A chapter step is displayed after its action has completed.
       let expected;
       if(doc){
         const owner=new Map(),order=new Map(),frames=new Set(Object.values(doc.drawing_workflow?.layout_frames||{}));
         doc.timeline.actions.forEach((a,k)=>{order.set(a.id,k+1);a.targets.forEach(id=>owner.set(id,k+1));});
         if(n!==doc.timeline.actions.length)throw Error('Incomplete chapter timeline '+c.id);
         const rows=doc.scene.elements.filter(e=>e.view!=='iso'&&e.type==='polyline'&&
           (['construction','transfer'].includes(e.layer)||e.layer==='center'&&!c.model.given.includes(e.view)));
         expected=(k,show)=>new Set(rows.filter(e=>owner.get(e.id)<=k && !(order.get(e.until_stroke)<=k) &&
           !(order.get(e.hide_after_action_id)<=k) && (show||e.layer==='center'||frames.has(e.id))).map(e=>fmt(e.points)));
       }else{
         const b=g.bounds,center=b.slice(0,3).map((x,k)=>(x+b[k+3])/2);
         const scale=110/Math.max(1,...center.map((_,k)=>b[k+3]-b[k]));
         const basis=v==='iso'?[[Math.sqrt(3)/2,Math.sqrt(3)/2,0],[-.5,.5,1]]:[[1,-1/Math.sqrt(8),0],[0,1/Math.sqrt(8),1]];
         const project=p=>basis.map((row,k)=>{
           const d=row.reduce((a,x,i)=>a+x*(p[i]-center[i]),0);
           return (k===0?342:274)+(k===0?1:-1)*scale*d;
         });
         const refs=[],[cx,cy]=center;
         for(const [i,[kind,path]] of g.strokes[v].entries()){
           if(g.givenOutline[v]?.includes(i)||(kind==='hidden'&&!document.querySelector('#hidden').checked))continue;
           refs.push(g.axisSupports[v][i].map(j=>{
             const [x,y,z]=path[j];
             return fmt([[cx,cy,b[2]],[x,cy,b[2]],[x,y,b[2]],[x,y,z]].map(project));
           }));
         }
         if(n!==2*refs.length)throw Error('Incomplete axonometric timeline '+c.id);
         expected=(k,show)=>new Set(show?refs.slice(0,Math.ceil(k/2)).flat():[]);
       }
       function check(k,show){
         if(!equal(paths(),expected(k,show)))throw Error(c.id+' '+v+' at step '+k+', helpers='+show);
       }
       for(let k=0;k<=n;k++){seek(k);check(k,true);}
       for(const k of [mid,0,n]){
         seek(k);check(k,true);
         document.querySelector('#helpers').click();check(k,false);
         document.querySelector('#helpers').click();check(k,true);
       }
       checked++;
     }
   }
 }
 return checked;
}"""


def check(browser,width):
    page=browser.new_page(viewport={'width':width,'height':820})
    try:
        courses=[(ROOT/name,edition,count) for name,edition,count in BUILTIN_FILES]
        courses.append((ROOT.parents[1]/'examples/composite-study.html','composite',44))
        for path,edition,count in courses:
            course=_embedded_json(path.read_text(),'course-data')
            if len(course['cases'])!=count:raise ValueError(f'Unexpected {edition} course size')
            total=0
            page.goto(path.as_uri())
            for row in course['cases']:
                title=_embedded_json(decode_case_document(row),'lesson-data')['title']
                page.select_option('#case-select',row['id'])
                page.wait_for_function("""t=>{const d=document.querySelector('#lesson-frame').contentDocument;return d?.defaultView.mechanicalLesson && d.title===t+' · 跟着逐笔画' && document.querySelector('#loading-state').hidden}""",arg=title)
                try:
                    total+=page.frame_locator('#lesson-frame').locator('html').evaluate(LEGACY)
                except Exception as exc:
                    raise AssertionError(f'{width}px {edition} {row["id"]}') from exc
            print(f'{width}px {edition} {count} cases, {total} guides',flush=True)
        page.goto((ROOT/'projection_textbook_cases_ch5_ch6.html').as_uri())
        page.locator('#helpers').wait_for()
        print(f'{width}px examples {page.evaluate(EXAMPLES)} target/parameter combinations',flush=True)
    finally:
        page.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser',help='Chromium executable path')
    parser.add_argument('--width',type=int,action='append',help='Viewport width; default 1280 and 390')
    args=parser.parse_args()
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(executable_path=args.browser,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        for width in args.width or [1280,390]:
            check(browser,width)
        browser.close()
