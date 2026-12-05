'use strict';
const path = require('node:path');
const child = require('node:child_process');
if (require.main === module) {
  const py = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
  const args = process.argv.slice(2);
  const command = args.length ? args : ['test-js'];
  const run = child.spawnSync(py, ['-B', path.join(__dirname,'drawing.py'), ...command], {stdio:'inherit'});
  if (run.error) throw run.error;
  process.exitCode = run.status === null ? 1 : run.status;
}

// scripts/test_cad_viewer.js
function drawingTest0(module, require, __filename, __dirname) {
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

}

// scripts/test_interactive_player.js
function drawingTest1(module, require, __filename, __dirname) {
///usr/bin/env node
/*
 * Independent timeline-player checks. Run: node scripts/test_interactive_player.js
 * This executes the exported HTML's real JavaScript, with a small DOM adapter
 * and a controlled animation clock. It does not claim browser/layout coverage.
 * All expected geometry and timestamps below come from this hand-written fixture,
 * not from the production player's geometry or scheduling implementation.
 */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const vm = require('node:vm');
const {spawnSync} = require('node:child_process');

const fixture = {
  version: 1, title: 'Independent stroke fixture', subtitle: 'Known geometry and fixed timing.',
  scene: {version: 1, title: 'Fixture', width: 400, height: 300, elements: [
    {id: 'known', type: 'polyline', layer: 'given', view: 'front', stage: 0, points: [[10, 20], [30, 20]]},
    {id: 'iso', type: 'polyline', layer: 'solution', view: 'iso', stage: 0, points: [[290, 220], [350, 250]]},
    {id: 'aux', type: 'polyline', layer: 'construction', view: 'guide', stage: 1, points: [[40, 40], [140, 40], [140, 140]]},
    {id: 'p', type: 'point', layer: 'construction', view: 'guide', stage: 1, at: [140, 140], radius: 3},
    {id: 'p-label', type: 'text', layer: 'construction', view: 'guide', stage: 1, at: [150, 140], text: 'P'},
    {id: 'circle', type: 'circle', layer: 'solution', view: 'left', stage: 2, center: [200, 80], radius: 20},
    {id: 'hidden', type: 'polyline', layer: 'solution', view: 'left', stage: 2, points: [[180, 120], [240, 120]], line_type: 'hidden'},
    {id: 'axis', type: 'polyline', layer: 'center', view: 'left', stage: 3, points: [[210, 50], [210, 150]], line_type: 'center'},
  ]},
  views: {
    front: {label: '主视', bounds: [0, 0, 150, 150]},
    left: {label: '左视', bounds: [160, 20, 100, 150]},
    iso: {label: '三维', bounds: [270, 200, 100, 80]},
    guide: {label: '投影', bounds: [0, 0, 260, 180]},
  },
  steps: [
    {id: 'given', title: 'Known', description: 'Known only.', stage: 0, disclosure: 'given'},
    {id: 'construction', title: 'Construct', description: 'One bent line.', stage: 1, disclosure: 'construction', focus: 'guide'},
    {id: 'solution', title: 'Answer', description: 'Circle then hidden line.', stage: 2, disclosure: 'solution', focus: 'left'},
    {id: 'center', title: 'Center', description: 'Center line.', stage: 3, disclosure: 'solution', focus: 'left'},
  ],
  timeline: {version: 1, actions: [
    {id: 'draw-aux', stage: 1, kind: 'draw', targets: ['aux'], sources: ['known'], title: 'Draw the bent line', description: 'Travel 100 right, then 100 down.', duration_ms: 1000, hold_ms: 200, disclosure: 'construction'},
    {id: 'mark-p', stage: 1, kind: 'mark', targets: ['p', 'p-label'], sources: ['aux'], title: 'Mark P', description: 'Mark the line endpoint.', duration_ms: 200, hold_ms: 100, disclosure: 'construction'},
    {id: 'observe-p', stage: 2, kind: 'observe', targets: [], sources: ['p'], title: 'Observe P', description: 'Observe without revealing an answer.', duration_ms: 300, hold_ms: 100, disclosure: 'construction'},
    {id: 'draw-circle', stage: 2, kind: 'draw', targets: ['circle'], sources: ['known', 'p'], title: 'Draw circle', description: 'Begin at the right, move clockwise.', duration_ms: 1000, hold_ms: 200, disclosure: 'solution'},
    {id: 'draw-hidden', stage: 2, kind: 'draw', targets: ['hidden'], sources: ['circle'], title: 'Draw hidden', description: 'Retain the dash pattern.', duration_ms: 1000, hold_ms: 100, disclosure: 'solution'},
    {id: 'draw-axis', stage: 3, kind: 'draw', targets: ['axis'], sources: ['circle'], title: 'Draw center', description: 'Retain the center-line pattern.', duration_ms: 400, hold_ms: 100, disclosure: 'solution'},
  ]},
};

// A second, deliberately different problem: front and left are given; top is
// the unknown view. The player must follow data roles, not fixed view names.
const topViewFixture = {
  version: 1, title: '补俯视图', subtitle: '已知主视图和左视图。',
  scene: {version: 1, title: 'Generic view roles', width: 420, height: 320, elements: [
    {id: 'front-known', type: 'polyline', layer: 'given', view: 'front', stage: 0, points: [[30, 30], [100, 30], [100, 90]]},
    {id: 'left-known', type: 'polyline', layer: 'given', view: 'left', stage: 0, points: [[220, 30], [260, 30], [260, 90]]},
    {id: 'iso-reference', type: 'polyline', layer: 'solution', view: 'iso', stage: 0, points: [[250, 220], [280, 250]]},
    {id: 'top-answer', type: 'polyline', layer: 'solution', view: 'top', stage: 1, points: [[30, 190], [110, 190], [110, 260]]},
  ]},
  views: {
    front: {label: '主视', bounds: [0, 0, 140, 130]},
    left: {label: '左视', bounds: [200, 0, 100, 130]},
    top: {label: '俯视', bounds: [0, 160, 150, 120]},
    iso: {label: '三维', bounds: [220, 180, 100, 120]},
  },
  steps: [
    {id: 'given', title: '已知视图', description: '对照主视与左视。', stage: 0, disclosure: 'given'},
    {id: 'top', title: '作俯视图', description: '绘制待补俯视轮廓。', stage: 1, disclosure: 'solution', focus: 'top'},
  ],
  timeline: {version: 1, actions: [
    {id: 'draw-top', stage: 1, kind: 'draw', targets: ['top-answer'], sources: ['front-known', 'left-known'], title: '画俯视轮廓', description: '从已知两视图确定对应位置。', duration_ms: 1500, hold_ms: 200, disclosure: 'solution'},
  ]},
};

function descendants(node) {
  return node.children.flatMap(child => [child, ...descendants(child)]);
}
function matches(node, selector) {
  if (selector.startsWith('#')) return node.id === selector.slice(1);
  const attribute = selector.match(/^([\w-]+)?\[([\w-]+)(?:="([^"]*)")?\]$/);
  if (attribute) return (!attribute[1] || node.tagName === attribute[1]) && node.hasAttribute(attribute[2]) && (attribute[3] === undefined || node.getAttribute(attribute[2]) === attribute[3]);
  if (selector.startsWith('.')) return node.classes.has(selector.slice(1));
  return node.tagName === selector;
}
function makeRuntime(html, reducedMotion = false, width = 390, height = 440) {
  let now = 0, nextFrame = 1;
  const frames = new Map(), byIds = new Map(), allNodes = [];
  const rect = {x: 16, y: 200, left: 16, top: 200, width, height, right: 16 + width, bottom: 200 + height};
  class Element {
    constructor(tag) {
      this.tagName = tag;
      this.nodeName = tag;
      this.attributes = new Map();
      this.children = [];
      this.parentNode = null;
      this.listeners = new Map();
      this.classes = new Set();
      this.style = {};
      this.value = '';
      this.checked = false;
      this.disabled = false;
      this.hidden = false;
      this._text = '';
      this.classList = {
        add: (...names) => names.forEach(name => this.classes.add(name)),
        remove: (...names) => names.forEach(name => this.classes.delete(name)),
        contains: name => this.classes.has(name),
        toggle: (name, force) => { const on = force === undefined ? !this.classes.has(name) : Boolean(force); on ? this.classes.add(name) : this.classes.delete(name); return on; },
      };
      const data = {};
      this.dataset = new Proxy(data, {set: (target, key, value) => { target[key] = String(value); this.attributes.set('data-' + key.replace(/[A-Z]/g, letter => '-' + letter.toLowerCase()), String(value)); return true; }});
      allNodes.push(this);
    }
    get id() { return this.getAttribute('id') || ''; }
    set id(value) { this.setAttribute('id', value); }
    get textContent() { return this._text + this.children.map(child => child.textContent).join(''); }
    set textContent(value) { this._text = String(value); this.replaceChildren(); }
    get firstChild() { return this.children[0] || null; }
    get childNodes() { return this.children; }
    get className() { return [...this.classes].join(' '); }
    set className(value) { this.classes = new Set(String(value).split(/\s+/).filter(Boolean)); }
    setAttribute(name, value) {
      value = String(value);
      this.attributes.set(name, value);
      if (name === 'id') byIds.set(value, this);
      if (name.startsWith('data-')) this.dataset[name.slice(5).replace(/-([a-z])/g, (_, letter) => letter.toUpperCase())] = value;
      if (name === 'class') this.className = value;
    }
    getAttribute(name) { return this.attributes.has(name) ? this.attributes.get(name) : null; }
    hasAttribute(name) { return this.attributes.has(name); }
    removeAttribute(name) { this.attributes.delete(name); }
    appendChild(child) { if (child.parentNode) child.parentNode.removeChild(child); child.parentNode = this; this.children.push(child); return child; }
    append(...nodes) { nodes.forEach(node => this.appendChild(node)); }
    removeChild(child) { const index = this.children.indexOf(child); if (index >= 0) this.children.splice(index, 1); child.parentNode = null; return child; }
    replaceChildren(...nodes) { this.children.forEach(child => { child.parentNode = null; }); this.children = []; nodes.forEach(node => this.appendChild(node)); }
    remove() { if (this.parentNode) this.parentNode.removeChild(this); }
    replaceWith(node) { const owner = this.parentNode; if (!owner) return; const index = owner.children.indexOf(this); owner.children[index] = node; node.parentNode = owner; this.parentNode = null; }
    cloneNode(deep = false) { const result = new Element(this.tagName); for (const [name, value] of this.attributes) result.setAttribute(name, value); result._text = this._text; result.style = {...this.style}; if (deep) this.children.forEach(child => result.appendChild(child.cloneNode(true))); return result; }
    querySelectorAll(selector) { return descendants(this).filter(node => matches(node, selector)); }
    querySelector(selector) { return this.querySelectorAll(selector)[0] || null; }
    addEventListener(name, handler) { if (!this.listeners.has(name)) this.listeners.set(name, []); this.listeners.get(name).push(handler); }
    getBoundingClientRect() { return {...rect}; }
    setPointerCapture() {}
    releasePointerCapture() {}
    focus() {}
  }
  const prefix = html.slice(0, html.indexOf('<script type="application/json"'));
  const unescape = value => value.replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
  function attributes(node, tag) {
    for (const attribute of tag.matchAll(/([a-zA-Z_:][\w:.-]*)\s*=\s*"([^"]*)"/g)) node.setAttribute(attribute[1], unescape(attribute[2]));
  }
  for (const match of prefix.matchAll(/<([a-z][a-z0-9-]*)\b[^>]*\bid="([^"]+)"[^>]*>/g)) {
    const node = new Element(match[1]);
    attributes(node, match[0]);
    if (/\bchecked\b/.test(match[0])) node.checked = true;
  }
  // Preserve the static SVG parent-child relationships as well as the dynamic
  // drawing nodes, so diagnostic exports contain the actual pen/highlight tree.
  const svgMarkup = prefix.match(/<svg\b[^>]*\bid="drawing"[^>]*>[\s\S]*?<\/svg>/);
  assert.ok(svgMarkup, 'Expected the main SVG element');
  const stack = [];
  for (const token of svgMarkup[0].match(/<[^>]+>|[^<]+/g)) {
    if (token.startsWith('<!--')) continue;
    if (token.startsWith('</')) { stack.pop(); continue; }
    if (token.startsWith('<')) {
      const tag = token.match(/^<([\w:-]+)/)[1];
      const id = token.match(/\bid="([^"]+)"/);
      const node = id && byIds.get(id[1]) || new Element(tag);
      attributes(node, token);
      if (stack.length) stack.at(-1).appendChild(node);
      if (!token.endsWith('/>')) stack.push(node);
    } else if (stack.length) stack.at(-1)._text += unescape(token);
  }
  const data = html.match(/<script type="application\/json" id="lesson-data">([\s\S]*?)<\/script>/);
  assert.ok(data, 'Expected an embedded lesson payload');
  const dataNode = new Element('script'); dataNode.id = 'lesson-data'; dataNode.textContent = data[1];
  const document = {
    title: '', hidden: false, visibilityState: 'visible', listeners: new Map(),
    getElementById: id => byIds.get(id) || null,
    createElement: tag => new Element(tag),
    createElementNS: (_, tag) => new Element(tag),
    createDocumentFragment: () => new Element('fragment'),
    querySelector: selector => allNodes.find(node => matches(node, selector)) || null,
    querySelectorAll: selector => allNodes.filter(node => matches(node, selector)),
    addEventListener(name, handler) { if (!this.listeners.has(name)) this.listeners.set(name, []); this.listeners.get(name).push(handler); },
  };
  const requestAnimationFrame = handler => { const id = nextFrame++; frames.set(id, handler); return id; };
  const cancelAnimationFrame = id => frames.delete(id);
  const matchMedia = () => ({matches: reducedMotion, addEventListener() {}, removeEventListener() {}});
  const performance = {now: () => now};
  const window = {addEventListener() {}, requestAnimationFrame, cancelAnimationFrame, matchMedia, performance};
  const context = vm.createContext({document, window, performance, requestAnimationFrame, cancelAnimationFrame, matchMedia,
    ResizeObserver: class { constructor(callback) { this.callback = callback; } observe() {} },
    setTimeout: handler => requestAnimationFrame(handler), clearTimeout: cancelAnimationFrame,
    console,
  });
  const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
  assert.equal(scripts.length, 1, 'Expected one self-contained executable script');
  new vm.Script(scripts[0][1], {filename: 'exported-interactive-lesson.js'}).runInContext(context, {timeout: 5000});
  const api = window.mechanicalLesson;
  const state = () => JSON.parse(JSON.stringify(api.getState()));
  const get = id => { const result = byIds.get(id); assert.ok(result, `Missing control #${id}`); return result; };
  function event(node, type, extra = {}) {
    const handlers = node.listeners.get(type) || [];
    assert.ok(handlers.length, `Missing real ${type} event handler`);
    const value = {target: node, preventDefault() { this.defaultPrevented = true; }, ...extra};
    handlers.forEach(handler => handler(value));
    return value;
  }
  function tick(amount) {
    const finish = now + amount;
    do {
      now = Math.min(finish, now + 10);
      const current = [...frames.values()]; frames.clear();
      current.forEach(handler => handler(now));
    } while (now < finish);
  }
  function click(id) { const node = get(id); assert.equal(node.disabled, false, `#${id} is disabled`); event(node, 'click'); tick(0); }
  function element(id) {
    const root = get('scene-elements');
    const found = descendants(root).find(node => node.getAttribute('data-element-id') === id);
    assert.ok(found, `Missing current scene element ${id}`);
    return found;
  }
  function shape(id) {
    const node = element(id);
    if (['polyline', 'circle', 'path', 'text'].includes(node.tagName)) return node;
    const found = descendants(node).find(child => ['polyline', 'circle', 'path', 'text'].includes(child.tagName) && child.getAttribute('display') !== 'none');
    assert.ok(found, `Missing visible shape for ${id}`);
    return found;
  }
  return {api, state, get, click, event, tick, element, shape, document, byIds, reducedMotion,
    lesson: JSON.parse(data[1]), svg: get('drawing'), rect: {...rect}};
}

