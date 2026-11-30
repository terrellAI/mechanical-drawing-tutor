'use strict';
// Pure math and real event-handler checks with a WebGL/DOM adapter.
// This is not a browser layout, GPU shader or native multi-touch test.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const source=fs.readFileSync(path.join(__dirname,'../assets/cad-viewer.js'),'utf8');
const context=vm.createContext({console,Math,Float32Array});
vm.runInContext(source+';globalThis.math=CADMath;globalThis.make=createCadViewer;',context);
const M=context.math,bounds=[0,0,0,100,100,100];
function state(view='iso'){return {yaw:M.presets[view][0],pitch:M.presets[view][1],zoom:1,pan:[0,0],projection:'orthographic'};}
function projected(s,p){const q=M.transform(M.matrices(s,bounds,400,400).mvp,p);return q.map(x=>x/q[3]);}
for(const [view,right,up] of [['front',[60,50,50],[50,50,60]],['left',[50,40,50],[50,50,60]],['top',[60,50,50],[50,60,50]]]){
 const s=state(view),c=projected(s,[50,50,50]);assert.ok(projected(s,right)[0]>c[0],view+' right direction');assert.ok(projected(s,up)[1]>c[1],view+' up direction');
}
let s=state('front'),p0=projected(s,[50,50,50]);s.pan=[10,-10];let p1=projected(s,[50,50,50]);assert.ok(p1[0]>p0[0]&&p1[1]<p0[1],'pan follows finger right/down');
s=state('front');const x1=projected(s,[60,50,50])[0];s.zoom=2;assert.ok(Math.abs(projected(s,[60,50,50])[0]-2*x1)<1e-10,'orthographic zoom');
s.projection='perspective';const front=projected(s,[60,10,50]),back=projected(s,[60,90,50]);assert.ok(front[0]>back[0],'perspective foreshortening');
for(const v of Object.keys(M.presets))assert.ok(M.matrices(state(v),bounds,390,280).mvp.every(Number.isFinite),v+' finite');
for(const sign of [-1,1])for(const yaw of [-2.1,-.3,0,1.7]){
 const near=state();near.yaw=yaw;near.pitch=sign*Math.asin(.9999)-.0001;
 const before=M.matrices(near,bounds,390,280);near.pitch+=.0002;
 const after=M.matrices(near,bounds,390,280);
 assert.ok(M.dot(before.right,after.right)>.999999,'right basis remains continuous near a pole');
 assert.ok(M.dot(before.vertical,after.vertical)>.999999,'up basis remains continuous near a pole');
 assert.ok(Math.max(...before.view.map((x,i)=>Math.abs(x-after.view[i])))<.1,'view matrix does not jump at former up-vector threshold');
}
const nodes=new Map(),glCalls=[];let frames=[];
function node(id){if(nodes.has(id))return nodes.get(id);const classes=new Set();const n={id,style:{},dataset:{},listeners:{},hidden:false,value:'',children:[],classList:{add(k){classes.add(k);},remove(k){classes.delete(k);},contains(k){return classes.has(k);},toggle(k,on){if(on??!classes.has(k))classes.add(k);else classes.delete(k);}},setAttribute(k,v){this[k]=v;},appendChild(c){this.children.push(c);},getBoundingClientRect(){return {left:0,top:0,width:390,height:280};},addEventListener(k,f){this.listeners[k]=f;},setPointerCapture(){}};nodes.set(id,n);return n;}
const gl=new Proxy({getShaderParameter:()=>true,getProgramParameter:()=>true,getAttribLocation:(_,s)=>s==='aPosition'?0:1,getUniformLocation:(_,s)=>s,createShader:()=>({}),createProgram:()=>({}),createBuffer:()=>({}),drawArrays:(...args)=>glCalls.push(args)}, {get(t,k){if(k in t)return t[k];if(k===k.toUpperCase())return k;return ()=>{};}});
const canvas=node('canvas');canvas.getContext=()=>gl;
context.document={getElementById:node};context.window={devicePixelRatio:1,addEventListener(){}};context.requestAnimationFrame=f=>{frames.push(f);return frames.length;};context.ResizeObserver=class{observe(){}};
const model={bounds,positions:[0,0,0,100,0,0,0,100,0],normals:[0,0,1,0,0,1,0,0,1],edge_positions:[0,0,0,100,0,0],triangle_count:1,source_mode:'dimensioned'};
const refs={host:node('host'),canvas,tools:node('tools'),expandedBox:node('expanded'),viewport:node('viewport'),svg:node('svg'),pauseLesson(){},isoBounds:[200,200,100,100]};
const api=context.make(model,refs);api.updateLayout({x:0,y:0,width:400,height:400});api.renderNow();assert.equal(canvas.dataset.rendered,'true');assert.equal(glCalls.length,3,'silhouette, surfaces, edges');
api.setView('front');api.renderNow();const prior=api.projectPoint([50,50,50]);
const ev=(x,y,id=1,extra={})=>({pointerId:id,clientX:x,clientY:y,button:0,preventDefault(){},stopPropagation(){},...extra});
node('cad-pan').listeners.click();canvas.listeners.pointerdown(ev(100,100));canvas.listeners.pointermove(ev(140,130));api.renderNow();const post=api.projectPoint([50,50,50]);assert.ok(post[0]>prior[0]&&post[1]<prior[1],'real pointer pan direction');canvas.listeners.pointerup(ev(140,130));
api.reset();api.renderNow();const initial=api.getState();canvas.listeners.pointerdown(ev(100,100));canvas.listeners.pointermove(ev(140,120));assert.notEqual(api.getState().yaw,initial.yaw,'orbit handler');canvas.listeners.pointerup(ev(140,120));
api.reset();api.renderNow();canvas.listeners.pointerdown(ev(100,100,1));canvas.listeners.pointerdown(ev(200,100,2));canvas.listeners.pointermove(ev(225,125,2));assert.ok(api.getState().zoom>1,'two-finger pinch');assert.ok(api.getState().pan[0]>0&&api.getState().pan[1]<0,'two-finger translation');
api.setProjection('perspective');api.setDisplay('wireframe');api.renderNow();assert.equal(api.getState().projection,'perspective');assert.equal(api.getState().display,'wireframe');
api.setExpanded(true);assert.equal(api.getState().expanded,true);api.setExpanded(false);assert.equal(api.getState().expanded,false);api.reset();assert.equal(api.getState().view,'iso');
canvas.listeners.webglcontextlost({preventDefault(){}});assert.equal(refs.host.hidden,true,'lost context restores static reference');assert.equal(api.getState().renderer,'unavailable');assert.equal(node('cad-fit').disabled,true);
const fallback={...refs,canvas:{getContext:()=>null}};assert.equal(context.make(model,fallback).available,false,'unavailable WebGL has graceful fallback');
// Execute the real template startup/catch and download handler. A missing disable
// in the catch must fail; this does not inspect source strings for the fix.
const template=fs.readFileSync(path.join(__dirname,'../assets/interactive-lesson.html'),'utf8');
const startupStart=template.lastIndexOf('    if (lesson.model3d) {');
const startupEnd=template.indexOf('    window.mechanicalLesson',startupStart);
assert.ok(startupStart>=0&&startupEnd>startupStart,'locate the template startup block to execute');
const startup=template.slice(startupStart,startupEnd);
const disabledIds=['cad-preset','cad-projection','cad-display','cad-rotate','cad-pan','cad-fit','cad-reset','cad-expand','cad-minus','cad-plus'];
async function initializationFailureKeepsDownload(failure){
 nodes.clear();frames=[];
 const errors=[],blobs=[],downloads=[];
 const expected=Buffer.from('ISO-10303-21;\nEND-ISO-10303-21;\n');
 const marker=failure+' failed in regression fixture';
 gl.getShaderParameter=()=>failure!=='shader';gl.getProgramParameter=()=>failure!=='program';
 gl.getShaderInfoLog=()=>marker;gl.getProgramInfoLog=()=>marker;
 node('cad-canvas').getContext=()=>gl;
 node('drawing-viewport').classList.add('has-cad-viewer');
 for(const id of disabledIds)node(id).disabled=false;
 node('cad-download').disabled=false;node('cad-download').hidden=true;
 context.console={...console,error:error=>errors.push(error)};
 context.Blob=Blob;context.atob=value=>Buffer.from(value,'base64').toString('binary');
 context.URL={createObjectURL:blob=>{blobs.push(blob);return 'blob:regression-download';},revokeObjectURL(){}};
 context.setTimeout=()=>1;
 context.document={getElementById:node,body:node('body'),createElement:tag=>{
  assert.equal(tag,'a');return {click(){downloads.push({href:this.href,filename:this.download});},remove(){}};
 }};
 context.lesson={model3d:{...model,step_attachment:{filename:'fallback.step',base64:expected.toString('base64')}},views:{iso:{bounds:[200,200,100,100]}}};
 context.byId=node;context.svg=node('drawing');context.pause=()=>{};context.cadViewer=null;context.window={};
 vm.runInContext(startup,context,{filename:'interactive-lesson-startup.js'});
 assert.equal(errors.length,1,failure+' error is caught once');
 assert.equal(errors[0].message,marker,failure+' really throws from the viewer initialization');
 assert.equal(node('cad-host').hidden,true,failure+' hides the unusable canvas');
 for(const id of disabledIds)assert.equal(node(id).disabled,true,failure+' disables '+id);
 assert.equal(node('drawing-viewport').classList.contains('has-cad-viewer'),false,failure+' restores the static reference');
 assert.equal(node('cad-download').disabled,false,failure+' keeps STEP enabled');
 assert.equal(node('cad-download').hidden,false,failure+' keeps STEP visible');
 node('cad-download').listeners.click();
 assert.equal(downloads.length,1,failure+' leaves the actual STEP handler callable');
 assert.equal(downloads[0].filename,'fallback.step');assert.equal(blobs[0].type,'application/step');
 assert.deepEqual(Buffer.from(await blobs[0].arrayBuffer()),expected,failure+' preserves STEP bytes in the handler');
}
(async()=>{
 await initializationFailureKeepsDownload('shader');
 await initializationFailureKeepsDownload('program');
 console.log('PASS: orthographic direction, perspective, zoom, 7 view matrices, WebGL draw passes, pointer orbit/pan/pinch, display modes, expansion, reset, no-WebGL fallback, and actual shader/program exception handling with STEP preserved.\nThese are JS/DOM/WebGL-adapter checks; real browser/GPU/touch/download verification is separate.');
})().catch(error=>{console.error(error);process.exitCode=1;});
