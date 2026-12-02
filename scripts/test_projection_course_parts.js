#!/usr/bin/env node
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
