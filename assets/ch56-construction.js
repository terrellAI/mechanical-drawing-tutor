/* Browser projects only world-space samples. All views share the same paper scale. */
function paperPoint(p,view) {
  const [x,y,z]=p;
  switch(view) {
    case "front": return [x,z];
    case "top": return [x,y];
    case "left": return [-y,z];
    case "iso": return [(x+y)*Math.sqrt(3)/2,(-x+y)/2+z];
    case "cabinet": return [x-y/Math.sqrt(8),z+y/Math.sqrt(8)];
    default: throw Error("未知投影视向");
  }
}
function projectedDrawing(strokes,view) {
  const out={visible:[],hidden:[]};
  for(const [kind,path] of strokes) out[kind].push(path.map(p=>paperPoint(p,view)));
  return out;
}
function constructionSheet(model,geometry,target,current,helpers,showHidden) {
  const {strokes,bounds:b,givenOutline}=geometry;
  const axon=Object.keys(strokes).find(k=>k==="iso"||k==="cabinet");
  const cx=(b[0]+b[3])/2, cy=(b[1]+b[4])/2, cz=(b[2]+b[5])/2;
  const span=Math.max(b[3]-b[0],b[4]-b[1],b[5]-b[2],1);
  const scale=110/span;
  const center=[cx,cy,cz];
  const centers={front:[115,97],left:[342,97],top:[115,274],iso:[342,274],cabinet:[342,274]};
  const place=(p,k)=>{
    const [u,v]=paperPoint(p,k),[a,h]=paperPoint(center,k),[ox,oy]=centers[k];
    return [ox+(u-a)*scale,oy-(v-h)*scale];
  };
  const fmt=p=>p.map(t=>t.toFixed(2)).join(",");
  const line=(points,color,width,dash="",role="")=>'<polyline data-role="'+role+'" fill="none" stroke="'+color+'" stroke-width="'+width+'" stroke-linecap="round" stroke-linejoin="round"'+(dash?' stroke-dasharray="'+dash+'"':'')+' points="'+points.map(fmt).join(" ")+'"/>';
  const label=(x,y,t)=>'<text x="'+x+'" y="'+y+'" font-size="11" fill="#526170">'+esc(t)+'</text>';
  const marker=([x,y])=>'<circle cx="'+x+'" cy="'+y+'" r="2.6" fill="#0069ba"/>';
  const supplied=new Set(givenOutline[target]||[]);
  const ids=strokes[target].map((_,i)=>i).filter(i=>!supplied.has(i)&&(showHidden||strokes[target][i][0]==="visible"));
  const finished=ids.slice(0,Math.floor(current/2)),active=current?ids[Math.floor((current-1)/2)]:null;
  const started=ids.slice(0,Math.ceil(current/2));
  const dots=[],ink=[],dash=[],captions=[];
  for(const k of ["front","left","top",axon].filter(Boolean)){
    const given=model.given.includes(k);
    if(!given&&k!==target)continue;
    const [x,y]=centers[k];
    captions.push(label(x-60,y-71,names[k]+(k===target?" · 待作":model.partial?" · 已知轮廓":" · 已知")));
    for(const [i,[kind,path]] of strokes[k].entries()){
      const suppliedHere=given && (!model.partial || givenOutline[k].includes(i));
      if(!suppliedHere && !(k===target && finished.includes(i)))continue;
      if(!showHidden&&kind==="hidden"&&k===target)continue;
      const activeStroke=k===target && active===i;
      (kind==="visible"?ink:dash).push(line(path.map(p=>place(p,k)),activeStroke?"#0069ba":colors[kind],kind==="visible"?1.6:1,kind==="hidden"?"4 3":"",k===target&&!suppliedHere?"constructed":"given"));
    }
  }
  let guides="";
  if(helpers){
    const samples=new Map(), marked=new Set();
    for(const index of started){
      const path=strokes[target][index][1];
      for(const i of geometry.axisSupports[target][index]){
        const point=path[i];
        samples.set(JSON.stringify(point),point);
      }
    }
    for(const p of samples.values()){
      const origin=[cx,cy,b[2]],[x,y,z]=p;
      const trace=[origin,[x,origin[1],origin[2]],[x,y,origin[2]],[x,y,z]].map(q=>place(q,target));
      guides+=line(trace,"#4393bf",.8,"3 2","axis-transfer");
      for(const k of [...model.given,target]){
        const xy=place(p,k), key=fmt(xy);
        if(!marked.has(key))dots.push(marker(xy));
        marked.add(key);
      }
    }
  }
  return {count:2*ids.length,active:active==null?null:strokes[target][active],
    svg:'<svg class="draw" viewBox="0 0 458 355" role="img" aria-label="同一比例的投影作图">'+captions.join("")+guides+dash.join("")+ink.join("")+dots.join("")+'</svg>'};
}
function certifiedSheet(geometry,model,target,current,helpers){
  const doc=geometry.construction[target], actions=doc.timeline.actions;
  const stage=actions.slice(0,current),active=stage.at(-1),recent=new Set(active?[...active.sources,...active.targets]:[]);
  const seen=new Set(stage.flatMap(a=>a.targets)),elements=doc.scene.elements,base=[],ink=[],guide=[];
  function line(p,color,w,dash,role){
    return '<polyline fill="none" data-role="'+role+'" stroke="'+color+'" stroke-width="'+w+'" '+(dash?'stroke-dasharray="'+dash+'"':'')+' points="'+p.map(q=>q.map(v=>v.toFixed(2)).join(",")).join(" ")+'"/>';
  }
  function label(x,y,t){return '<text x="'+x+'" y="'+y+'" font-size="10" fill="#526170">'+esc(t)+'</text>'}
  const captions=[["front",54,22],["top",54,200],["left",280,22]].map(([k,x,y])=>label(x,y,names[k]+((k===target||target==="three")?" · 作图":model.given.includes(k)?" · 已知":" · 外包基准框"))).join("");
  const done=new Set(stage.map(a=>a.id));
  for(const e of elements){
    if(e.view==="iso" || done.has(e.until_stroke) || done.has(e.hide_after_action_id))continue;
    const center=e.layer==="center", frame=e.id.startsWith("layout-box-");
    const fixed=e.layer==="given" || (center && model.given.includes(e.view)),solution=e.layer==="solution",now=recent.has(e.id);
    if(!fixed&&!seen.has(e.id))continue;
    if(!fixed&&!solution&&!center&&!frame&&!helpers)continue;
    const color=e.color|| (e.id.startsWith("frame-")?"#a1b3c2":e.layer==="transfer"?"#c88122":now?"#137aba":fixed||solution?colors[e.line_type||"visible"]:"#5c98ba");
    if(e.type==="polyline"){
      const item=line(e.points,color,frame ? 0.7 : center ? 0.8 : solution||fixed?1.45:.85,center?"7 2 1 2":e.line_type==="hidden"?"4 3":solution||fixed?"":"3 2",fixed?"given":solution?"constructed":"transfer");
      (solution||fixed?(e.line_type==="hidden"?base:ink):guide).push(item);
    }else if(e.type==="point")guide.push('<circle cx="'+e.at[0]+'" cy="'+e.at[1]+'" r="2.3" fill="'+color+'"/>');
    else if(e.type==="text")guide.push(label(...e.at,e.text));
  }
  const pictorial=model.given.find(v=>v==="iso"||v==="cabinet");
  const pose=stage.map(a=>doc.drawing_workflow?.orientations[a.id]).filter(Boolean).at(-1);
  const display=pose && geometry.strokes[pose]?pose:pictorial;
  const givenIso=display?'<svg x="268" y="208" width="162" height="115" viewBox="0 0 330 200">'+drawing(projectedDrawing(geometry.strokes[display],display),false).replace(/^<svg[^>]*>|<\/svg>$/g,"")+'</svg>'+label(285,201,pose && pose!=="iso"?"模型 · "+names[pose]:"轴测图 · 已知"):"";
  return {count:actions.length,note:active?[active.title,active.description].filter(Boolean).join("。"):"先辨认给定视图、基准和作图方向。",svg:'<svg class="draw" viewBox="0 0 458 355" role="img" aria-label="按投影作图约束播放">'+captions+givenIso+base.join("")+ink.join("")+guide.join("")+'</svg>'};
}

