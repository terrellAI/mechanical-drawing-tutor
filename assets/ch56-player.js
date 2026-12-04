"use strict";
const el=id=>document.getElementById(id);
const unpack=b=>new TextDecoder().decode(pako.ungzip(Uint8Array.from(atob(b),c=>c.charCodeAt(0))));
const data=JSON.parse(unpack(JSON.parse(el("chapter-data").textContent).payload));
const esc=x=>String(x).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const opt=(key,s)=>'<option value="'+esc(key)+'">'+esc(s)+'</option>';
function picker(id,label,unit,filter=""){
  return '<section class="chooser"><div class="course-fields'+(filter?' has-filter':'')+'">'+filter+
    '<label class="case-field"><span class="case-field-label">'+label+'</span><select class="chapter-selector" id="'+id+'"></select></label></div>'+
    '<div class="case-navigation"><button type="button" class="nav-button" id="item-prev">← 上一'+unit+'</button>'+
    '<span class="case-count" aria-live="polite" id="item-count"></span><button type="button" class="nav-button" id="item-next">下一'+unit+' →</button></div></section>';
}
function connectPicker(id){
  const select=el(id),prev=el("item-prev"),next=el("item-next");
  function refresh(){
    const n=select.options.length,i=select.selectedIndex;
    el("item-count").textContent=(i+1)+" / "+n;
    prev.disabled=i<=0;next.disabled=i<0||i>=n-1;
  }
  function move(delta){select.selectedIndex+=delta;select.dispatchEvent(new Event("change"))}
  prev.onclick=()=>move(-1);next.onclick=()=>move(1);
  select.addEventListener("change",refresh);refresh();
}
const controls='<div class="row"><button class="nav-button" id="prev">上一步</button><button class="nav-button" id="play">播放</button><button class="nav-button" id="next">下一步</button><span id="counter" aria-live="polite"></span></div>';
let step=0,timer=0,last=0,paint=()=>{};
function pause(){clearInterval(timer);timer=0;if(el("play"))el("play").textContent="播放"}
function change(i){step=Math.max(0,Math.min(last,i));paint();el("prev").disabled=step===0;el("next").disabled=step===last;el("counter").textContent=(step+1)+" / "+(last+1);if(step===last)pause()}
function playback(max,draw){pause();last=max;paint=draw;el("prev").onclick=()=>{pause();change(step-1)};el("next").onclick=()=>{pause();change(step+1)};el("play").onclick=()=>{if(timer){pause();return}if(step===last)change(0);el("play").textContent="暂停";timer=setInterval(()=>change(step+1),1800)};change(0)}
const names={three:"三视图生成过程",front:"主视图",top:"俯视图",left:"左视图",iso:"正等测",cabinet:"斜二测"};
const colors={visible:"#18212b",hidden:"#636973"};
function drawing(view,showHidden=true,area=null,drawDimensions=""){
  const all=[...view.visible.flat(),...view.hidden.flat(),...(view.points||[])];
  if(!all.length)return "";
  const sx=all.map(p=>p[0]),sy=all.map(p=>p[1]),loX=Math.min(...sx),hiX=Math.max(...sx),loY=Math.min(...sy),hiY=Math.max(...sy);
  const zoom=area?area.scale:Math.min(288/Math.max(1,hiX-loX),168/Math.max(1,hiY-loY));
  const xy=p=>area?[area.x+(p[0]-area.u)*zoom,area.y-(p[1]-area.v)*zoom]:[165+(p[0]-(loX+hiX)/2)*zoom,100-(p[1]-(loY+hiY)/2)*zoom];
  let lines="";
  for(const k of ["hidden","visible"]){if(k==="hidden"&&!showHidden)continue;
    for(const path of view[k]){lines+='<polyline fill="none" stroke="'+colors[k]+'" stroke-linejoin="round" stroke-width="'+(k==="hidden"?1:1.65)+'" '+(k==="hidden"?'stroke-dasharray="5 4"':'')+' points="'+path.map(p=>xy(p).map(x=>x.toFixed(2)).join(",")).join(" ")+'"/>'}}
  for(const p of view.points||[]){if(p[3]&&!showHidden)continue;const [x,y]=xy(p);lines+='<circle cx="'+x+'" cy="'+y+'" r="2.8" fill="'+(p[3]?"white":"#1678b9")+'" stroke="#1678b9"/><text x="'+(x+4)+'" y="'+(y-5)+'" font-size="11" fill="#18212b">'+esc(p[2])+'</text>'}
  return '<svg class="draw" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+(area?'570 290':'330 200')+'" role="img" aria-label="投影几何">'+lines+drawDimensions+'</svg>'
}
function views(row,keys,hidden=true){return '<div class="three">'+keys.map(k=>'<figure>'+drawing(row.views[k],hidden)+'<figcaption>'+names[k]+'</figcaption></figure>').join("")+'</div>'}
/* CONSTRUCTION */
function modeling(){
 const rows=data.stages;
 el("model").innerHTML='<div class="grid"><div class="reading-card"><h2>图 5-46 的三维建模过程</h2><div id="cad-host"><canvas id="canvas" tabindex="0" aria-label="可旋转的当前阶段模型"></canvas><svg id="cad-axis" viewBox="0 0 64 64">'+["x","y","z"].map((k,i)=>'<g fill="'+["#9a4842","#29745b","#3a66a1"][i]+'" stroke="'+["#9a4842","#29745b","#3a66a1"][i]+'"><line id="cad-axis-'+k+'" x1="28" y1="30"/><text id="cad-axis-label-'+k+'" stroke="none">'+k.toUpperCase()+'</text></g>').join("")+'</svg></div><div id="fallback" class="cad-alt" hidden></div><div id="tools" class="tools"><select id="cad-preset" aria-label="视向">'+Object.entries({iso:"等轴测",front:"正面",top:"顶面",left:"左侧",custom:"自定"}).map(([k,v])=>opt(k,v)).join("")+'</select><select id="cad-display" aria-label="显示模式">'+opt("shaded-edges","着色带边")+opt("wireframe","线框")+opt("shaded","着色")+'</select><button id="cad-rotate">旋转</button><button id="cad-pan">平移</button><button id="cad-minus">−</button><button id="cad-plus">＋</button><button id="cad-fit">适合</button><button id="cad-reset">复位</button><button id="cad-expand" hidden></button><select id="cad-projection" hidden>'+opt("orthographic","正交")+'</select></div><small id="cad-status"></small></div><div class="reading-card"><p class="meta">§5-6 · pp.205–208 / §6-4 · p.220</p><h2 id="feature"></h2><code id="cmd"></code><p id="how"></p>'+controls+'<label>跳到 <select id="stage"></select></label><p class="source">世界坐标以毫米计。模型由实体内核重建；命令栏给出在 AutoCAD 中复现本步的操作。</p></div></div><div id="stage-views"></div><details class="checks"><summary>在 AutoCAD 中从实体出图</summary><p>第 5 章用 SOLVIEW 设置主、俯、左三个正交视口，再用 SOLDRAW 生成可见和不可见轮廓，补中心线。第 6 章用同一实体切至西南等轴测，在布局视口中执行 SOLPROF，按需显示 PV、PH 图层。</p><p>二维路线使用对象捕捉和追踪绘制三视图，或在等轴测面使用 ELLIPSE 的等轴测圆选项。这两条二维路线用于画图。</p></details>';
 el("stage").innerHTML=rows.map((s,i)=>opt(i,(i+1)+" · "+s.title)).join("");
 const host=el("cad-host"),viewer=createCadViewer(rows[0].mesh,{host,canvas:el("canvas"),tools:el("tools"),viewport:host.parentNode,expandedBox:host.parentNode,svg:host,pauseLesson:pause});
 el("stage").onchange=()=>{pause();change(+el("stage").value)};
 playback(rows.length-1,()=>{const s=rows[step];el("feature").textContent=s.title;el("cmd").textContent=s.command;el("how").textContent=s.note;el("stage").value=step;if(viewer.available){viewer.setStageMesh(s.mesh)}else{el("fallback").hidden=false;el("fallback").innerHTML=drawing(s.views.iso,false);el("cad-status").textContent="当前浏览器采用该阶段的同源轴测轮廓。"}el("stage-views").innerHTML=views(s,["front","left","top","iso"])})
}
function teaching(){
 el("app").innerHTML='<div class="chapter-tabs"><button class="nav-button" id="tab-r">作图原理</button><button class="nav-button" id="tab-s">第 5 章逐节研究与测试</button><button class="nav-button" id="tab-g">知识图谱</button><button class="nav-button" id="tab-m">AutoCAD 三维建模</button></div><section id="rules"></section><section id="sections" hidden></section><section id="graph" hidden></section><section id="model" hidden></section>';
 const r=el("rules");r.innerHTML=picker("rule","原理","原理")+'<div class="grid"><div id="rule-text" class="reading-card"></div><div id="rule-img"></div></div>';
 el("rule").innerHTML=data.rules.map((v,i)=>opt(i,v[0]+'　'+v[1])).join("");
 function rule(){const [id,title,source,principle,test]=data.rules[+el("rule").value];el("rule-text").innerHTML='<p class="meta">'+esc(source)+'</p><h2>'+esc(title)+'</h2><p>'+esc(principle)+'</p><p class="rule">'+esc(test)+'</p>';const fig=data.ruleFigures[id];el("rule-img").innerHTML='<figure class="reading-card">'+drawing(fig[1],true)+'<figcaption>几何投影 · '+esc(fig[0])+'</figcaption></figure>'}
 el("rule").onchange=rule;connectPicker("rule");rule();
 const nodes=data.graph.nodes;
 function links(ids){return ids.map(k=>esc(nodes[k].label)).join(" → ")}
 el("sections").innerHTML='<label>教材小节 <select class="chapter-selector" id="section-select">'+data.sections.map((s,i)=>opt(i,"§"+s.section+" "+s.title)).join("")+'</select></label><div id="section-body"></div>';
 function selectSection(){const s=data.sections[+el("section-select").value];el("section-body").innerHTML='<div class="reading-card"><p class="meta">'+esc(s.pages)+' 页 · '+esc(s.source)+'</p><h2>'+esc(s.title)+'</h2>'+s.notes.map(n=>'<p>'+esc(n)+'</p>').join("")+'<p class="source">'+links(s.rules)+'</p><p class="score">'+esc(s.test)+'</p></div>'}
 el("section-select").onchange=selectSection;selectSection();
 el("graph").innerHTML='<label>选择规则 <select class="chapter-selector" id="graph-node">'+Object.entries(nodes).map(([k,n])=>opt(k,n.label)).join("")+'</select></label><div id="graph-info"></div>';
 function selectNode(){const k=el("graph-node").value,n=nodes[k],parents=n.requires,children=Object.keys(nodes).filter(x=>nodes[x].requires.includes(k));el("graph-info").innerHTML='<div class="reading-card"><h2>'+esc(n.label)+'</h2><p>'+esc(n.source)+'</p><p>前置规则 · '+(links(parents)||"基础能力")+'</p><p>后续调用 · '+(children.map(x=>esc(nodes[x].label)).join("、")||"直接用于求解或交付")+'</p><p class="source">'+esc(n.implementation)+'</p></div>'}
 el("graph-node").onchange=selectNode;selectNode();
 let built=false;
 function show(which){pause();for(const [key,id] of [["r","rules"],["s","sections"],["g","graph"],["m","model"]]){el(id).hidden=key!==which;el("tab-"+key).setAttribute("aria-pressed",String(key===which))}if(which==="m"&&!built){modeling();built=true}}
 for(const key of ["r","s","g","m"])el("tab-"+key).onclick=()=>show(key);show("r")
}
function catalog(){
 const rows=data.cases;let selected,activeSheet=0;
 el("intro").textContent="从同一空间模型核对三视图、正等测和斜二测。可按叠加、切割和综合型筛选组合体。";
 const filterField='<label class="case-field"><span class="case-field-label">范围</span><select class="chapter-selector" id="filter">'+opt("all","全部轴测图测试 · "+rows.length)+opt("combo","组合体投影 · "+rows.filter(r=>r.family).length)+["叠加型","切割型","综合型"].map(v=>opt(v,v)).join("")+'</select></label>';
 el("app").innerHTML=picker("case","测试案例","案例",filterField)+'<div id="work"></div>';
 function filter(){const f=el("filter").value;el("case").innerHTML=rows.filter(r=>f==="all"||(f==="combo"?r.family:r.family===f)).map(r=>opt(r.id,r.title)).join("");el("case").dispatchEvent(new Event("change"))}
 function open(){selected=rows.find(r=>r.id===el("case").value);activeSheet=0;const r=selected;el("work").innerHTML='<div class="reading-card"><p class="meta">'+esc(r.family||"轴测图测试")+' · '+esc({teaching:"基础教学",regression:"复杂模型",textbook:"教材任务"}[r.origin])+'</p><h2>'+esc(r.title)+'</h2><p>'+esc(r.goal)+'</p>'+(r.family?'<p class="source">构造特征 · '+r.features.map(v=>esc(v[1])).join('、')+'</p>':'')+'<div class="row"><label><input type="checkbox" id="hidden"> 显示遮挡线与点</label></div><div id="axis-views"></div><details class="checks"><summary>对照主、俯、左视图</summary>'+views(r,["front","left","top"],true)+'</details></div><div id="orig"></div>';
 function draw(){el("axis-views").innerHTML=views(r,["iso","cabinet"],el("hidden").checked)}el("hidden").onchange=draw;draw();
 if(r.step_review?.length){const note=document.createElement("p");note.className="source";note.textContent="原始模型与本页轮廓已核对。STEP 回读后重算显隐时有差异，需复核的视图为 "+r.step_review.map(k=>names[k]).join("、")+"。";el("axis-views").after(note)}
 if(r.original){el("orig").innerHTML='<details class="checks" id="orig-details"><summary>打开本题原有的逐步作图、可旋转三维与 STEP</summary><div id="orig-frame"></div></details>';el("orig-details").ontoggle=()=>{if(el("orig-details")?.open&&!el("orig-frame").children.length){const f=document.createElement("iframe");f.title="原始离线课件";f.setAttribute("sandbox","allow-scripts allow-downloads");f.srcdoc=unpack(r.original);el("orig-frame").append(f)}}}
 }
 el("filter").onchange=filter;el("case").onchange=open;connectPicker("case");filter()
}
if(data.type==="teaching")teaching();else if(data.type==="catalog")catalog();else examples();
