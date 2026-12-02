#!/usr/bin/env node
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