function examples(){
  const rows=data.cases;
  el("intro").textContent="从题设和空间几何逐笔投影。可切换几何参数，对照原题比例模型与变式。";
  el("app").innerHTML=picker("case","教材例题","例题")+'<section id="case-body"></section>';
  el("case").innerHTML=rows.map((r,i)=>opt(i,'例 '+r.id+'　'+r.title)).join("");
  function open(){
    const r=rows[+el("case").value],m=r.model;
    el("case-body").innerHTML='<div class="reading-card"><p class="meta">教材第 '+esc(r.page)+' 页 · 题图 '+esc(r.given)+' · 解图 '+esc(r.solution)+'</p><h2>'+esc(r.title)+'</h2><p>'+esc(r.task)+'</p><p class="source">按教材形体关系比例重建。可变参数采用模型单位，未标尺寸不作为教材尺寸。</p></div><div class="reading-card"><div class="row"><label>目标视图 <select id="target" class="chapter-selector"></select></label><label>'+esc(m.parameter.name)+' <select id="variant" class="chapter-selector"></select></label></div><div id="step-fig"></div>'+controls+'<label>作图进度 <input id="stroke" type="range" min="0" value="0"></label><div class="row"><label><input id="helpers" type="checkbox" checked> 投影辅助线</label><label><input id="hidden" type="checkbox"> 遮挡线</label></div><p id="step-note" class="rule"></p></div><details class="checks"><summary>教材结论与自测</summary><p>'+esc(r.question)+'</p><div id="choices" class="row"></div><p id="feedback" class="score"></p></details>';
    el("target").innerHTML=(r.geometry[0].construction.three?["three",...m.targets.filter(k=>["iso","cabinet"].includes(k))]:[...new Set([...m.targets,...Object.keys(r.geometry[0].construction)])]).map(k=>opt(k,names[k]+(k==="three"||m.targets.includes(k)?"":" · 三视图复核"))).join("");
    el("variant").innerHTML=r.geometry.map((g,i)=>opt(i,(i?"变式":"比例模型")+" · "+g.value)).join("");
    el("choices").innerHTML=r.options.map((o,i)=>'<button class="nav-button" data-i="'+i+'">'+esc(o)+'</button>').join("");
    for(const b of el("choices").children)b.onclick=()=>{el("feedback").textContent=(+b.dataset.i===r.correct?"正确。":"请回到关键投影复核。")+r.answer};
    function reset(){
      const target=el("target").value,geometry=r.geometry[+el("variant").value];
      const axon=["iso","cabinet"].includes(target);
      el("hidden").disabled=!axon;
      function sheet(i){if(!axon)return certifiedSheet(geometry,m,target,i,el("helpers").checked);return constructionSheet(m,geometry,target,i,el("helpers").checked,el("hidden").checked)}
      const maximum=sheet(0).count;el("stroke").max=maximum;
      playback(maximum,()=>{
        const s=sheet(step);el("step-fig").innerHTML=s.svg;el("stroke").value=step;
        let note=axon?(target==="iso"?"正等测按三个轴向等比例取点。":"斜二测在正面取真形，退深沿 45° 轴取一半。"):"主、俯对长，主、左平高，俯、左通过 45° 转折传宽。";
        if(s.active){
          const [kind,path]=s.active,pt=path[0];
          note+=" 本笔起点 ("+pt.map(v=>Number(v.toFixed(2))).join(", ")+")。"+(kind==="visible"?"从本视向可见，画实线。":"从本视向被遮挡，画细虚线。");
        }else note+=" 当前仅显示已知条件。";
        el("step-note").textContent=s.note||note;
      });
    }
    el("helpers").onchange=()=>change(step);el("stroke").oninput=()=>{pause();change(+el("stroke").value)};
    el("target").onchange=()=>{el("hidden").checked=!["iso","cabinet"].includes(el("target").value);reset()};
    el("hidden").onchange=reset;el("variant").onchange=reset;el("target").onchange();
  }
  el("case").onchange=open;connectPicker("case");open();
}