function createHarnessFromHtml(html, options = {}) {
  return makeRuntime(html, options.reducedMotion ?? false, options.width ?? 390, options.height ?? 440);
}

function serializeSvgNode(node, overrides = {}) {
  const escaped = value => String(value).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  function render(current, isRoot = false) {
    const attrs = Object.fromEntries(current.attributes);
    if (current.classes.size) attrs.class = [...current.classes].join(' ');
    const css = Object.entries(current.style).map(([name, value]) => name.replace(/[A-Z]/g, letter => '-' + letter.toLowerCase()) + ':' + value).join(';');
    if (css) attrs.style = (attrs.style ? attrs.style + ';' : '') + css;
    if (current.hidden) attrs.display = 'none';
    if (isRoot) Object.assign(attrs, {xmlns: 'http://www.w3.org/2000/svg'}, overrides);
    const attributes = Object.entries(attrs).map(([name, value]) => ` ${name}="${escaped(value)}"`).join('');
    return `<${current.tagName}${attributes}>${escaped(current._text)}${current.children.map(child => render(child)).join('')}</${current.tagName}>`;
  }
  return '<?xml version="1.0" encoding="UTF-8"?>\n' + render(node, true) + '\n';
}

function exportFixtureHtml(lesson, output) {
  const python = process.env.CODEX_PRIMARY_RUNTIME_PYTHON || 'python';
  const exported = spawnSync(python, ['-c',
    'import json,sys; sys.path.insert(0,sys.argv[1]); from interactive_lesson import write_lesson; write_lesson(json.load(sys.stdin),sys.argv[2])',
    __dirname, output], {input: JSON.stringify(lesson), encoding: 'utf8'});
  if (exported.status !== 0) throw new Error('Fixture export failed:\n' + exported.stdout + exported.stderr);
  return fs.readFileSync(output, 'utf8');
}

function runIndependentTests() {
const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'mechanical-player-test-'));
const output = path.join(temporary, 'lesson.html');
let html;
try {
  html = exportFixtureHtml(fixture, output);
} catch (error) {
  fs.rmSync(temporary, {recursive: true, force: true});
  throw error;
}
const near = (a, b, label) => assert.ok(Math.abs(a - b) < 1e-6, `${label}: expected ${b}, got ${a}`);
const ids = runtime => [...runtime.state().visibleElementIds].sort();
const expectIds = (runtime, expected) => assert.deepEqual(ids(runtime), [...expected].sort());
function pen(runtime, x, y) { const node = runtime.get('drawing-pen'); near(Number(node.getAttribute('cx')), x, 'pen x'); near(Number(node.getAttribute('cy')), y, 'pen y'); }
function endPoint(runtime, id, x, y) {
  const value = runtime.shape(id).getAttribute('points');
  assert.ok(value, `Expected actual partial polyline geometry for ${id}`);
  const points = value.trim().split(/\s+/).map(pair => pair.split(',').map(Number));
  near(points.at(-1)[0], x, 'partial endpoint x'); near(points.at(-1)[1], y, 'partial endpoint y');
}
let passed = 0, failed = 0;
function test(name, body) {
  try { body(makeRuntime(html)); passed++; console.log('PASS ' + name); }
  catch (error) { failed++; console.error('FAIL ' + name + '\n' + error.stack); }
}

