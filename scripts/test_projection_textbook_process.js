'use strict';
// Runs exported lessons with the real player/viewers and browser-boundary
// adapters. This verifies scheduling/geometry/GL state, not native pixels.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {spawnSync}=require('node:child_process');
const {createHarnessFromHtml}=require('./test_interactive_player.js');

function installCanvasAdapter(){
  const canvas=document.getElementById('cad-canvas');
  const ctx={save(){},restore(){},setTransform(){},clearRect(){},beginPath(){},moveTo(){},lineTo(){},closePath(){},arc(){},fill(){},stroke(){},fillText(){},strokeText(){},setLineDash(){}};
  const draws=[],buffers=new Map(),attributes=new Map(),enabled=new Set();
  let program=null,boundBuffer=null,number=0,color=[0,0,0,1],colorMask=[true,true,true,true],depthMask=true,blend=[];
  const gl=new Proxy({
    createShader:()=>({}),getShaderParameter:()=>true,createProgram:()=>({number:++number}),getProgramParameter:()=>true,
    getUniformLocation:(_,name)=>name,getAttribLocation:(_,name)=>name==='aPosition'?0:1,
    createBuffer:()=>({}),bindBuffer:(_,buffer)=>{boundBuffer=buffer;},bufferData:(_,data)=>{buffers.set(boundBuffer,Array.from(data));},
    vertexAttribPointer:location=>{attributes.set(location,boundBuffer);},useProgram:value=>{program=value;},
    enable:value=>{enabled.add(value);},disable:value=>{enabled.delete(value);},
    colorMask:(...values)=>{colorMask=values;},depthMask:value=>{depthMask=value;},
    blendFunc:(...values)=>{blend=values;},blendFuncSeparate:(...values)=>{blend=values;},
    uniform4f:(_, ...values)=>{color=values;},
    drawArrays:(mode,start,count)=>draws.push({program:program.number,mode,count,depth:enabled.has('DEPTH_TEST'),blend:enabled.has('BLEND'),blendFactors:[...blend],cull:enabled.has('CULL_FACE'),depthMask,color:[...color],colorMask:[...colorMask],positions:[...(buffers.get(attributes.get(0))||[])]}),
  },{get(target,key){if(key in target)return target[key];if(key===key.toUpperCase())return key;return ()=>{};}});
  canvas.draws=draws;canvas.getContext=kind=>kind==='2d'?ctx:kind==='webgl'?gl:null;
  Object.defineProperty(window,'mechanicalCadViewer',{get(){return canvas.viewer;},set(value){canvas.viewer=value;}});
}
const adapter='('+installCanvasAdapter.toString()+')();';
const plain=value=>JSON.parse(JSON.stringify(value));
function closeVector(actual,expected,tolerance=1e-7){
  assert.equal(actual.length,expected.length);
  actual.forEach((value,index)=>assert.ok(Math.abs(value-expected[index])<=tolerance,`${value} != ${expected[index]}`));
}
function rotate(point,motion,angle){
  const a=motion.axis,d=point.map((v,i)=>v-motion.origin[i]);
  const dot=d.reduce((sum,v,i)=>sum+v*a[i],0),cross=[a[1]*d[2]-a[2]*d[1],a[2]*d[0]-a[0]*d[2],a[0]*d[1]-a[1]*d[0]];
  return d.map((v,i)=>motion.origin[i]+v*Math.cos(angle)+cross[i]*Math.sin(angle)+a[i]*dot*(1-Math.cos(angle)));
}
function timings(lesson){
  let start=0;return Object.fromEntries(lesson.timeline.actions.map(action=>{
    const item={start,duration:action.duration_ms,end:start+action.duration_ms+action.hold_ms};start=item.end;return [action.id,item];
  }));
}
const temporary=fs.mkdtempSync(path.join(os.tmpdir(),'textbook-process-'));
try{
  const program=`
import pathlib,sys
sys.path.insert(0,sys.argv[1])
from interactive_lesson import write_lesson
from test_projection_textbook_process import solid_plane_change_fixture,lifecycle_fixture
from projection_textbook_ch3_transform import build_transform_case
from projection_textbook_cases import _spec,build_textbook_lesson
out=pathlib.Path(sys.argv[2])
for key in ('ch3_ex_15','ch3_ex_17','ch3_ex_18','ch3_ex_20','ch3_fig_3_52','ch3_fig_3_57'):
    write_lesson(build_textbook_lesson(_spec(build_transform_case(key)))[0],out/(key+'.html'))
write_lesson(solid_plane_change_fixture(),out/'solid.html')
write_lesson(lifecycle_fixture(),out/'lifecycle.html')
write_lesson(lifecycle_fixture(),out/'exercise.html',mode='exercise')
`;
  const exported=spawnSync(process.env.CODEX_PRIMARY_RUNTIME_PYTHON||'python3',['-B','-c',program,__dirname,temporary],{encoding:'utf8'});
  assert.equal(exported.status,0,exported.stderr);
  const runtime=key=>createHarnessFromHtml(fs.readFileSync(path.join(temporary,key+'.html'),'utf8').replace('  "use strict";','  "use strict";'+adapter));
  // Original outlines retire at the first positive progress, including the
  // incremental playback frame, and return when seeking before that stroke.
  const life=runtime('lifecycle'),times=timings(life.lesson),start=times['result-stroke'].start;
  const visible=()=>life.state().visibleElementIds.includes('front-edge');
  assert.ok(visible());life.api.seek(start);assert.ok(visible(),'Exactly zero stroke progress keeps the source outline');
  life.api.play();life.tick(20);assert.equal(visible(),false,'The first incremental positive-progress frame retires the original outline');
  assert.equal(life.get('source-highlights').querySelector('[data-source-id="front-edge"]'),null,'Retiring a referenced source also removes its current highlight');
  life.api.seek(life.state().durationMs);assert.equal(visible(),false);
  life.api.seek(start-1);assert.ok(visible(),'Backward seek restores the initial body');
  life.api.seek(start+.01);assert.equal(visible(),false);
  const exercise=runtime('exercise');exercise.api.seek(exercise.state().durationMs);
  assert.ok(exercise.state().visibleElementIds.includes('front-edge'),'An undisclosed answer action cannot retire the exercise source');

  let checkedStages=0;
  for(const key of ['ch3_ex_15','ch3_ex_17','ch3_ex_18','ch3_ex_20','ch3_fig_3_52','ch3_fig_3_57']){
    const r=runtime(key),viewer=r.get('cad-canvas').viewer,model=r.lesson.model3d;
    assert.ok(viewer.available);assert.equal(viewer.getState().projectionStageIndex,0);
    if(key==='ch3_ex_15')assert.ok(!r.state().visibleElementIds.includes('initial-H-B'),'Unknown depth stays undisclosed');
    for(let i=0;i<model.projection_stages.length;i++){
      r.api.setProjectionStage(i);viewer.renderNow();const state=viewer.getState();
      assert.equal(state.projectionStageIndex,i,key);assert.equal(r.get('cad-plane-stage').value,String(i));
      assert.deepEqual(plain(state.activeProjectionPlanes),model.projection_stages[i].planes);
      const ids=new Set(state.visiblePrimitiveIds);
      for(const face of model.faces)if(face.plane_name&&!state.activeProjectionPlanes.includes(face.plane_name))assert.ok(!ids.has(face.id));
      for(const line of model.lines){
        if(i>0 && line.role==='construction' && line.projection_stage<i && line.action_id && state.primitiveProgress[line.id]===1){
          assert.ok(ids.has(line.id),'Completed projector survives the change of projection plane');
        }
      }
      checkedStages++;
    }
    const last=model.projection_stages.length-1;r.api.setProjectionStage(last);r.api.setAuxiliary(false);
    const shown=new Set(viewer.getState().visiblePrimitiveIds);
    for(const p of [...model.points,...model.lines,...model.faces]){
      if(p.role!=='object'&&!p.is_result)assert.ok(!shown.has(p.id),'Auxiliary-off must hide all helpers, including rejected branches');
      if(p.is_result&&p.role==='projection'&&viewer.getState().primitiveProgress[p.id]>0&&viewer.getState().activeProjectionPlanes.includes(p.plane_name))assert.ok(shown.has(p.id),'A completed answer stays visible');
    }
    r.api.setAuxiliary(true);r.api.seek(r.state().durationMs);viewer.renderNow();
    const hasInverse=model.projection_events.some(e=>e.action_id.startsWith('draw-inverse-'));
    assert.equal(viewer.getState().projectionStageIndex,hasInverse?0:last);
    assert.equal(r.get('cad-plane-stage').value,String(hasInverse?0:last));
    if(hasInverse){
      const state=viewer.getState();assert.deepEqual(plain(state.activeProjectionPlanes),model.projection_stages[0].planes);
      for(const line of model.lines)if(line.role==='construction'&&line.action_id&&state.primitiveProgress[line.id]===1){
        assert.ok(state.visiblePrimitiveIds.includes(line.id),'Already drawn helpers survive the inverse transfer');
      }
      r.api.setProjectionStage(last);assert.equal(viewer.getState().projectionStageIndex,last,'Revisiting a result restores that forward stage after inverse transfer');
    }
  }

  // The same real transformation must have the same geometry in the exact
  // primitive viewer and as an overlay on the original mesh.
  const solid=runtime('solid'),primitives=runtime('ch3_fig_3_52'),canvas=solid.get('cad-canvas'),viewer=canvas.viewer;
  assert.ok(viewer.available);assert.equal(viewer.getState().renderer,'webgl');
  const model=solid.lesson.model3d,overlay=model.teaching_primitives,stamp=JSON.stringify(model),timing=timings(solid.lesson);
  assert.equal(solid.get('cad-plane-controls').hidden,false);
  assert.equal(solid.get('cad-plane-stage').children.length,overlay.projection_stages.length,'Solid controls read nested stage metadata');
  const face=overlay.faces.find(item=>item.motion),motion=face.motion,phase=timing[face.action_id],object=overlay.points.find(item=>item.role==='object');
  for(const progress of [0,.25,.5,1]){
    const time=phase.start+phase.duration*progress;solid.api.seek(time);primitives.api.seek(time);
    const eased=progress*progress*(3-2*progress),expected=face.points.map(p=>rotate(p,motion,motion.start_angle*(1-eased)));
    const actual=viewer.getPrimitiveGeometry(face.id),reference=primitives.get('cad-canvas').viewer.getPrimitiveGeometry(face.id);
    actual.forEach((p,i)=>{closeVector(p,expected[i]);closeVector(p,reference[i]);});
    closeVector(viewer.getPrimitiveGeometry(object.id)[0],object.at);
  }
  solid.api.seek(phase.start+phase.duration/2);canvas.draws.length=0;viewer.renderNow();
  const labels=solid.get('cad-plane-labels'),label=labels.querySelector('[data-primitive-id="plane-label-V1"]');
  assert.ok(label,'Solid projection planes have a small projected text label');
  assert.equal(label.textContent,'V₁');assert.equal(label.getAttribute('display'),'inline');
  const labelPoint=viewer.getPrimitiveGeometry('plane-label-V1')[0],labelNdc=viewer.projectPoint(labelPoint);
  closeVector([Number(label.getAttribute('x')),Number(label.getAttribute('y'))],[(labelNdc[0]+1)*solid.rect.width/2+5,(1-labelNdc[1])*solid.rect.height/2-5]);
  const changed=viewer.getPrimitiveGeometry(face.id),triangles=[];
  for(let i=1;i<changed.length-1;i++)triangles.push(...changed[0],...changed[i],...changed[i+1]);
  const fills=canvas.draws.filter(call=>call.program===2&&call.mode==='TRIANGLES');
  assert.ok(fills.length,'Transparent projection faces are drawn in the mesh viewport');
  assert.ok(fills.some(call=>call.positions.length===triangles.length&&call.positions.every((p,i)=>Math.abs(p-triangles[i])<1e-4)),'The convex face is triangulated using its current erected world geometry');
  assert.ok(fills.every(call=>call.depth&&call.blend&&!call.depthMask&&!call.cull&&call.color[3]>0&&call.color[3]<1),'Transparent faces are double-sided, test solid depth, and never overwrite it');
  assert.ok(fills.every(call=>JSON.stringify(call.blendFactors)===JSON.stringify(['SRC_ALPHA','ONE_MINUS_SRC_ALPHA','ONE','ONE_MINUS_SRC_ALPHA'])),'Transparent canvas alpha uses the opacity once, matching browser premultiplied compositing');
  for(const corner of face.points){const p=viewer.projectPoint(corner);assert.ok(p.every(Number.isFinite));assert.ok(Math.abs(p[0])<=1&&Math.abs(p[1])<=1,'Fit includes finite projection planes beyond the solid');}
  viewer.setDisplay('wireframe');canvas.draws.length=0;viewer.renderNow();
  assert.ok(!canvas.draws.some(call=>call.program===2&&call.mode==='TRIANGLES'),'Wireframe suppresses transparent fills');
  assert.ok(canvas.draws.some(call=>call.program===1&&call.mode==='TRIANGLES'&&call.depth&&call.colorMask.every(value=>!value)),'Teaching annotations retain the real solid occlusion in wireframe mode');
  assert.ok(canvas.draws.filter(call=>call.program===2).every(call=>call.depth&&call.colorMask.every(Boolean)));
  viewer.setDisplay('shaded-edges');solid.api.setProjectionStage(1);viewer.renderNow();
  assert.equal(viewer.getState().projectionStageIndex,1);assert.equal(solid.get('cad-plane-stage').value,'1');
  assert.deepEqual(plain(viewer.getState().activeProjectionPlanes),overlay.projection_stages[1].planes);
  assert.match(solid.get('cad-caption').textContent,/换面结果/);
  assert.match(solid.get('cad-caption').textContent,/H \/ V1/);
  assert.equal(labels.querySelector('[data-primitive-id="plane-label-V"]').getAttribute('display'),'none');
  solid.api.setAuxiliary(false);canvas.draws.length=0;viewer.renderNow();
  assert.ok(labels.children.every(node=>node.getAttribute('display')==='none'),'Plane text follows the auxiliary switch');
  assert.ok(!canvas.draws.some(call=>call.program===2&&call.mode==='TRIANGLES'),'Auxiliary-off hides helper planes');
  for(const item of [...overlay.points,...overlay.lines])if(item.is_result&&item.plane_name===overlay.projection_stages[1].planes.at(-1)&&viewer.getState().primitiveProgress[item.id]>0)assert.ok(viewer.getState().visiblePrimitiveIds.includes(item.id));
  solid.api.setProjectionStage(0);assert.equal(viewer.getState().projectionStageIndex,0);
  assert.equal(JSON.stringify(model),stamp,'Drawing, controls and motion preserve mesh arrays and source geometry');
  console.log(`PASS: outline retirement/rewind/disclosure; ${checkedStages} stage controls; inverse generation recovery; accepted/rejected branch visibility; exact mesh-overlay motion; transparent face triangulation/depth; combined fit. DOM/Canvas/WebGL-adapter checks.`);
}finally{fs.rmSync(temporary,{recursive:true,force:true});}
