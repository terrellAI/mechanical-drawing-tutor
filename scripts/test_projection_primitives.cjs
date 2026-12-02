'use strict';
// Executes the real viewer against a Canvas/DOM adapter. Browser pixels and
// native touch remain separate checks; geometry, timing and handlers run here.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict'),os=require('node:os');
const {spawnSync}=require('node:child_process');
const {createHarnessFromHtml}=require('./test_interactive_player.cjs');
const source=fs.readFileSync(path.join(__dirname,'../assets/cad-viewer.js'),'utf8');
const nodes=new Map();let frames=[];const drawn=[];
const ctx={path:[],save(){},restore(){},setTransform(){},clearRect(){drawn.length=0;},beginPath(){this.path=[];},moveTo(x,y){this.path.push([x,y]);},lineTo(x,y){this.path.push([x,y]);},closePath(){},arc(x,y,r){this.path.push([x,y,r]);},fill(){drawn.push({kind:'fill',style:this.fillStyle,path:this.path.map(p=>p.slice())});},stroke(){drawn.push({kind:'stroke',style:this.strokeStyle,path:this.path.map(p=>p.slice())});},fillText(){},strokeText(){},setLineDash(){}};
function node(id){if(nodes.has(id))return nodes.get(id);const classes=new Set();const n={id,style:{},dataset:{},listeners:{},hidden:false,value:'',children:[],classList:{add(k){classes.add(k);},remove(k){classes.delete(k);},contains(k){return classes.has(k);},toggle(k,on){if(on??!classes.has(k))classes.add(k);else classes.delete(k);}},setAttribute(k,v){this[k]=v;},appendChild(c){this.children.push(c);},getBoundingClientRect(){return {left:0,top:0,width:400,height:300};},addEventListener(k,f){this.listeners[k]=f;},setPointerCapture(){}};nodes.set(id,n);return n;}
const canvas=node('canvas');canvas.getContext=kind=>kind==='2d'?ctx:null;
const context=vm.createContext({console,Math,Float32Array,document:{getElementById:node},window:{devicePixelRatio:1,addEventListener(){}},requestAnimationFrame:f=>{frames.push(f);return frames.length;},cancelAnimationFrame(){},ResizeObserver:class{observe(){}}});
vm.runInContext(source+';globalThis.make=createCadViewer;',context);
// The 20-by-20-by-10 viewing box has radius 15, hence an orthographic
// 50-by-37.5 window at 400-by-300 pixels: exactly 8 screen pixels per unit.
const model={version:2,kind:'primitives',unit:'mm',source_mode:'proportional',bounds:[0,0,0,20,20,10],
 points:[{id:'A',at:[0,0,0],role:'object',label:'A'},{id:'a',at:[20,0,0],role:'projection',action_id:'mark'}],
 lines:[{id:'AB',points:[[0,0,0],[20,10,10]],role:'object'}, {id:'ray',points:[[0,0,0],[20,0,0],[20,10,0]],role:'construction',color:'#123456',action_id:'stroke'}],
 faces:[{id:'H',points:[[0,0,0],[20,0,0],[20,10,0],[0,10,0]],role:'construction',color:'#abcdef',opacity:.2}]};