try {
  test('initial state is paused at t=0 with only permanent known/ISO geometry', r => {
    assert.equal(typeof r.api.seek, 'function', 'Timeline seek API has not been implemented');
    near(r.state().timeMs, 0, 'initial time'); near(r.state().durationMs, 4700, 'total time');
    assert.equal(r.state().playing, false); assert.equal(r.state().auxiliary, true);
    expectIds(r, ['known', 'iso']);
    assert.equal(r.byIds.has('view-tabs'), false, 'View-selection UI must be removed');
    r.tick(5000); near(r.state().timeMs, 0, 'no automatic playback');
  });
  test('bent polyline grows by arc length and its pen follows the real path', r => {
    r.api.seek(250); near(r.state().actionProgress, .25, 'quarter progress');
    pen(r, 90, 40); endPoint(r, 'aux', 90, 40); expectIds(r, ['known', 'iso', 'aux']);
    r.api.seek(750); near(r.state().actionProgress, .75, 'three-quarter progress');
    pen(r, 140, 90); endPoint(r, 'aux', 140, 90);
  });
  test('completed strokes remain unchanged during their deliberate hold', r => {
    r.api.seek(1000); const full = r.shape('aux').getAttribute('points');
    r.api.seek(1100); near(r.state().timeMs, 1100, 'hold time');
    assert.equal(r.state().actionIndex, 0); near(r.state().actionProgress, 1, 'hold progress');
    assert.equal(r.shape('aux').getAttribute('points'), full); endPoint(r, 'aux', 140, 140);
    expectIds(r, ['known', 'iso', 'aux']);
  });
  test('mark reveals its points/labels, while observe only highlights an existing source', r => {
    r.api.seek(1250); expectIds(r, ['known', 'iso', 'aux', 'p', 'p-label']);
    r.api.seek(1600); expectIds(r, ['known', 'iso', 'aux', 'p', 'p-label']);
    assert.equal(r.state().actionIndex, 2);
    const highlights = descendants(r.get('source-highlights'));
    assert.ok(highlights.some(node => ['data-source-id', 'data-element-id'].some(key => node.getAttribute(key) === 'p')), 'Observe must highlight P');
  });
  test('circle pen travels clockwise from the right and actual SVG arc geometry changes', r => {
    r.api.seek(2150); pen(r, 200, 100); const quarter = r.shape('circle').getAttribute('d');
    assert.ok(quarter && /[Aa]/.test(quarter), 'A partial circle must have SVG arc geometry');
    r.api.seek(2400); pen(r, 180, 80); assert.notEqual(r.shape('circle').getAttribute('d'), quarter);
    r.api.seek(2650); pen(r, 200, 60);
  });
  test('partial hidden and center strokes retain their line types without dashoffset', r => {
    r.api.seek(3200); endPoint(r, 'hidden', 186, 120);
    assert.equal(r.shape('hidden').getAttribute('stroke-dasharray'), '6 4');
    assert.equal(r.shape('hidden').getAttribute('stroke-dashoffset'), null);
    r.api.seek(3600); assert.equal(r.shape('hidden').getAttribute('stroke-dasharray'), '6 4');
    r.api.seek(4300); endPoint(r, 'axis', 210, 75);
    assert.equal(r.shape('axis').getAttribute('stroke-dasharray'), '12 4 2 4');
    assert.equal(r.shape('axis').getAttribute('stroke-dashoffset'), null);
  });
  test('real playback, pause/resume and speed controls advance the controlled clock', r => {
    r.click('play-pause'); assert.equal(r.state().playing, true); r.tick(250); near(r.state().timeMs, 250, 'play');
    r.click('play-pause'); r.tick(500); near(r.state().timeMs, 250, 'paused');
    r.click('play-pause'); r.tick(250); near(r.state().timeMs, 500, 'resume');
    r.api.setSpeed(2); r.tick(100); near(r.state().timeMs, 700, 'double speed');
    r.api.setSpeed(.5); r.tick(200); near(r.state().timeMs, 800, 'half speed');
    r.api.pause(); r.api.seek(0);
    r.get('speed-select').value = '4'; r.event(r.get('speed-select'), 'change');
    r.click('play-pause'); r.tick(100); near(r.state().timeMs, 400, 'speed selector');
  });
  test('continuous playback includes hold time before entering the next action', r => {
    r.click('play-pause'); r.tick(1100); near(r.state().timeMs, 1100, 'continuous hold');
    assert.equal(r.state().actionIndex, 0); near(r.state().actionProgress, 1, 'hold progress');
    r.tick(150); near(r.state().timeMs, 1250, 'next mark time');
    expectIds(r, ['known', 'iso', 'aux', 'p', 'p-label']);
  });
  test('continuous playback stops exactly at the complete timeline including the last hold', r => {
    r.click('play-pause'); r.tick(4900);
    near(r.state().timeMs, 4700, 'timeline end'); assert.equal(r.state().playing, false);
    expectIds(r, ['known', 'iso', 'aux', 'p', 'p-label', 'circle', 'hidden', 'axis']);
    r.tick(1000); near(r.state().timeMs, 4700, 'no implicit replay');
  });
  test('next stroke animates to drawing end then pauses; previous returns to stroke starts', r => {
    r.click('step-next'); assert.equal(r.state().playing, true); r.tick(250); near(r.state().timeMs, 250, 'next animates');
    r.tick(1000); near(r.state().timeMs, 1000, 'first stroke stop'); assert.equal(r.state().playing, false);
    r.click('step-next'); near(r.state().timeMs, 1200, 'skip finished hold'); r.tick(250);
    near(r.state().timeMs, 1400, 'mark stop'); assert.equal(r.state().playing, false);
    r.click('step-prev'); near(r.state().timeMs, 1200, 'current action start');
    r.click('step-prev'); near(r.state().timeMs, 0, 'previous action start'); expectIds(r, ['known', 'iso']);
  });
  test('seeking backward restores partial geometry rather than retaining future answers', r => {
    r.api.seek(4700); expectIds(r, ['known', 'iso', 'aux', 'p', 'p-label', 'circle', 'hidden', 'axis']);
    r.api.seek(750); expectIds(r, ['known', 'iso', 'aux']); endPoint(r, 'aux', 140, 90);
    r.api.seek(0); expectIds(r, ['known', 'iso']);
  });
  test('auxiliary toggle leaves object geometry, hidden lines and center lines intact', r => {
    r.api.seek(4700);
    const protectedIds = ['known', 'iso', 'circle', 'hidden', 'axis'];
    const snapshot = () => protectedIds.map(id => [id, ...['display', 'points', 'd', 'stroke-dasharray'].map(key => r.shape(id).getAttribute(key))]);
    const before = snapshot();
    r.get('aux-toggle').checked = false; r.event(r.get('aux-toggle'), 'change');
    expectIds(r, protectedIds); assert.deepEqual(snapshot(), before);
    r.get('aux-toggle').checked = true; r.event(r.get('aux-toggle'), 'change');
    expectIds(r, ['known', 'iso', 'aux', 'p', 'p-label', 'circle', 'hidden', 'axis']);
  });
  test('hiding an active auxiliary stroke also hides its pen and every halo, including a given source', r => {
    r.api.seek(250);
    assert.equal(r.get('drawing-pen').getAttribute('display'), 'inline');
    assert.equal(r.get('pen-halo').getAttribute('display'), 'inline');
    assert.ok(descendants(r.get('source-highlights')).some(node => node.getAttribute('data-source-id') === 'known'));
    r.get('aux-toggle').checked = false; r.event(r.get('aux-toggle'), 'change');
    expectIds(r, ['known', 'iso']); near(r.state().timeMs, 250, 'toggle keeps time');
    assert.equal(r.get('drawing-pen').getAttribute('display'), 'none');
    assert.equal(r.get('pen-halo').getAttribute('display'), 'none');
    assert.equal(r.get('source-highlights').children.length, 0, 'A given source must not keep an auxiliary-action halo visible');
    assert.equal(r.element('known').getAttribute('display'), 'inline');
    r.get('aux-toggle').checked = true; r.event(r.get('aux-toggle'), 'change');
    pen(r, 90, 40); endPoint(r, 'aux', 90, 40); near(r.state().timeMs, 250, 'restore keeps time');
    assert.equal(r.get('drawing-pen').getAttribute('display'), 'inline');
    // A more restrictive disclosure does not change the target's auxiliary
    // layer. Its given source must not leak back as a halo when aux is hidden.
    const stricterDisclosure = JSON.parse(JSON.stringify(fixture));
    stricterDisclosure.timeline.actions[0].disclosure = 'solution';
    const variantHtml = exportFixtureHtml(stricterDisclosure, path.join(temporary, 'aux-solution-disclosure.html'));
    const variant = createHarnessFromHtml(variantHtml);
    variant.api.seek(250);
    variant.get('aux-toggle').checked = false; variant.event(variant.get('aux-toggle'), 'change');
    expectIds(variant, ['known', 'iso']);
    assert.equal(variant.get('drawing-pen').getAttribute('display'), 'none');
    assert.equal(variant.get('source-highlights').children.length, 0,
      'A solution-disclosed action drawing an auxiliary target must also hide its given-source halo');
  });
  test('stage navigation seeks chapter starts without automatic camera changes', r => {
    const camera = r.state().camera;
    r.api.setStage(2); near(r.state().timeMs, 1500, 'stage two start'); assert.deepEqual(r.state().camera, camera);
    r.api.setStep(3); near(r.state().timeMs, 4200, 'step three start'); assert.deepEqual(r.state().camera, camera);
    r.get('step-select').value = '1'; r.event(r.get('step-select'), 'change'); near(r.state().timeMs, 0, 'stage one start');
    assert.deepEqual(r.state().camera, camera);
    r.click('zoom-in'); assert.ok(r.state().camera.width < camera.width);
    r.click('fit-view'); assert.deepEqual(r.state().camera, camera);
  });
  test('progress control scrubs to a known point and complete/from-start controls are exact', r => {
    r.get('timeline-progress').value = '2150'; r.event(r.get('timeline-progress'), 'input');
    near(r.state().timeMs, 2150, 'progress seek'); pen(r, 200, 100); assert.equal(r.state().playing, false);
    r.click('show-complete'); near(r.state().timeMs, 4700, 'complete time'); assert.equal(r.state().playing, false);
    r.click('from-start'); near(r.state().timeMs, 0, 'restart time'); expectIds(r, ['known', 'iso']); assert.equal(r.state().playing, false);
  });
  test('background visibility pauses playback without automatic resume', r => {
    r.click('play-pause'); r.tick(120);
    r.document.hidden = true; r.document.visibilityState = 'hidden'; r.event(r.document, 'visibilitychange');
    assert.equal(r.state().playing, false); r.tick(1000); near(r.state().timeMs, 120, 'background paused');
    r.document.hidden = false; r.document.visibilityState = 'visible'; r.event(r.document, 'visibilitychange');
    assert.equal(r.state().playing, false);
    r.click('play-pause'); r.tick(30); near(r.state().timeMs, 150, 'explicit resume');
  });
  test('reduced-motion preference still starts paused and requires an explicit play action', () => {
    const r = makeRuntime(html, true, 360);
    assert.equal(r.state().playing, false); r.tick(1000); near(r.state().timeMs, 0, 'reduced-motion idle');
    r.click('play-pause'); assert.equal(r.state().playing, true); r.tick(100); near(r.state().timeMs, 100, 'explicit reduced-motion playback');
  });
  test('given front/left and unknown top follow generic roles on the same fixed paper', () => {
    const variantHtml = exportFixtureHtml(topViewFixture, path.join(temporary, 'top-view.html'));
    const r = createHarnessFromHtml(variantHtml);
    const drawing = r.get('drawing'), camera = r.state().camera;
    expectIds(r, ['front-known', 'left-known', 'iso-reference']);
    assert.equal(r.element('top-answer').getAttribute('data-visible'), 'false');
    r.api.seek(500); expectIds(r, ['front-known', 'left-known', 'iso-reference', 'top-answer']);
    endPoint(r, 'top-answer', 80, 190); pen(r, 80, 190);
    assert.deepEqual(r.state().camera, camera); assert.equal(r.get('drawing'), drawing);
    r.api.seek(1700); expectIds(r, ['front-known', 'left-known', 'iso-reference', 'top-answer']);
    endPoint(r, 'top-answer', 110, 260); assert.equal(r.state().playing, false);
    assert.deepEqual(r.state().camera, camera); assert.equal(r.get('drawing'), drawing);
  });
} finally {
  fs.rmSync(temporary, {recursive: true, force: true});
}
console.log(`\n${passed} passed; ${failed} failed. These are JavaScript/DOM-adapter checks, not browser layout or native touch validation.`);
return {passed, failed};
}

