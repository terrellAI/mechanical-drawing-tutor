// Browser-side probes. All content changes go through the course's UI controls.
async function auditUi({kind, value, secondary, variant, plan}) {
  const $=id=>document.getElementById(id);
  function require(test, message){ if(!test) throw new Error(message); }
  function select(id,value){const element=$(id);element.value=value; require(element.selectedIndex>=0, id+' missing '+value);element.dispatchEvent(new Event('change',{bubbles:true}));}
  function range(id,value){$(id).value=value;$(id).dispatchEvent(new Event('input',{bubbles:true}));}
  const options=id=>Array.from($(id).options,o=>[o.value,o.textContent]);
  const ticks=()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
  async function awaitMotion(get){
    const end=performance.now()+3000;
    do{await ticks();}while(get().timeMs===0 && performance.now()<end);
  }
  function geometries(parent){
    return [...parent.querySelectorAll('polyline,path,line,circle,ellipse,polygon,rect')].filter(n=>{
      if(getComputedStyle(n).display==='none'||getComputedStyle(n).visibility==='hidden') return false;
      return n instanceof SVGGeometryElement && n.getTotalLength()>0;
    });
  }
  function grab(canvas){
    const image=document.createElement('canvas');image.width=128;image.height=96;
    const ctx=image.getContext('2d',{willReadFrequently:true});
    ctx.drawImage(canvas,0,0,128,96);
    const px=ctx.getImageData(0,0,128,96).data,colors=new Set();
    let hash=2166136261,ink=0;
    for(let i=0;i<px.length;i+=4) {
      const c=((px[i]<<24)^(px[i+1]<<16)^(px[i+2]<<8)^px[i+3])>>>0;
      colors.add(c);
      if(px[i+3]>10) ink++;
      hash=Math.imul(hash^c,16777619)>>>0;
    }
    return {colors:colors.size,ink,hash};
  }
  async function cad(canvas){
    require(!canvas.closest('[hidden]') && !$('cad-preset').disabled,'3D controls unavailable: '+$('cad-status').textContent);
    canvas.scrollIntoView({block:'center',inline:'center'});
    select('cad-preset','iso');
    await ticks();
    const iso=grab(canvas);
    require(iso.colors>1 && iso.ink>0,'empty 3D raster '+JSON.stringify(iso)+' '+JSON.stringify(canvas.getBoundingClientRect()));
    const axis=$('cad-axis-x').getAttribute('x2')+','+$('cad-axis-x').getAttribute('y2');
    select('cad-preset','front');await ticks();
    const front=grab(canvas);
    const frontAxis=$('cad-axis-x').getAttribute('x2')+','+$('cad-axis-x').getAttribute('y2');
    require(axis!==frontAxis,'3D axis did not rotate');
    if(front.hash===iso.hash){
      select('cad-preset','left');await ticks();
      require(grab(canvas).hash!==iso.hash,'3D raster invariant across three orientations');
    }
    select('cad-display','wireframe');await ticks();
    const viewer=window.mechanicalCadViewer;
    if(viewer) require(viewer.available && viewer.getState().display==='wireframe','wireframe failed');
    select('cad-display','shaded-edges');select('cad-preset','iso');
    const r=canvas.getBoundingClientRect();
    function pointer(type, x, y, buttons) {
      canvas.dispatchEvent(new PointerEvent(type,{pointerId:31,pointerType:'mouse',button:0,
        buttons,clientX:r.left+x,clientY:r.top+y,bubbles:true,cancelable:true}));
    }
    pointer('pointerdown',r.width/2,r.height/2,1);
    pointer('pointermove',r.width/2+31,r.height/2+12,1);
    pointer('pointerup',r.width/2+31,r.height/2+12,0);
    require($('cad-preset').value==='custom','orbit gesture did not change view');
    if(viewer){
      const before=viewer.getState().zoom;$('cad-plus').click();
      require(viewer.getState().zoom>before,'3D zoom inactive');
    }
    $('cad-reset').click();
    return {renderer:viewer?.getState().renderer||'webgl',colors:iso.colors,ink:iso.ink,orbit:true};
  }
  if(kind==='lesson'){
    const player=window.mechanicalLesson, get=()=>player.getState();
    require(player && plan.actionCount>0,'player/timeline missing');
    const elCount=$('scene-elements').querySelectorAll(':scope > [data-element-id]').length;
    require(elCount>0 && elCount===plan.elementCount,'scene element count differs');
    require($('lesson-title').textContent===plan.title, 'wrong lesson title');
    $('drawing').scrollIntoView({block:'center'});$('from-start').click();
    const start=get();require(start.timeMs===0 && start.durationMs>0,'invalid timeline start');
    select('speed-select','4');await ticks();$('step-next').click();
    await awaitMotion(get);
    require(get().timeMs>0,'next stroke did not advance (visibility '+document.visibilityState+', playing '+get().playing+')');
    if(get().playing)$('play-pause').click();
    const afterNext=get().timeMs;$('step-prev').click();
    require(get().timeMs<afterNext,'previous stroke did not go back');
    $('from-start').click();$('play-pause').click();await awaitMotion(get);
    require(get().timeMs>0,'playback clock stationary');
    if(get().playing)$('play-pause').click();
    const probe=plan.probe;
    let partial=false;
    if(probe){
      range('timeline-progress',Math.round(probe.ms+probe.d*.47));
      const node=[...$('scene-elements').children].find(n=>n.dataset.elementId===probe.id);
      const p=Number(node.dataset.progress);
      if(p>0&&p<1){
        const a=node.getTotalLength();
        range('timeline-progress',Math.ceil(probe.ms+probe.d*.85));
        const b=node.getTotalLength();
        require(a>0 && b>a,'partial stroke geometry unchanged '+probe.id+' ['+a+', '+b+']');
        partial=true;
      }
    }
    for(const [stage] of options('step-select')){
      select('step-select',stage); require(String(get().stepIndex)===stage,'chapter switch failed');
    }
    if($('cad-plane-stage')){
      for(const [stage] of options('cad-plane-stage'))select('cad-plane-stage',stage);
    }
    $('show-complete').click();
    const completed=get();
    require(completed.timeMs===plan.duration && completed.timeMs===completed.durationMs && $('step-next').disabled,'end of timeline not reached');
    require(completed.actionIndex+1===plan.actionCount,'incorrect action count');
    const inks=geometries($('scene-elements')).length;
    require(inks>0,'no visible, nonempty SVG geometry at completion');
    const auxiliaryAvailable=!$('aux-toggle').disabled;
    if(auxiliaryAvailable){const aids=get().auxiliary;$('aux-toggle').click();
      require(aids!==get().auxiliary,'auxiliary toggle inactive');$('aux-toggle').click();}
    else require(!plan.guides,'auxiliary button disabled despite guide geometry');
    const v=plan.model ? await cad($('cad-canvas')) : null;
    const attachmentVisible=!$('cad-download').hidden;require(attachmentVisible===!!plan.attachment,'STEP download control mismatch');
    return {title:$('lesson-title').textContent,actions:completed.actionIndex+1,chapters:options('step-select').length,planeStages:options('cad-plane-stage').length,svgElements:elCount,finalInk:inks,auxiliaryAvailable,partialStroke:partial,canvas:v,stepAttachment:attachmentVisible};
  }
  if(kind==='rule'){
    select('rule',value);const ink=geometries($('rule-img')).length;
    const heading=$('rule-text').querySelector('h2').textContent;
    require(ink>0 && $('rule').selectedOptions[0].textContent.includes(heading),'rule did not render');
    return {heading,ink};
  }
  if(kind==='section'||kind==='graph'){
    const id=kind==='graph'?'graph-node':'section-select',box=$(kind==='graph'?'graph-info':'section-body');
    select(id,value);const heading=box.querySelector('h2').textContent;
    require(heading && $(id).selectedOptions[0].textContent.includes(heading)&&box.querySelectorAll('p').length>=3,'section/node content missing');
    return {heading};
  }
  if(kind==='stage'){
    select('stage',value);
    const ink=[...$('stage-views').querySelectorAll('figure')].map(n=>geometries(n).length);
    require(ink.length===4 && ink.every(n=>n>0),'stage projection missing');
    require($('stage').selectedOptions[0].textContent.includes($('feature').textContent) && $('cmd').textContent.trim(),'wrong stage');
    return {heading:$('feature').textContent,ink,canvas:await cad($('canvas'))};
  }
  if(kind==='catalog'){
    select('case',value);const heading=$('work').querySelector('h2').textContent;
    require(heading===$('case').selectedOptions[0].textContent,'catalog selection mismatch');
    const draw=$('axis-views'),first=[...draw.querySelectorAll('figure')].map(n=>geometries(n).length);
    require(first.length===2 && first.every(n=>n>0),'missing axonometric geometry');
    $('hidden').click();
    const withHidden=[...draw.querySelectorAll('figure')].map(n=>geometries(n).length);
    require(withHidden.every((n,i)=>n>=first[i]),'hidden edge toggle lost visible projections');
    const details=$('work').querySelector('details');details.querySelector('summary').click();
    const ortho=[...details.querySelectorAll('figure')].map(n=>geometries(n).length);
    require(details.open && ortho.length===3 && ortho.every(n=>n>0),'orthographic cross-check missing');
    return {heading,first,withHidden,ortho,original:!!$('orig-details')};
  }
  if(kind==='example'){
    select('variant',variant);select('target',secondary);
    const max=Number($('stroke').max),draw=$('step-fig'),first=draw.innerHTML;
    require(max>0 && Number($('stroke').value)===0,'invalid example timeline');
    $('next').click();require(Number($('stroke').value)===1,'advance failed');
    $('prev').click();require(Number($('stroke').value)===0,'reverse failed');
    range('stroke',Math.ceil(max/2));const mid=draw.innerHTML;
    range('stroke',max);
    const ink=geometries(draw).length, constructed=draw.querySelectorAll('[data-role="constructed"]').length;
    require(ink>0 && constructed>0 && mid!==first && draw.innerHTML!==first,'no constructed solution geometry');
    $('helpers').click();require(!$('helpers').checked,'helper checkbox');$('helpers').click();
    if(!$('hidden').disabled){$('hidden').click();require($('hidden').checked,'hidden toggle');}
    return {target:secondary,variant,actions:max,ink,constructed};
  }
  throw Error('unrecognized UI '+kind);
}
