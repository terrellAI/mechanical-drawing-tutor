"""Exercise the shipped projection players with Chromium at desktop and mobile widths."""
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
  const owners=new Map(lesson.timeline.actions.flatMap((a,i)=>a.targets.map(k=>[k,i])));
  const nodes=new Map([...doc.querySelectorAll('[data-element-id]')].map(n=>[n.dataset.elementId,n]));
  const visible=e=>{const n=nodes.get(e.id);return n&&n.getAttribute('display')!=='none'&&+getComputedStyle(n).opacity>0;};
  if(!doc.querySelector('#aux-toggle').checked)throw Error('Auxiliary lines are disabled initially');
  for(const t of [0,.23,.51,.77,1,.51,0,1]){
    api.seek(api.getState().durationMs*t);
    const state=api.getState();
    for(const e of guides){
      const i=owners.get(e.id);
      const expected=i===undefined?(e.stage??0)===0:i<state.actionIndex||i===state.actionIndex&&state.actionProgress>0;
      if(Boolean(visible(e))!==expected)throw Error('Unexpected visibility at '+t+' for '+e.id);
    }
  }
  const toggle=doc.querySelector('#aux-toggle');
  toggle.click();if(guides.some(visible))throw Error('A guide remained with helpers off');
  toggle.click();if(!guides.every(visible))throw Error('Some guides were lost on restore');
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
       let last=new Set(),mid=new Set();
       for(let k=0;k<=n;k++){
         seek(k);const current=paths();
         if([...last].some(p=>!current.has(p)))throw Error(c.id+' '+v+' loses a guide at '+k);
         if(k===Math.floor(n/2))mid=current;
         last=current;
       }
       const doc=g.construction[v];
       if(doc){
         const drawn=new Set(doc.timeline.actions.flatMap(a=>a.targets));
         const expected=new Set(doc.scene.elements.filter(e=>drawn.has(e.id)&&e.type==='polyline'&&['construction','transfer'].includes(e.layer)).map(e=>e.points.map(p=>p.map(x=>x.toFixed(2)).join(',')).join(' ')));
         if(!equal(last,expected))throw Error(c.id+' incomplete orthographic construction');
       }else{
         const b=g.bounds,center=b.slice(0,3).map((x,k)=>(x+b[k+3])/2);
         const scale=110/Math.max(1,...center.map((_,k)=>b[k+3]-b[k]));
         const basis=v==='iso'?[[Math.sqrt(3)/2,Math.sqrt(3)/2,0],[-.5,.5,1]]:[[1,-1/Math.sqrt(8),0],[0,1/Math.sqrt(8),1]];
         const project=p=>basis.map((row,k)=>{
           const d=row.reduce((a,x,i)=>a+x*p[i],0)-row.reduce((a,x,i)=>a+x*center[i],0);
           return ((k===0?342:274)+(k===0?1:-1)*scale*d).toFixed(2);
         }).join(',');
         const expected=new Set(),[cx,cy]=center;
         for(const [i,[kind,path]] of g.strokes[v].entries()){
           if(g.givenOutline[v]?.includes(i)||(kind==='hidden'&&!document.querySelector('#hidden').checked))continue;
           for(const j of g.axisSupports[v][i]){
             const [x,y,z]=path[j];
             expected.add([[cx,cy,b[2]],[x,cy,b[2]],[x,y,b[2]],[x,y,z]].map(project).join(' '));
           }
         }
         if(!equal(last,expected))throw Error(c.id+' missing axonometric supports');
       }
       document.querySelector('#helpers').click();if(paths().size)throw Error('Hide failed');
       document.querySelector('#helpers').click();if(!equal(last,paths()))throw Error('Restore failed');
       seek(Math.floor(n/2));if(!equal(mid,paths()))throw Error('Rewind failed');
       checked++;
     }
   }
 }
 return checked;
}"""


def check(browser,width):
    page=browser.new_page(viewport={'width':width,'height':820})
    try:
        for filename,edition,count in BUILTIN_FILES:
            path=ROOT/filename
            course=_embedded_json(path.read_text(),'course-data')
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