function exportFrames(htmlPath, outputDirectory, times, options = {}) {
  const html = fs.readFileSync(htmlPath, 'utf8');
  const runtime = createHarnessFromHtml(html, options);
  assert.equal(typeof runtime.api.seek, 'function', 'The specified HTML has no timeline seek API');
  fs.mkdirSync(outputDirectory, {recursive: true});
  const width = runtime.lesson.scene.width, height = runtime.lesson.scene.height;
  const frames = [];
  times.forEach((time, index) => {
    assert.ok(Number.isFinite(time) && time >= 0, 'Frame times must be nonnegative milliseconds');
    runtime.api.seek(time);
    const file = path.join(outputDirectory, `frame-${String(index).padStart(3, '0')}-${String(Math.round(time)).padStart(8, '0')}ms.svg`);
    // Use the original paper coordinates for a readable geometry snapshot. This
    // is an SVG export, not a simulation of CSS layout or a browser screenshot.
    fs.writeFileSync(file, serializeSvgNode(runtime.svg, {width, height, viewBox: `0 0 ${width} ${height}`}));
    frames.push({requestedTimeMs: time, file, state: runtime.state()});
  });
  const report = {method: 'Real HTML script / controlled DOM adapter / original-paper SVG snapshots; not browser rendering', htmlPath, paper: {width, height}, frames};
  fs.writeFileSync(path.join(outputDirectory, 'frames.json'), JSON.stringify(report, null, 2) + '\n');
  return report;
}

module.exports = {createHarnessFromHtml, serializeSvgNode, exportFrames, runIndependentTests};
if (require.main === module) {
  try {
    const args = process.argv.slice(2);
    if (args.includes('--html')) {
      const value = option => { const index = args.indexOf(option); return index < 0 ? undefined : args[index + 1]; };
      assert.ok(value('--frames-dir'), '--frames-dir is required with --html');
      const times = (value('--times') || '0,500,1000').split(',').map(Number);
      const report = exportFrames(value('--html'), value('--frames-dir'), times);
      console.log(JSON.stringify({method: report.method, frames: report.frames.map(frame => ({file: frame.file, timeMs: frame.state.timeMs, actionIndex: frame.state.actionIndex}))}, null, 2));
    } else {
      process.exitCode = runIndependentTests().failed ? 1 : 0;
    }
  } catch (error) {
    console.error(error.stack);
    process.exitCode = 1;
  }
}

}

// scripts/test_projection_contract_player.js
function drawingTest2(module, require, __filename, __dirname) {
///usr/bin/env node
'use strict';
// Real exported player / controlled DOM and clock. No browser, GPU or native
// touch claims. Default checks all 124 installed lessons; --fixtures-only is
// useful while rebuilding the three complete built-in course files.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const zlib = require('node:zlib');
const {spawnSync} = require('node:child_process');
const {createHarnessFromHtml} = require('./test_interactive_player.js');

function embedded(html, identifier) {
  const pattern = new RegExp('<script\\b(?=[^>]*\\bid="' + identifier + '")[^>]*>([\\s\\S]*?)<\\/script>', 'g');
  const blocks = [...html.matchAll(pattern)];
  assert.equal(blocks.length, 1, 'Exactly one ' + identifier + ' block must exist');
  return JSON.parse(blocks[0][1]);
}

function near(actual, expected, label) {
  assert.ok(Number.isFinite(actual) && Math.abs(actual - expected) < 1e-5,
    `${label}: expected ${expected}, got ${actual}`);
}

function auditLesson(html, label) {
  const lesson = embedded(html, 'lesson-data');
  const contract = lesson.projection_contract;
  assert.ok(contract && contract.version === 1, label + ': missing construction contract');
  const report = {lessons: 1, transfers: 0, sampledTransfers: 0, coincidences: 0, directions: []};
  if (contract.kind === 'geometric') return report;
  assert.equal(contract.kind, 'orthographic', label + ': unsupported contract kind');
  const elements = new Map(lesson.scene.elements.map(element => [element.id, element]));
  const owners = new Map();
  let elapsed = 0;
  lesson.timeline.actions.forEach((action, index) => {
    const record = {action, index, start: elapsed, end: elapsed + action.duration_ms + action.hold_ms};
    for (const target of action.targets) {
      assert.ok(!owners.has(target), label + ': duplicate target owner');
      owners.set(target, record);
    }
    elapsed = record.end;
  });
  const owner = id => { assert.ok(owners.has(id), label + ': missing action for ' + id); return owners.get(id); };
  const routed = contract.points.filter(record => record.method === 'transfer' && record.turn);
  const selected = new Map();
  for (const record of routed) {
    report.transfers++;
    const incoming = owner(record.legs[1]), turn = owner(record.turn), outgoing = owner(record.legs[2]);
    const target = owner(record.target), height = owner(record.legs[0]);
    assert.ok(incoming.end <= turn.start && turn.end <= outgoing.start && outgoing.end <= target.start,
      label + ': incoming, turn, outgoing and target must complete in that order');
    assert.ok(height.end <= outgoing.start, label + ': the second coordinate must exist before intersection');
    assert.equal(turn.action.kind, 'mark', label + ': the turn must be a separately marked point');
    if (owners.has(record.miter)) {
      assert.ok(owner(record.miter).end <= incoming.start, label + ': baseline must be drawn before use');
    }
    for (const id of record.legs) {
      const element = elements.get(id);
      assert.ok(element, label + ': missing coordinate leg');
      assert.equal(owner(id).action.kind, element.type === 'point' ? 'mark' : 'draw');
    }
    if (!selected.has(record.direction)) selected.set(record.direction, record);
    if (record.legs.some(id => elements.get(id).type === 'point')) selected.set('coincidence', record);
  }
  report.directions = [...new Set(routed.map(record => record.direction))];
  if (!selected.size) return report;

  // This suite checks the paper player. Supply the browser boundary's explicit
  // no-canvas capability so the real viewer takes its documented static fallback.
  // The embedded lesson payload and all player scheduling/drawing code stay intact.
  const runtime = createHarnessFromHtml(html.replace('  "use strict";',
    '  "use strict";document.getElementById("cad-canvas").getContext = () => null;'));
  const visible = id => runtime.state().visibleElementIds.includes(id);
  const seekInside = (id, fraction = .5) => {
    const record = owner(id);
    const span = record.action.duration_ms || record.action.hold_ms;
    runtime.api.seek(record.start + span * fraction);
    assert.equal(runtime.state().actionIndex, record.index, label + ': seek selected the wrong action');
    return record;
  };
  function expectPen(id, fraction) {
    const element = elements.get(id);
    seekInside(id, fraction);
    assert.ok(visible(id), label + ': active transfer geometry is missing');
    const pen = runtime.get('drawing-pen');
    if (element.type === 'point') {
      assert.equal(pen.getAttribute('display'), 'none', label + ': coincidence must be marked, not drawn');
      const shape = runtime.shape(id);
      near(Number(shape.getAttribute('cx')), element.at[0], 'coincidence x');
      near(Number(shape.getAttribute('cy')), element.at[1], 'coincidence y');
      report.coincidences++;
      return;
    }
    assert.equal(element.points.length, 2, label + ': transfer needs one straight finite segment');
    assert.equal(pen.getAttribute('display'), 'inline', label + ': active transfer pen is missing');
    const [a, b] = element.points;
    const expected = a.map((value, axis) => value + fraction * (b[axis] - value));
    near(Number(pen.getAttribute('cx')), expected[0], 'pen x');
    near(Number(pen.getAttribute('cy')), expected[1], 'pen y');
    const points = runtime.shape(id).getAttribute('points').trim().split(/\s+/).map(pair => pair.split(',').map(Number));
    near(points.at(-1)[0], expected[0], 'actual SVG endpoint x');
    near(points.at(-1)[1], expected[1], 'actual SVG endpoint y');
  }
  for (const record of new Set(selected.values())) {
    report.sampledTransfers++;
    for (const fraction of [.25, .75]) {
      expectPen(record.legs[1], fraction);
      assert.ok(visible(record.miter), label + ': incoming transfer has no visible 45-degree baseline');
      assert.ok(!visible(record.turn) && !visible(record.legs[2]) && !visible(record.target),
        label + ': future turn or answer appeared during the incoming stroke');
    }
    seekInside(record.turn);
    assert.ok(visible(record.legs[1]) && visible(record.turn) && !visible(record.legs[2]),
      label + ': turn frame must retain incoming stroke and await outgoing stroke');
    for (const fraction of [.25, .75]) {
      expectPen(record.legs[2], fraction);
      assert.ok(visible(record.turn) && !visible(record.target), label + ': outgoing stroke must start at the existing turn');
    }
    seekInside(record.target);
    assert.ok(visible(record.target) && visible(record.legs[2]), label + ': located point did not follow its construction');
    for (const id of record.legs.filter(id => elements.get(id).type === 'point')) expectPen(id, .5);

    // The real UI handler must change visibility without changing the timeline
    // or exposing the pen/highlights of a hidden auxiliary construction.
    const active = record.legs.find(id => elements.get(id).type === 'polyline') || record.legs[0];
    seekInside(active);
    const before = runtime.state();
    runtime.get('aux-toggle').checked = false;
    runtime.event(runtime.get('aux-toggle'), 'change');
    const hidden = runtime.state();
    for (const key of ['timeMs', 'actionIndex', 'actionProgress', 'playing', 'camera']) {
      assert.deepEqual(hidden[key], before[key], label + ': auxiliary toggle changed ' + key);
    }
    for (const id of [...record.legs, record.turn, record.miter]) {
      assert.ok(!visible(id), label + ': hidden auxiliary remained visible');
    }
    assert.equal(runtime.get('drawing-pen').getAttribute('display'), 'none');
    assert.equal(runtime.get('source-highlights').children.length, 0);
    runtime.get('aux-toggle').checked = true;
    runtime.event(runtime.get('aux-toggle'), 'change');
    assert.deepEqual(runtime.state().visibleElementIds, before.visibleElementIds,
      label + ': restoring auxiliary lines changed the drawing state');
    runtime.api.seek(0);
    assert.ok(!visible(record.turn) && !visible(record.target), label + ': rewind left computed points on the paper');
  }
  return report;
}

function fixtureDocuments(directory) {
  const program = `
import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from test_projection_constraints import specimen
from projection_constraints import constrain_projection_lesson
from interactive_lesson import write_lesson
root=Path(sys.argv[2])
for target in ('left','top'):
    lesson,origins=specimen(target,shift=(37,-23),scale=.8)
    constrain_projection_lesson(lesson,origins,.8,given_views=[v for v in origins if v!=target])
    write_lesson(lesson,root/(target+'.html'))
lesson,origins=specimen()
first={'front':[680,170],'top':[680,580],'left':[680,170]}
for element in lesson['scene']['elements']:element['points'][0]=first[element['view']]
constrain_projection_lesson(lesson,origins,1,given_views=['front','top'])
write_lesson(lesson,root/'coincidence.html')
`;
  const result = spawnSync(process.env.CODEX_PRIMARY_RUNTIME_PYTHON || 'python3',
    ['-B', '-S', '-c', program, __dirname, directory], {encoding: 'utf8', timeout: 60000});
  assert.equal(result.status, 0, 'Contract fixture export failed:\n' + result.stdout + result.stderr);
  return ['left', 'top', 'coincidence'].map(name => ({name, html: fs.readFileSync(path.join(directory, name + '.html'), 'utf8')}));
}

function addTotals(total, report) {
  for (const key of ['lessons', 'transfers', 'sampledTransfers', 'coincidences']) total[key] += report[key];
  for (const direction of report.directions) total.directions.add(direction);
}

function run() {
  const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'projection-contract-player-'));
  const fixtures = {lessons: 0, transfers: 0, sampledTransfers: 0, coincidences: 0, directions: new Set()};
  try {
    for (const document of fixtureDocuments(temporary)) addTotals(fixtures, auditLesson(document.html, document.name));
  } finally {
    fs.rmSync(temporary, {recursive: true, force: true});
  }
  assert.ok(fixtures.directions.has('top-to-left') && fixtures.directions.has('left-to-top'));
  assert.ok(fixtures.coincidences > 0, 'The independent zero-distance fixture was not exercised');
  console.log('PASS: forward/reverse transfer, finite turn, real pen/SVG geometry, coincidence, auxiliary toggle and rewind fixtures');
  if (process.argv.includes('--fixtures-only')) return;

  const builtin = {lessons: 0, transfers: 0, sampledTransfers: 0, coincidences: 0, directions: new Set()};
  const entries = [['projection_teaching_ch3_ch4.html', 36], ['projection_test_cases_20.html', 20],
    ['projection_textbook_cases_ch3_ch4.html', 68]];
  for (const [filename, count] of entries) {
    const course = embedded(fs.readFileSync(path.join(__dirname, '../assets/builtin', filename), 'utf8'), 'course-data');
    assert.equal(course.packaging.construction_contract_version, 1, filename + ': required contract marker is missing');
    assert.equal(course.cases.length, count);
    for (const item of course.cases) {
      assert.ok(item.document, filename + ': every case must be embedded in its complete course');
      const bytes = item.document_encoding === 'gzip-base64'
        ? zlib.gunzipSync(Buffer.from(item.document, 'base64')) : Buffer.from(item.document, 'utf8');
      if (item.document_encoding) {
        assert.equal(bytes.length, item.document_bytes);
        assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'), item.document_sha256);
      }
      addTotals(builtin, auditLesson(bytes.toString('utf8'), item.id));
    }
    console.log('PASS: ' + filename + ' — ' + count + ' complete embedded lessons');
  }
  assert.equal(builtin.lessons, 124);
  assert.ok(builtin.directions.has('top-to-left') && builtin.directions.has('left-to-top'));
  console.log(JSON.stringify({...builtin, directions: [...builtin.directions],
    method: 'Real embedded JavaScript with DOM/clock adapters; not browser pixels, GPU or native touch'}, null, 2));
}