const refs={host:node('host'),canvas,tools:node('tools'),expandedBox:node('expanded'),viewport:node('viewport'),svg:node('svg'),pauseLesson(){},isoBounds:[200,200,100,100]};
const snapshot=JSON.stringify(model),api=context.make(model,refs);
assert.equal(api.available,true,'A point/line/plane viewer must work without a solid mesh or WebGL');
assert.equal(typeof api.setTeachingState,'function','The existing timeline must control 3D teaching primitives');
api.setView('front');api.updateLayout({x:0,y:0,width:400,height:300});api.renderNow();
assert.deepEqual([...api.getState().visiblePrimitiveIds].sort(),['A','AB','H']);
api.setTeachingState({progressByActionId:{stroke:.5,mark:0},auxiliary:true});api.renderNow();
const partial=drawn.find(item=>item.kind==='stroke'&&item.style==='#123456');
assert.ok(partial,'A half-complete projector must be rendered');
const last=partial.path.at(-1);
assert.ok(Math.abs(last[0]-240)<1e-8&&Math.abs(last[1]-190)<1e-8,'Half of 30 world units ends at world (15,0,0), projected to screen (240,190)');
api.setTeachingState({progressByActionId:{stroke:1,mark:1},auxiliary:false});api.renderNow();
assert.deepEqual([...api.getState().visiblePrimitiveIds].sort(),['A','AB'],'The auxiliary switch hides projection planes, rays and teaching projections only');
api.setTeachingState({progressByActionId:{stroke:0,mark:0},auxiliary:true});api.renderNow();
assert.deepEqual([...api.getState().visiblePrimitiveIds].sort(),['A','AB','H'],'Backward seek must remove future 3D projectors');
for(const view of ['top','bottom']){api.setView(view);api.renderNow();assert.ok(drawn.some(item=>item.kind==='fill'&&item.path.length===4),'Zero-thickness faces render from '+view);}
api.setDisplay('wireframe');api.renderNow();assert.ok(!drawn.some(item=>item.kind==='fill'&&item.path.length===4),'Wireframe omits face fills');
api.setDisplay('shaded');api.renderNow();assert.ok(drawn.some(item=>item.kind==='stroke'),'Actual line primitives remain in shaded mode');
api.setProjection('perspective');api.zoomBy(1.25);api.orbit(.2,.1);api.panBy(1,-2);api.renderNow();assert.ok(api.projectPoint([5,5,5]).every(Number.isFinite));
const ev=(x,y,id=1,extra={})=>({pointerId:id,clientX:x,clientY:y,button:0,preventDefault(){},stopPropagation(){},...extra});
api.reset();api.renderNow();const initial=api.getState();canvas.listeners.pointerdown(ev(100,100));canvas.listeners.pointermove(ev(140,120));assert.notEqual(api.getState().yaw,initial.yaw);canvas.listeners.pointerup(ev(140,120));
api.reset();api.renderNow();canvas.listeners.pointerdown(ev(100,100,1));canvas.listeners.pointerdown(ev(200,100,2));canvas.listeners.pointermove(ev(225,125,2));assert.ok(api.getState().zoom>1);assert.ok(api.getState().pan[0]>0&&api.getState().pan[1]<0);canvas.listeners.pointerup(ev(100,100,1));canvas.listeners.pointerup(ev(225,125,2));
api.setExpanded(true);assert.equal(api.getState().expanded,true);api.setExpanded(false);api.reset();assert.equal(api.getState().view,'iso');
assert.equal(JSON.stringify(model),snapshot,'Interaction must not move or thicken teaching geometry');
const single={...model,bounds:[3,4,5,3,4,5],points:[{id:'only',at:[3,4,5],role:'object'}],lines:[],faces:[]};
const one=context.make(single,refs);one.renderNow();assert.ok(one.projectPoint([3,4,5]).every(Number.isFinite),'A single point must fit with finite camera matrices');
assert.ok(Math.abs(one.projectPoint([3,4,5])[0])<1e-10&&Math.abs(one.projectPoint([3,4,5])[1])<1e-10,'The exact single point stays centered');
// Real WebGL call routing: surface annotations must use the mesh's depth
// buffer, including a depth-only solid pass when the display is wireframe.
const glDraws=[],glBuffers=new Map(),glAttributes=new Map();let glProgram=null,glBoundBuffer=null,glDepth=false,glMask=[true,true,true,true],programNumber=0;
const meshGL=new Proxy({
 createShader:()=>({}),getShaderParameter:()=>true,createProgram:()=>({number:++programNumber}),getProgramParameter:()=>true,
 getUniformLocation:(_,name)=>name,getAttribLocation:(_,name)=>name==='aPosition'?0:1,
 createBuffer:()=>({}),bindBuffer:(_,buffer)=>{glBoundBuffer=buffer;},bufferData:(_,data)=>{glBuffers.set(glBoundBuffer,Array.from(data));},
 vertexAttribPointer:location=>{glAttributes.set(location,glBoundBuffer);},useProgram:program=>{glProgram=program;},
 enable:value=>{if(value==='DEPTH_TEST')glDepth=true;},disable:value=>{if(value==='DEPTH_TEST')glDepth=false;},
 colorMask:(...values)=>{glMask=values;},drawArrays:(mode,start,count)=>glDraws.push({program:glProgram.number,mode,count,depth:glDepth,mask:[...glMask],positions:[...(glBuffers.get(glAttributes.get(0))||[])]}),
},{get(target,key){if(key in target)return target[key];if(key===key.toUpperCase())return key;return ()=>{};}});
canvas.getContext=kind=>kind==='webgl'?meshGL:null;
const overlay={...model,points:[{id:'surface-A',at:[10,5,5],role:'projection',action_id:'mark'}],lines:[{id:'surface-ray',points:[[0,0,0],[20,0,0]],role:'construction',action_id:'stroke'}],faces:[]};
const solid={version:1,bounds:[0,0,0,20,20,10],positions:[0,0,0,20,0,0,0,20,10],normals:[0,0,1,0,0,1,0,0,1],edge_positions:[0,0,0,20,0,0],triangle_count:1,source_mode:'proportional',teaching_primitives:overlay};
const solidSnapshot=JSON.stringify(solid),solidViewer=context.make(solid,refs);
assert.equal(typeof solidViewer.setTeachingState,'function','Solid viewers need synchronized teaching overlays');
solidViewer.setTeachingState({progressByActionId:{stroke:.5,mark:1},auxiliary:true});glDraws.length=0;solidViewer.renderNow();
const overlayCalls=glDraws.filter(call=>call.program!==1);
assert.equal(overlayCalls.length,2,'One visible projector and one surface point are drawn after the mesh');
const rayCall=overlayCalls.find(call=>call.mode==='LINES');assert.deepEqual(rayCall.positions,[0,0,0,10,0,0],'The solid overlay preserves real world arc length');
assert.ok(overlayCalls.every(call=>call.depth),'Surface helpers keep depth testing enabled');
assert.deepEqual([...solidViewer.getState().visiblePrimitiveIds].sort(),['surface-A','surface-ray']);
solidViewer.setTeachingState({progressByActionId:{stroke:1,mark:1},auxiliary:false});glDraws.length=0;solidViewer.renderNow();assert.ok(glDraws.every(call=>call.program===1),'Auxiliary off removes only the helpers');
solidViewer.setTeachingState({progressByActionId:{stroke:0,mark:0},auxiliary:true});glDraws.length=0;solidViewer.renderNow();assert.ok(glDraws.every(call=>call.program===1),'Rewinding removes future helpers');
solidViewer.setTeachingState({progressByActionId:{stroke:1,mark:1},auxiliary:true});solidViewer.setDisplay('wireframe');glDraws.length=0;solidViewer.renderNow();
assert.ok(glDraws.some(call=>call.program===1&&call.mode==='TRIANGLES'&&call.mask.every(value=>!value)&&call.depth),'Wireframe keeps a color-free solid depth pass for teaching annotations');
assert.ok(glDraws.filter(call=>call.program!==1).every(call=>call.depth&&call.mask.every(Boolean)),'Visible helpers restore color writes and preserve real occlusion');
assert.equal(JSON.stringify(solid),solidSnapshot,'Overlay rendering does not alter the mesh, STEP identity or teaching coordinates');
// Run the actual exported HTML player with only the browser's Canvas boundary
// adapted. This catches a missing timeline hook even if the viewer API works.
const canvasAdapter=`
    const primitiveTestCanvas=document.getElementById('cad-canvas');
    primitiveTestCanvas.getContext=kind=>kind==='2d'?{save(){},restore(){},setTransform(){},clearRect(){},beginPath(){},moveTo(){},lineTo(){},closePath(){},arc(){},fill(){},stroke(){},fillText(){},strokeText(){},setLineDash(){}}:null;
    Object.defineProperty(window,'mechanicalCadViewer',{get(){return primitiveTestCanvas.viewer;},set(value){primitiveTestCanvas.viewer=value;}});
`;
const temporary=fs.mkdtempSync(path.join(os.tmpdir(),'primitive-player-'));
try{
 const python=process.env.CODEX_PRIMARY_RUNTIME_PYTHON||'python3';
 const exported=spawnSync(python,['-B','-c',
  'import sys;sys.path.insert(0,sys.argv[1]);from test_projection_primitives import primitive_lesson_fixture;from interactive_lesson import write_lesson;write_lesson(primitive_lesson_fixture(),sys.argv[2])',
  __dirname,path.join(temporary,'lesson.html')],{encoding:'utf8'});
 assert.equal(exported.status,0,exported.stderr);
 const raw=fs.readFileSync(path.join(temporary,'lesson.html'),'utf8');
 const initialize=html=>createHarnessFromHtml(html.replace('  "use strict";','  "use strict";'+canvasAdapter));
 const runtime=initialize(raw),viewer=runtime.get('cad-canvas').viewer;
 assert.equal(viewer.available,true,'The template starts the real primitives viewer');
 runtime.api.seek(500);assert.equal(viewer.getState().primitiveProgress.ray,.5,'2D seek reaches the matching 3D half-stroke');
 runtime.api.seek(2300);assert.equal(viewer.getState().primitiveProgress.a,.5,'Mark actions reveal corresponding 3D feet');
 const paper=JSON.stringify(runtime.state().camera);viewer.setView('front');assert.equal(JSON.stringify(runtime.state().camera),paper,'3D controls preserve the 2D paper');
 runtime.api.setAuxiliary(false);assert.deepEqual([...viewer.getState().visiblePrimitiveIds].sort(),['A','AB']);
 assert.ok(runtime.state().visibleElementIds.includes('object-hidden'),'The auxiliary switch preserves 2D hidden object edges');
 runtime.api.setAuxiliary(true);runtime.api.seek(0);assert.equal(viewer.getState().primitiveProgress.ray,0);
 runtime.api.play();runtime.tick(500);assert.equal(viewer.getState().primitiveProgress.ray,.5,'Real playback drives the 3D projector');
 const special=initialize(raw.replaceAll('height-stroke','__proto__'));
 special.api.seek(500);
 assert.equal(special.get('cad-canvas').viewer.getState().primitiveProgress.ray,.5,'Every valid action ID is safe as a progress-map key');
}finally{fs.rmSync(temporary,{recursive:true,force:true});}
console.log('PASS: exact primitives, double-sided faces, world-arc-length reveal, auxiliary filtering, backward seek, camera/gestures, single-point fit, exported 2D/3D synchronization, and solid WebGL overlay depth-pass routing. Canvas/DOM/WebGL-adapter checks only.');
