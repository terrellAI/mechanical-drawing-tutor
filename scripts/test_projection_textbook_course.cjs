#!/usr/bin/env node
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
