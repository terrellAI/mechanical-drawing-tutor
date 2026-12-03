#!/usr/bin/env node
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
