#!/usr/bin/env node
/*
 * Independent timeline-player checks. Run: node scripts/test_interactive_player.cjs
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