if (require.main === module) {
  try { run(); } catch (error) { console.error(error.stack || String(error)); process.exitCode = 1; }
}
module.exports = {auditLesson};

}

// scripts/test_projection_course_compression.js
function drawingTest3(module, require, __filename, __dirname) {
///usr/bin/env node
/* Real Chromium file:// coverage of lossless, lazy course HTML decompression.
 * Uses independent player stubs; geometry acceptance is a separate test.
 * Optional: PROJECTION_CHROMIUM, PROJECTION_COURSE_COMPRESSION_OUT.
 */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const zlib = require('node:zlib');
const crypto = require('node:crypto');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');

const assets = path.join(__dirname, '..', 'assets');
const template = fs.readFileSync(path.join(assets, 'projection-course.html'), 'utf8');
const vendor = fs.readFileSync(path.join(assets, 'vendor', 'pako_inflate.min.js'), 'utf8');
function readLicense() {
  const nativePath = path.join(assets, 'vendor', 'pako.LICENSE');
  if (fs.existsSync(nativePath)) return fs.readFileSync(nativePath, 'utf8');
  const bundle = JSON.parse(fs.readFileSync(path.join(assets, 'portable-resources.json'), 'utf8'));
  assert.equal(bundle.schema_version, 1, 'Known portable resource schema');
  const resource = bundle.resources['assets/vendor/pako.LICENSE'];
  assert.ok(resource, 'The portable package preserves the pako license');
  assert.equal(resource.encoding, 'base64', 'The license uses lossless base64 storage');
  assert.ok(Number.isInteger(resource.bytes) && resource.bytes > 0 && resource.bytes < 10000000, 'Bounded license size');
  assert.equal(typeof resource.data, 'string');
  assert.ok(resource.data.length <= 4 * Math.ceil(resource.bytes / 3), 'Bounded license base64 size');
  const bytes = Buffer.from(resource.data, 'base64');
  assert.equal(bytes.toString('base64'), resource.data, 'Canonical license base64');
  assert.equal(bytes.length, resource.bytes, 'Exact original license size');
  assert.equal(crypto.createHash('sha256').update(bytes).digest('hex'), resource.sha256, 'Exact original license SHA-256');
  return new TextDecoder('utf-8', {fatal:true}).decode(bytes);
}
const license = readLicense();
const marker = '/*__GZIP_INFLATE_JS__*/';
assert.equal(template.split(marker).length, 2, 'Exactly one fallback marker');
assert.equal(template.split('__COURSE_DATA__').length, 2, 'Exactly one course marker');
const safeJSON = value => JSON.stringify(value).replaceAll('<', '\\u003c').replaceAll('>', '\\u003e').replaceAll('&', '\\u0026');

function lesson(id, large = false) {
  const caption = '中文换面 · 完整还原 & <script> 字面文本 🌐';
  return '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">' +
    '<style>body{font:16px sans-serif;margin:16px;overflow-wrap:anywhere}</style><p>点、线、面 · &lt;/script&gt;</p>' +
    (large ? '<!--' + '逐笔投影与三维模型保持原样。\n'.repeat(6000) + '-->' : '') +
    '<script>window.fixture=' + safeJSON({id, caption}) + ';window.mechanicalLesson={getState:()=>({timeMs:0,id:' + JSON.stringify(id) + '})};</script>';
}
function caseRecord(id, document, compressed = true) {
  const record = {id, title:'投影课件 '+id, section:'3-6', source_pages:[101],
    goal:'无损恢复案例HTML。', explanation:['按需解压后使用同一逐笔播放器。'], pitfall:'数据损坏时停止载入。', checks:[]};
  if (!compressed) return {...record, document};
  const bytes = Buffer.from(document, 'utf8');
  return {...record, document:zlib.gzipSync(bytes, {level:9,mtime:0}).toString('base64'),
    document_encoding:'gzip-base64', document_bytes:bytes.length,
    document_sha256:crypto.createHash('sha256').update(bytes).digest('hex')};
}
function writeCourse(file, cases, includeFallback) {
  const code = includeFallback ? '/*\n'+license.replaceAll('*/','* /')+'*/\n'+vendor : '';
  const data = {edition:'teaching', title:'无损课件加载测试', source:{title:'独立行为夹具'}, cases};
  fs.writeFileSync(file, template.replace(marker, code).replace('__COURSE_DATA__',safeJSON(data)));
}
async function loaded(page, id) {
  await page.waitForFunction(expected => window.projectionCourse &&
    !projectionCourse.getState().loading && projectionCourse.getState().caseId===expected &&
    document.getElementById('loading-state').hidden, id, {timeout:15000});
}
async function checkDocument(page, id, original) {
  await loaded(page, id);
  assert.equal(await page.locator('#lesson-frame').getAttribute('srcdoc'), original, 'Exact original HTML string');
  const child = page.frames().find(frame=>frame.parentFrame()===page.mainFrame());
  assert.ok(child, 'A child lesson exists');
  assert.equal(await child.evaluate(()=>window.fixture.id), id);
  assert.equal(await child.evaluate(()=>window.fixture.caption), '中文换面 · 完整还原 & <script> 字面文本 🌐');
  assert.equal((await page.evaluate(()=>projectionCourse.getState())).loading,false);
}
async function expectDecodeError(page) {
  await page.waitForFunction(() => window.projectionCourse && !projectionCourse.getState().loading &&
    document.getElementById('loading-state').classList.contains('is-error'), null, {timeout:15000});
  assert.match(await page.locator('#loading-text').innerText(), /压缩数据|完整性校验/);
  assert.equal(await page.locator('#case-reload').isVisible(), true);
  assert.equal(await page.locator('#lesson-frame').getAttribute('srcdoc'),null,'Rejected data is never executed');
}
async function noOverflow(page) {
  const result=await page.evaluate(()=>({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth}));
  assert.ok(result.scroll<=result.width+1,JSON.stringify(result));
  return result;
}

(async()=>{
  const temporary=fs.mkdtempSync(path.join(os.tmpdir(),'course-compression-'));
  const output=process.env.PROJECTION_COURSE_COMPRESSION_OUT;
  if(output)fs.mkdirSync(output,{recursive:true});
  const originals={legacy:lesson('legacy'),first:lesson('first',true),second:lesson('second')};
  const records=[caseRecord('legacy',originals.legacy,false),caseRecord('first',originals.first),caseRecord('second',originals.second)];
  writeCourse(path.join(temporary,'native.html'),records,false);
  writeCourse(path.join(temporary,'fallback.html'),records,true);
  const originalRecord=records[1];
  const crc=Buffer.from(originalRecord.document,'base64'); crc[crc.length-8]^=1;
  const forgedLength=Buffer.from(originalRecord.document,'base64'); forgedLength.writeUInt32LE(100,forgedLength.length-4);
  const negatives={
    base64:{document:'invalid%base64'},
    canonicalBase64:{document:'YR=='},
    header:{document:Buffer.alloc(18).toString('base64')},
    crc:{document:crc.toString('base64')},
    length:{document_bytes:originalRecord.document_bytes+1},
    expandedOverflow:{document:forgedLength.toString('base64'),document_bytes:100},
    upperBound:{document_bytes:10000000},
    hash:{document_sha256:'0'.repeat(64)},
    encoding:{document_encoding:'unknown-codec'},
  };
  for(const [name,override] of Object.entries(negatives))
    writeCourse(path.join(temporary,'bad-'+name+'.html'),[{...originalRecord,...override}],true);
  const executablePath=process.env.PROJECTION_CHROMIUM||'/tmp/chromium';
  const browser=await chromium.launch({executablePath,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
  const report={scope:'Course compressed-document loader; independent lesson stubs, not geometry tests.',
    viewports:[],negativeCases:[],nativeDecodeCalls:0,racePassed:false,pageErrors:[],externalRequests:[],consoleErrors:[]};
  const observe=page=>{
    page.on('pageerror',error=>report.pageErrors.push(error.message));
    page.on('console',msg=>{if(msg.type()==='error')report.consoleErrors.push(msg.text());});
    page.on('request',request=>{if(/^https?:/.test(request.url()))report.externalRequests.push(request.url());});
  };
  try {
    for(const mode of ['native','fallback'])for(const width of [390,1280]) {
      const context=await browser.newContext({viewport:{width,height:900},isMobile:width<500,hasTouch:width<500});
      await context.addInitScript(selected=>{
        window.__nativeDecodeCalls=0; window.__nextDecodeDelay=0;
        if(selected==='fallback') Object.defineProperty(window,'DecompressionStream',{value:undefined,configurable:true});
        else {
          const Native=window.DecompressionStream;
          Object.defineProperty(window,'DecompressionStream',{configurable:true,value:function(format){
            ++window.__nativeDecodeCalls;
            const decoder=new Native(format), delay=window.__nextDecodeDelay;
            window.__nextDecodeDelay=0;
            if(!delay)return decoder;
            let first=true;
            return {writable:decoder.writable,readable:decoder.readable.pipeThrough(new TransformStream({
              async transform(chunk,controller){if(first){first=false;await new Promise(resolve=>setTimeout(resolve,delay));}controller.enqueue(chunk);}
            }))};
          }});
        }
      },mode);
      const page=await context.newPage(); observe(page);
      await page.goto(pathToFileURL(path.join(temporary,mode+'.html')).href);
      await checkDocument(page,'legacy',originals.legacy);
      assert.equal(await page.evaluate(()=>typeof window.pako),mode==='native'?'undefined':'object');
      assert.equal(await page.evaluate(()=>typeof crypto.subtle?.digest),'function','file:// integrity hashing is available in this test browser');
      const timings=[];
      for(const id of ['first','second','first']) {
        const started=performance.now();
        await page.locator('#case-select').selectOption(id);
        await checkDocument(page,id,originals[id]);
        timings.push({id,ms:Math.round((performance.now()-started)*10)/10});
      }
      const layout=await noOverflow(page);
      if(mode==='native') {
        await page.evaluate(()=>{window.__nextDecodeDelay=250;projectionCourse.selectCase('first');projectionCourse.selectCase('second');});
        await checkDocument(page,'second',originals.second);
        await page.waitForTimeout(350);
        await checkDocument(page,'second',originals.second);
        report.racePassed=true;
        report.nativeDecodeCalls+=await page.evaluate(()=>window.__nativeDecodeCalls);
      }
      if(output)await page.screenshot({path:path.join(output,mode+'-'+width+'.png')});
      report.viewports.push({mode,width,layout,timings,exactHtml:true});
      await context.close();
    }
    for(const mode of ['native','fallback']) {
      const context=await browser.newContext();
      if(mode==='fallback')await context.addInitScript(()=>Object.defineProperty(window,'DecompressionStream',{value:undefined,configurable:true}));
      const page=await context.newPage(); observe(page);
      for(const name of Object.keys(negatives)) {
        await page.goto(pathToFileURL(path.join(temporary,'bad-'+name+'.html')).href);
        await expectDecodeError(page);
        report.negativeCases.push({mode,name,rejected:true});
      }
      await context.close();
    }
    // The embedded fallback remains useful in file viewers without SubtleCrypto;
    // gzip validates its CRC and declared size even when SHA is unavailable.
    const legacyContext=await browser.newContext();
    await legacyContext.addInitScript(()=>{
      Object.defineProperty(window,'DecompressionStream',{value:undefined,configurable:true});
      Object.defineProperty(window.crypto,'subtle',{value:undefined,configurable:true});
    });
    const legacyPage=await legacyContext.newPage();observe(legacyPage);
    await legacyPage.goto(pathToFileURL(path.join(temporary,'fallback.html')).href+'#case=first');
    await checkDocument(legacyPage,'first',originals.first);
    report.fallbackWithoutSubtleCrypto=true;
    await legacyContext.close();
    assert.ok(report.nativeDecodeCalls>0,'Native decoder was exercised');
    assert.deepEqual(report.pageErrors,[]);
    assert.deepEqual(report.consoleErrors,[]);
    assert.deepEqual(report.externalRequests,[]);
    if(output)fs.writeFileSync(path.join(output,'report.json'),JSON.stringify(report,null,2)+'\n');
    process.stdout.write(JSON.stringify(report,null,2)+'\n');
  } finally {
    await browser.close();fs.rmSync(temporary,{recursive:true,force:true});
  }
})().catch(error=>{process.stderr.write((error.stack||String(error))+'\n');process.exitCode=1;});

}

// scripts/test_projection_course_parts.js
function drawingTest4(module, require, __filename, __dirname) {
///usr/bin/env node
/* Chromium file:// acceptance for split course navigation. Lesson documents are
 * small independent player stubs: these tests cover packaging, global selectors,
 * browser history, safe relative routing and responsive/offline operation only.
 * Optional: PROJECTION_CHROMIUM, PROJECTION_COURSE_PARTS_OUT.
 */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');

const template = fs.readFileSync(path.join(__dirname, '..', 'assets', 'projection-course.html'), 'utf8');
assert.equal(template.split('__COURSE_DATA__').length, 2, 'Exactly one course payload marker');
const stub = '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{margin:16px;font:16px sans-serif;overflow-wrap:anywhere}</style><p>仅测试离线分册载入与浏览器导航。</p><script>window.mechanicalLesson={getState:()=>({timeMs:0})};</script>';
const safeJSON = value => JSON.stringify(value).replaceAll('<', '\\u003c').replaceAll('>', '\\u003e').replaceAll('&', '\\u0026');
const writePayload = (file, data) => fs.writeFileSync(file, template.replace('__COURSE_DATA__', safeJSON(data)));

function fixtures(edition, counts) {
  const total = counts.reduce((sum, n) => sum+n, 0);
  const entry = edition+'.html';
  const cases = Array.from({length:total}, (_, index) => ({
    id: edition+'-case-'+String(index+1).padStart(2, '0'),
    title: String(index+1).padStart(2, '0')+' · 分册导航案例 '+(index+1),
    section: edition==='textbook' && index>=39 ? '4-1' : '3-6',
    source_group: edition==='regression' ? (index<12?'教材复杂模型':'Skill复杂模型') : (index<39?'第3章':'第4章'),
    source_pages: [index<39?101:130], source_figures:['3-51'], source_label:'离线测试独立构型',
    source_basis:'本夹具只测试浏览器行为，不代表教材几何验证。', example_number:null,
    category:'supplemental', known:['已知两面投影。'], goal:'保持案例选择与本册内容一致。',
    solution_steps:['载入本册内容。'], answer_summary:'对应案例已载入。', explanation:['同目录分册无需网络。'],
    pitfall:'保留同课程的所有分册文件。', complexity_features:['分册导航'], test_focus:['同目录导航'],
    checks:[{name:'独立外壳夹具',passed:true,measured:index+1,expected:index+1}],
    usage_examples:[{label:'继续学习',prompt:'继续学习当前案例。'}], document:stub
  }));
  // An encoded, non-ASCII id proves that routing uses a case value, not a raw URL.
  if (counts.length>1) cases[counts[0]].id += '-投影 & 求解';
  let start = 0;
  const parts = counts.map((count, index) => {
    const result = {file:index===0?entry:edition+'_part_'+String(index+1).padStart(2,'0')+'.html',
      title:'第 '+(index+1)+' 册 · 教材投影案例', case_ids:cases.slice(start,start+count).map(item=>item.id),
      case_start:start+1, case_end:start+count};
    start += count;
    return result;
  });
  for (const part of parts) for (const item of cases) if (part.case_ids.includes(item.id)) item.part_file=part.file;
  const documents = parts.map((part, index) => ({
    edition, title:'机械制图 · 分册课程导航测试', subtitle:'完整目录、独立本册与同目录离线切换。',
    source:{title:'离线分册独立测试夹具',printed_pages:[67,175]},
    packaging:{schema_version:1,entry,current:part.file,part_index:index+1,part_count:parts.length,
      max_file_bytes:10000000,parts:structuredClone(parts)},
    cases:cases.map(item=>{
      const record = structuredClone(item);
      if(record.part_file!==part.file)delete record.document;
      return record;
    })
  }));
  return {edition, counts, cases, parts, documents};
}

async function loaded(page, id) {
  await page.waitForFunction(expected => window.projectionCourse &&
    !window.projectionCourse.getState().loading && window.projectionCourse.getState().caseId===expected,
    id, {timeout:15000});
}
async function assertSelected(page, fixture, index) {
  const item = fixture.cases[index];
  await page.waitForURL(url=>path.basename(url.pathname)===item.part_file,{timeout:15000});
  await loaded(page, item.id);
  const state = await page.evaluate(()=>window.projectionCourse.getState());
  assert.equal(state.index,index);
  assert.equal(state.count,fixture.cases.length);
  assert.equal(state.partCount,fixture.parts.length);
  assert.equal(await page.locator('#case-select').inputValue(),item.id);
  assert.equal(await page.locator('#case-count').innerText(),(index+1)+' / '+fixture.cases.length);
  const child = page.frames().find(frame=>frame.parentFrame()===page.mainFrame());
  assert.ok(child,'Embedded lesson frame exists');
  assert.equal(await child.evaluate(()=>typeof window.mechanicalLesson),'object','Local lesson starts');
  return state;
}
async function assertNoOverflow(page) {
  const size = await page.evaluate(()=>({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth}));
  assert.ok(size.scroll<=size.width+1,'Horizontal overflow: '+JSON.stringify(size));
  return size;
}
async function select(page, fixture, index) {
  await page.locator('#case-select').selectOption(fixture.cases[index].id);
  await assertSelected(page,fixture,index);
}

(async()=>{
  const temporary = fs.mkdtempSync(path.join(os.tmpdir(),'projection-course-parts-'));
  const output = process.env.PROJECTION_COURSE_PARTS_OUT;
  if(output)fs.mkdirSync(output,{recursive:true});
  const sets = [fixtures('regression',[12,8]),fixtures('textbook',[39,14,15])];
  for(const fixture of sets)for(const data of fixture.documents)writePayload(path.join(temporary,data.packaging.current),data);
  const standalone = path.join(temporary,'standalone');
  fs.mkdirSync(standalone);
  for(const fixture of sets){
    const data=fixture.documents.at(-1);
    writePayload(path.join(standalone,data.packaging.current),data);
  }
  const badFiles = ['../outside.html','https://example.invalid/course.html','//example.invalid/course.html',
    'javascript:alert(1)','%2e%2e%2foutside.html','regression_part_02.html#case=wrong','C:\\outside.html'];
  const negativePaths=[];
  for(const [index,unsafe] of badFiles.entries()){
    const directory=path.join(temporary,'unsafe-'+index); fs.mkdirSync(directory);
    const data=structuredClone(sets[0].documents[0]);
    const old=data.packaging.parts[1].file;
    data.packaging.parts[1].file=unsafe;
    data.cases.filter(item=>item.part_file===old).forEach(item=>{item.part_file=unsafe;});
    const file=path.join(directory,data.packaging.current); writePayload(file,data);
    negativePaths.push(file);
  }
  const executablePath=process.env.PROJECTION_CHROMIUM ||
    ['/tmp/chromium',chromium.executablePath(),'/usr/lib/chromium/chromium','/usr/bin/chromium'].find(file=>fs.existsSync(file));
  if(!executablePath)throw new Error('Set PROJECTION_CHROMIUM to a working Chromium binary.');
  const report={scope:'Course packaging/navigation only; child lesson is an independent stub.',viewports:[],
    unsafePathsRejected:0,pageErrors:[],externalRequests:[]};
  let browser;
  try{
    browser=await chromium.launch({executablePath,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
    for(const width of [390,1280]){
      const context=await browser.newContext({viewport:{width,height:900},isMobile:width<500,hasTouch:width<500});
      await context.route(/^https?:\/\//,route=>route.abort());
      const page=await context.newPage();
      page.on('pageerror',error=>report.pageErrors.push(error.message));
      page.on('request',request=>{if(/^https?:/.test(request.url()))report.externalRequests.push(request.url());});
      const viewport={width,courses:[]};
      for(const fixture of sets){
        const rootURL=pathToFileURL(path.join(temporary,fixture.parts[0].file)).href;
        const result={edition:fixture.edition,globalOptions:fixture.cases.length,parts:fixture.parts.length,boundaries:[],directEntries:[]};
        // Every volume defaults to its first local case and exposes the full catalog.
        for(const [partIndex,part]of fixture.parts.entries()){
          await page.goto(pathToFileURL(path.join(temporary,part.file)).href);
          const state=await assertSelected(page,fixture,part.case_start-1);
          assert.equal(state.localCount,fixture.counts[partIndex]);
          assert.deepEqual(await page.locator('#case-select option').evaluateAll(nodes=>nodes.map(node=>node.value)),fixture.cases.map(item=>item.id));
          assert.equal(await page.locator('#course-parts').isVisible(),true);
          assert.equal(await page.locator('#part-links a').count(),fixture.parts.length);
          await assertNoOverflow(page);
          result.directEntries.push({file:part.file,caseId:state.caseId,localCount:state.localCount});
        }
        await page.locator('#part-links a').first().click();
        await assertSelected(page,fixture,0);
        await page.locator('#part-links a').last().click();
        await assertSelected(page,fixture,fixture.parts.at(-1).case_start-1);
        result.volumeLinks=true;
        // Same-document selection and back/forward retain case state.
        await page.goto(rootURL); await assertSelected(page,fixture,0);
        await select(page,fixture,2); await select(page,fixture,4);
        await page.goBack(); await assertSelected(page,fixture,2);
        await page.goForward(); await assertSelected(page,fixture,4);
        assert.equal(new URLSearchParams(new URL(page.url()).hash.slice(1)).get('case'),fixture.cases[4].id);
        // Next/previous and dropdown navigation cross every boundary in both directions.
        for(const [boundaryIndex,part]of fixture.parts.slice(0,-1).entries()){
          const left=part.case_end-1,right=part.case_end;
          await select(page,fixture,left);
          const oldURL=page.url();
          await page.locator('#case-next').click(); await assertSelected(page,fixture,right);
          assert.equal(path.basename(new URL(page.url()).pathname),fixture.parts[boundaryIndex+1].file);
          assert.equal(new URLSearchParams(new URL(page.url()).hash.slice(1)).get('case'),fixture.cases[right].id);
          await page.goBack(); await assertSelected(page,fixture,left);
          assert.equal(page.url(),oldURL);
          await select(page,fixture,right);
          await page.locator('#case-prev').click(); await assertSelected(page,fixture,left);
          result.boundaries.push({from:left+1,to:right+1,next:true,previous:true,dropdown:true,back:true});
        }
        // An entry URL may deep-link directly to a case owned by any sibling.
        const last=fixture.cases.length-1;
        await page.goto(rootURL+'#case='+encodeURIComponent(fixture.cases[last].id));
        await assertSelected(page,fixture,last);
        assert.equal(path.basename(new URL(page.url()).pathname),fixture.parts.at(-1).file);
        assert.equal(await page.locator('#case-next').isDisabled(),true);
        await select(page,fixture,0);
        assert.equal(await page.locator('#case-prev').isDisabled(),true);
        // A copied standalone part remains fully functional for its own cases.
        const finalPart=fixture.parts.at(-1);
        await page.goto(pathToFileURL(path.join(standalone,finalPart.file)).href);
        await assertSelected(page,fixture,finalPart.case_start-1);
        await select(page,fixture,last);
        await assertNoOverflow(page);
        if(output)await page.screenshot({path:path.join(output,fixture.edition+'-'+width+'.png'),fullPage:true});
        result.deepLink=true; result.history=true; result.standalone=true;
        viewport.courses.push(result);
      }
      // Malformed mappings must be rejected before any external or escaped routing.
      if(width===1280){
        for(const file of negativePaths){
          await page.goto(pathToFileURL(file).href);
          await page.waitForFunction(()=>document.querySelector('#case-select').disabled,{timeout:5000});
          assert.equal(await page.locator('#loading-state').isVisible(),true);
          assert.match(await page.locator('#loading-text').innerText(),/文件|数据|分册/);
          report.unsafePathsRejected++;
        }
      }
      report.viewports.push(viewport);
      await context.close();
    }
    assert.deepEqual(report.pageErrors,[],'No uncaught JavaScript errors');
    assert.deepEqual(report.externalRequests,[],'No network dependency or unsafe external navigation');
    if(output)fs.writeFileSync(path.join(output,'report.json'),JSON.stringify(report,null,2)+'\n');
    process.stdout.write(JSON.stringify(report,null,2)+'\n');
  }finally{
    if(browser)await browser.close();
    fs.rmSync(temporary,{recursive:true,force:true});
  }
})().catch(error=>{process.stderr.write((error.stack||String(error))+'\n');process.exitCode=1;});

}

// scripts/test_projection_primitives.js
function drawingTest5(module, require, __filename, __dirname) {
'use strict';
// Executes the real viewer against a Canvas/DOM adapter. Browser pixels and
// native touch remain separate checks; geometry, timing and handlers run here.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict'),os=require('node:os');
const {spawnSync}=require('node:child_process');
const {createHarnessFromHtml}=require('./test_interactive_player.js');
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

}

// scripts/test_projection_textbook_course.js
function drawingTest6(module, require, __filename, __dirname) {
///usr/bin/env node
/* Actual Chromium tests of the course shell, independent of CAD/lesson generation.
 * The tiny srcdoc stub only signals that a child loaded. These checks cover
 * edition semantics, source grouping, disclosure, usage and responsive layout;
 * they do not claim geometry/player coverage. Requires Playwright + Chromium.
 * Optional: PROJECTION_CHROMIUM, PROJECTION_COURSE_UI_OUT (screenshots/report).
 */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium} = require('playwright');

const templatePath = path.join(__dirname, '..', 'assets', 'projection-course.html');
const template = fs.readFileSync(templatePath, 'utf8');
assert.equal(template.split('__COURSE_DATA__').length, 2, 'Exactly one data marker');
const stub = '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{margin:16px;font:16px sans-serif;overflow-wrap:anywhere}</style><p>独立课程外壳测试：此处仅确认内嵌课件载入。</p><script>window.mechanicalLesson={getState:()=>({timeMs:0})};</script>';
const prompts = count => Array.from({length: count}, (_, i) => ({label: `用法 ${i+1}`, prompt: `按当前教材例题完成任务 ${i+1}，保留题设和几何关系。`}));
const textbookCases = [
  {id:'ch3_ex_15',title:'例3-15 · 由给定正面投影与45°倾角反求B的水平投影',
   section:'第3章 · 完整解答例题',source_group:'第3章 · 完整解答例题',example_number:'3-15',category:'solved_example',
   source_pages:[103,104],source_figures:['3-55'],source_label:'例 3-15 · 图 3-55',
   source_basis:'45°和后方条件来自教材；未标注坐标为自拟测试参数。',
   known:['已知 a′b′ 和 a。','β=45°；B位于A后方。'],
   goal:'先在新投影面求解，再逐级回传原两图。',
   solution_steps:['保留V，作X1平行a′b′。','求两条45°候选射线与对应线的交点。','选择后方分支并逆传b。'],
   answer_summary:'B的后移量为30 mm；前方分支不满足题设。',
   explanation:['已知：已知 a′b′ 和 a。；β=45°；B位于A后方。','这不是替代正式作图步骤的重复说明。'],
   pitfall:'不要把尚未知的B深度当作初始给定。',test_focus:['保留已知前图。','按后方条件选支。'],
   checks:[{name:'后移距离',passed:true,measured:30,expected:30}],parameters:{coordinate_note:'自拟参数'},
   usage_examples:prompts(3),document:stub},
  {id:'ch3_fig_3_63a',title:'图3-63a · 点到特殊位置直线的直接度量',
   section:'第3章 · 直接度量构型',source_group:'第3章 · 直接度量构型',example_number:null,category:'direct_metric_illustration',
   source_pages:[108],source_figures:['3-63a'],source_label:'图 3-63a',source_basis:'位置关系依教材；尺寸自拟。',
   known:['直线已垂直于所用投影面。'],goal:'读取真实点线距离。',solution_steps:['利用积聚点求最短距离。'],
   answer_summary:'当前图直接反映距离；不需要新增换面。',explanation:['辅助方法说明。'],pitfall:'不能虚构一次换面。',
   test_focus:['验证特殊位置前提。'],checks:[],usage_examples:prompts(3),document:stub},
  {id:'ch4_ex_17',title:'例4-17 · 两个回转体相贯线的完整求解与有限表面范围检查',
   section:'第4章 · 完整解答例题',source_group:'第4章 · 完整解答例题',example_number:'4-17',category:'numbered',
   source_pages:[165],source_figures:['4-47'],source_label:'例 4-17 · 图 4-47',source_basis:'教材题设与本测试参数分别记录。',
   known:['给出两个相交回转体的投影。','核验记录标识：'+('surface_parameter_'.repeat(12))],goal:'求有限表面上的全部交线分支。',
   solution_steps:['先定特殊点。','补求中间点。','按真实邻接和显隐连接。'],answer_summary:'保留满足两曲面方程且处于有限域内的交线。',
   explanation:['有限区域约束。'],pitfall:'不可连接有限实体之外的解析交点。',test_focus:['双曲面残差。','有限范围与显隐。'],
   checks:[{name:'长核验数值换行',passed:true,measured:{symbol:'x'.repeat(180)},expected:{symbol:'x'.repeat(180)}}],
   usage_examples:prompts(3),document:stub},
];

function payload(edition) {
  const cases = structuredClone(textbookCases);
  if (edition === 'regression') {
    cases.splice(2);
    cases.forEach((c,i) => Object.assign(c,{id:'model_'+i,source_group:i?'Skill复杂模型':'教材复杂模型',
      source_label:'来源模型 '+i,complexity_features:['真实孔槽','有限实体相贯'],usage_examples:prompts(6)}));
  } else if (edition === 'teaching') {
    cases.splice(1); cases[0].id='point-three-views'; cases[0].title='点的三面投影';
  }
  return {edition,title:edition==='textbook'?'第3—4章 · 完整解答与方法测试':edition==='regression'?'复杂模型测试':'基本投影原理',
    subtitle:'离线课程外壳独立测试。',source:{title:'《机械制图》第7版',printed_pages:[67,175]},cases};
}

async function loaded(page) {
  await page.waitForFunction(() => window.projectionCourse && !projectionCourse.getState().loading, null, {timeout:15000});
}
async function assertNoOverflow(page) {
  const size = await page.evaluate(() => ({width:document.documentElement.clientWidth,scroll:document.documentElement.scrollWidth}));
  assert.ok(size.scroll <= size.width+1, `Horizontal overflow: ${JSON.stringify(size)}`);
  return size;
}

(async () => {
  const temporary = fs.mkdtempSync(path.join(os.tmpdir(),'textbook-course-ui-'));
  const output = process.env.PROJECTION_COURSE_UI_OUT;
  if (output) fs.mkdirSync(output,{recursive:true});
  for (const edition of ['textbook','teaching','regression']) {
    const json = JSON.stringify(payload(edition)).replaceAll('<','\\u003c');
    fs.writeFileSync(path.join(temporary,edition+'.html'),template.replace('__COURSE_DATA__',json));
  }
  const executablePath = process.env.PROJECTION_CHROMIUM ||
    [chromium.executablePath(),'/usr/lib/chromium/chromium','/tmp/chromium','/usr/bin/chromium'].find(file=>fs.existsSync(file));
  if (!executablePath) throw new Error('No Chromium binary found; set PROJECTION_CHROMIUM to an installed browser.');
  let browser;
  const report = {scope:'Course shell only; srcdoc player is an independent stub.',viewports:[],pageErrors:[],externalRequests:[]};
  try {
    browser = await chromium.launch({executablePath,headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
    for (const width of [360,390,1280]) {
      const context = await browser.newContext({viewport:{width,height:900},isMobile:width<500,hasTouch:width<500});
      const page = await context.newPage();
      page.on('pageerror',error=>report.pageErrors.push(error.message));
      page.on('request',request=>{if(/^https?:/.test(request.url()))report.externalRequests.push(request.url());});
      await page.goto(pathToFileURL(path.join(temporary,'textbook.html')).href); await loaded(page);
      assert.equal((await page.evaluate(()=>projectionCourse.getState())).edition,'textbook');
      assert.match(await page.locator('#course-edition').innerText(),/教材完整例题/);
      assert.match(await page.locator('#case-select-label').innerText(),/教材/);
      assert.deepEqual(await page.locator('#case-select optgroup').evaluateAll(nodes=>nodes.map(n=>n.label)),textbookCases.map(c=>c.source_group));
      assert.equal(await page.locator('#case-model-summary').isVisible(),true);
      assert.equal(await page.locator('#case-source-heading').innerText(),'教材来源');
      assert.equal(await page.locator('#case-complexity-heading').innerText(),'已知条件');
      assert.equal(await page.locator('#case-focus-heading').innerText(),'核验重点');
      assert.match(await page.locator('#case-figures').innerText(),/3-55/);
      assert.match(await page.locator('#case-category').innerText(),/编号例题/);
      assert.deepEqual(await page.locator('#case-known li').allTextContents(),textbookCases[0].known);
      assert.deepEqual(await page.locator('#case-solution-steps li').allTextContents(),textbookCases[0].solution_steps);
      assert.equal(await page.locator('#principles-title').innerText(),'已知与完整解答');
      assert.equal(await page.locator('#case-answer').evaluate(n=>n.open),false);
      assert.equal(await page.locator('#case-answer-summary').isVisible(),false);
      await page.locator('#case-answer > summary').click();
      assert.equal(await page.locator('#case-answer-summary').innerText(),textbookCases[0].answer_summary);
      assert.equal(await page.locator('#case-usage').isVisible(),true);
      await page.locator('#case-usage > summary').click();
      assert.equal(await page.locator('#usage-list .usage-item').count(),3);
      await page.locator('#usage-list .copy-prompt').first().click();
      await page.waitForFunction(()=>document.querySelector('#usage-list .usage-status').textContent.length>0,null,{timeout:5000});
      assert.match(await page.locator('#usage-list .usage-status').first().innerText(),/复制|选中/);
      const initialLayout = await assertNoOverflow(page);
      if(output)await page.screenshot({path:path.join(output,`textbook-${width}.png`),fullPage:true});
      const oldFrame = page.frames().find(f=>f.parentFrame()===page.mainFrame());
      await page.locator('#case-next').click(); await loaded(page);
      assert.ok(oldFrame.isDetached(),'Case change disposes the prior child browsing context');
      assert.match(await page.locator('#case-category').innerText(),/直接度量构型/);
      assert.equal(await page.locator('#case-answer').evaluate(n=>n.open),false);
      assert.equal(await page.locator('#case-usage').evaluate(n=>n.open),false);
      assert.deepEqual(await page.locator('#case-solution-steps li').allTextContents(),textbookCases[1].solution_steps);
      await page.locator('#case-select').selectOption('ch4_ex_17'); await loaded(page);
      await page.locator('#case-checks > summary').click();
      const longLayout = await assertNoOverflow(page);
      await page.locator('#case-prev').click(); await loaded(page);
      assert.equal((await page.evaluate(()=>projectionCourse.getState())).caseId,'ch3_fig_3_63a');

      await page.goto(pathToFileURL(path.join(temporary,'regression.html')).href); await loaded(page);
      assert.equal((await page.evaluate(()=>projectionCourse.getState())).edition,'regression');
      assert.equal(await page.locator('#case-select-label').innerText(),'选择测试模型');
      assert.equal(await page.locator('#principles-title').innerText(),'模型验收说明');
      assert.equal(await page.locator('#case-complexity-heading').innerText(),'结构特征');
      assert.equal(await page.locator('#case-model-summary').isVisible(),true);
      assert.equal(await page.locator('#case-answer').isVisible(),false);
      await page.locator('#case-usage > summary').click();
      assert.equal(await page.locator('#usage-list .usage-item').count(),6);
      await assertNoOverflow(page);
      await page.goto(pathToFileURL(path.join(temporary,'teaching.html')).href); await loaded(page);
      assert.equal((await page.evaluate(()=>projectionCourse.getState())).edition,'teaching');
      assert.equal(await page.locator('#principles-title').innerText(),'关键原理');
      assert.equal(await page.locator('#case-select optgroup').count(),0);
      assert.equal(await page.locator('#case-model-summary').isVisible(),false);
      assert.equal(await page.locator('#case-usage').isVisible(),false);
      assert.equal(await page.locator('#case-answer').isVisible(),false);
      await assertNoOverflow(page);
      report.viewports.push({width,initialLayout,longLayout,textbook:true,teaching:true,regression:true,copyPrompt:true,childReplacement:true});
      await context.close();
    }
    assert.deepEqual(report.pageErrors,[],'No JavaScript errors');
    assert.deepEqual(report.externalRequests,[],'All three editions remain offline');
    if(output)fs.writeFileSync(path.join(output,'report.json'),JSON.stringify(report,null,2));
    process.stdout.write(JSON.stringify(report,null,2)+'\n');
  } finally {
    if(browser)await browser.close();
    fs.rmSync(temporary,{recursive:true,force:true});
  }
})().catch(error=>{process.stderr.write((error.stack||String(error))+'\n');process.exitCode=1;});

}

// scripts/test_projection_textbook_process.js
function drawingTest7(module, require, __filename, __dirname) {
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

}
