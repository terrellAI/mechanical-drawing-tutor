"""Check offline course players and geometry, or test their single-file exports.

The positional arguments are the unpacked skill folder and report JSON. With a
compact release pass --reference and the folder containing original authored
HTML, or --expectations and a JSON file previously produced by --save-expectations.
Pass --exports-dir with an empty directory for isolated single-file export tests.
"""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import argparse
import base64
import gzip
import re
import asyncio
import collections
import json
import hashlib
import sys
import time
from pathlib import Path
from urllib.parse import urlparse, unquote

from playwright.async_api import async_playwright

HERE = Path(__file__).resolve().parent
PROBE = '(' + (HERE.parent / 'assets/offline/check-ui.js').read_text() + ')'
LAUNCH_ARGS = [
    '--no-sandbox', '--disable-dev-shm-usage', '--no-proxy-server', '--use-gl=angle',
    '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--disable-background-networking',
    '--disable-renderer-backgrounding', '--disable-background-timer-throttling',
    '--disable-backgrounding-occluded-windows', '--disable-features=CalculateNativeWinOcclusion',
]


def write_report(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')
    temp.replace(path)


async def options(frame, selector):
    return await frame.locator(selector + ' option').evaluate_all(
        '(items) => items.map(o=>[o.value,o.textContent])')


async def probe(frame, kind, **kwargs):
    return await asyncio.wait_for(frame.evaluate(PROBE, {'kind': kind, **kwargs}), 90)


async def get_player(page, selector):
    element = await page.locator(selector).element_handle()
    frame = await element.content_frame()
    await frame.wait_for_function('!!window.mechanicalLesson', timeout=12000)
    return frame


async def inspect_lesson(page, frame, plan):
    reading = await probe(frame, 'lesson', plan=plan)
    if reading['stepAttachment']:
        expectation = plan['attachment']
        async with page.expect_download(timeout=12000) as started:
            await frame.locator('#cad-download').evaluate('b=>b.click()')
        download = await started.value
        local_path = await download.path()
        data = local_path.read_bytes()
        assert data.lstrip().startswith(b'ISO-10303-21;') and data.rstrip().endswith(b'END-ISO-10303-21;'), 'incomplete STEP export'
        digest=hashlib.sha256(data).hexdigest()
        assert download.suggested_filename == expectation['filename'], 'wrong STEP filename'
        assert not expectation['sha256'] or digest == expectation['sha256'], 'wrong STEP digest'
        reading['download']={'filename':download.suggested_filename, 'bytes':len(data), 'sha256':digest}
        await download.delete()
    return reading


def planned_player(data):
    actions=data['timeline']['actions']
    elements={e['id']:e for e in data['scene']['elements']}
    probe_at=None
    time_ms=0
    for action in actions:
        if not probe_at and action.get('kind') in {None, 'draw', 'construct'} and action['duration_ms']>10:
            target=next((i for i in action['targets'] if elements[i]['type'] in {'polyline','circle'}),None)
            if target:
                probe_at={'id':target,'ms':time_ms,'d':action['duration_ms']}
        time_ms += action['duration_ms']+action['hold_ms']
    model=data.get('model3d',{})
    attachment=model.get('step_attachment')
    return {'actionCount':len(actions),'duration':time_ms,'elementCount':len(elements),
            'title':data['title'],'probe':probe_at,'model':bool(model),
            'guides':any(e['layer'] in {'construction','transfer'} for e in elements.values()),
            'attachment':{k:attachment[k] for k in ('filename','sha256','byte_count')} if attachment else None}


def reference_players(root):
    result={}
    pattern=re.compile(r'<script[^>]+id="(course|chapter|lesson)-data"[^>]*>(.+?)</script>',re.S)
    def unwrap_course(encoded):
        html=gzip.decompress(base64.b64decode(encoded)).decode()
        item=pattern.search(html)
        assert item and item[1]=='lesson'
        return planned_player(json.loads(item[2]))
    for path in sorted(root.rglob('*.html')):
        relative=path.relative_to(root)
        if not ({'builtin','examples'} & set(relative.parts)):
            continue
        result[path.name]={}
        script=pattern.search(path.read_text())
        if not script:
            continue
        kind,encoded=script.groups()
        data=json.loads(encoded)
        if kind=='lesson':
            result[path.name][path.stem]=planned_player(data)
        elif kind=='course':
            for row in data['cases']:
                result[path.name][row['id']]=unwrap_course(row['document'])
        else:
            payload=json.loads(gzip.decompress(base64.b64decode(data['payload'])))
            for row in payload.get('cases',[]):
                if row.get('original'):
                    result[path.name][row['id']]=unwrap_course(row['original'])
    return result


def reference_catalog(root):
    catalog={}
    for path in sorted(root.rglob('*.html')):
        relative=path.relative_to(root)
        if not ({'builtin','examples'} & set(relative.parts)):
            continue
        text=path.read_text()
        script=re.search(r'<script[^>]+id="(course|chapter|lesson)-data"[^>]*>(.+?)</script>',text,re.S)
        groups={}
        if script:
            kind,encoded=script.groups()
            data=json.loads(encoded)
            if kind=='course':
                groups['lesson']=[r['id'] for r in data['cases']]
            elif kind=='lesson':
                groups['standalone']=[path.stem]
            else:
                data=json.loads(gzip.decompress(base64.b64decode(data['payload'])))
                if data['type']=='catalog':
                    groups['catalog']=[r['id'] for r in data['cases']]
                    groups['embeddedOriginal']=[r['id'] for r in data['cases'] if r.get('original')]
                    groups['filter']=['all','combo','叠加型','切割型','综合型']
                elif data['type']=='teaching':
                    for name,key in [('rule','rules'),('section','sections'),('stage','stages')]:
                        groups[name]=[str(i) for i in range(len(data[key]))]
                    groups['graph']=list(data['graph']['nodes'])
                else:
                    groups['textbookExample']=[str(i) for i in range(len(data['cases']))]
        else:
            groups['indexLink']=re.findall(r'<a[^>]+href="([^"]+)"',text)
        catalog[str(relative)]=groups
    return catalog


async def audit_file(browser, path, root, limit, players, expected, isolated=False):
    page_name = str(path.relative_to(root))
    result = {'file': page_name, 'records': [], 'errors': [], 'consoleErrors': [], 'pageErrors': [],
              'externalRequests': [], 'forbiddenLocalRequests': [], 'failedRequests': [], 'caseLoadSeconds': {}}
    context = await browser.new_context(offline=True, viewport={'width':1050, 'height':900})
    page = await context.new_page()
    page.set_default_timeout(90000)
    current = {'id': 'startup'}

    async def block(route):
        url=urlparse(route.request.url)
        if isolated and url.scheme=='file' and Path(unquote(url.path)).resolve()!=path.resolve():
            result['forbiddenLocalRequests'].append({'id':current['id'], 'url':route.request.url})
            await route.abort('accessdenied')
        elif url.scheme in {'https','http','ws','wss'}:
            result['externalRequests'].append({'id':current['id'], 'url':route.request.url})
            await route.abort('internetdisconnected')
        else:
            await route.continue_()

    async def block_socket(route):
        result['externalRequests'].append({'id':current['id'], 'url':route.url})
        await route.close()
    await context.route('**/*', block)
    await context.route_web_socket('**/*', block_socket)
    page.on('console', lambda c: result['consoleErrors'].append({'id':current['id'],'error':c.text}) if c.type == 'error' else None)
    page.on('pageerror', lambda e: result['pageErrors'].append({'id':current['id'],'error':str(e)}))
    page.on('requestfailed', lambda r: result['failedRequests'].append({'id':current['id'],'url':r.url[:180],'error':r.failure}))
    async def record(kind, key, task):
        current['id'] = f'{kind}/{key}'
        try:
            details = await task()
            result['records'].append({'kind':kind,'id':key,'details':details})
            return details
        except Exception as exc:
            message = str(exc).split('\n    at eval')[0]
            result['errors'].append({'kind':kind,'id':key,'error':message})
            print('FAIL',path.name,current['id'],message[:440],flush=True)

    try:
        opening = time.monotonic()
        await page.goto(path.as_uri(), wait_until='load',timeout=90000)
        assert page.url.startswith('file:') and not await page.evaluate('navigator.onLine')
        ready_selector=(
            '#case-select option' if 'lesson' in expected else
            '#tab-r' if 'rule' in expected else
            '#filter option' if 'catalog' in expected else
            '#target option' if 'textbookExample' in expected else
            '#scene-elements [data-element-id]' if 'standalone' in expected else 'a[href]')
        await page.locator(ready_selector).first.wait_for(state='attached', timeout=90000)
        result['selectorReadySeconds'] = round(time.monotonic()-opening,3)
        result['title'] = await page.title()
        print('OPEN',page_name,flush=True)
        def limited(items):
            return items[:limit] if limit else items
        if await page.locator('#case-select').count():
            items = await options(page,'#case-select')
            assert items
            result['expectedCases'] = len(items)
            for i,(key,label) in enumerate(limited(items)):
                async def lesson():
                    selecting = time.monotonic()
                    picker = page.locator('#case-select')
                    if await picker.input_value() != key:
                        await picker.select_option(key)
                    await page.wait_for_function(
                        """id=>document.querySelector('#frame-shell').getAttribute('aria-busy')==='false' &&
                        document.querySelector('#lesson-frame').dataset.caseId===id && document.querySelector('#loading-state').hidden""",arg=key,timeout=90000)
                    frame = await get_player(page,'#lesson-frame')
                    result['caseLoadSeconds'][key] = round(time.monotonic()-selecting,3)
                    return await inspect_lesson(page, frame, players[key])
                await record('lesson',key,lesson)
                if (i+1)%10==0: print(path.name, i+1,'/',len(items),flush=True)
        elif await page.locator('#drawing').count():
            await page.wait_for_function('!!window.mechanicalLesson')
            await record('standalone',path.stem,lambda:inspect_lesson(page,page,players[path.stem]))
        elif await page.locator('#tab-r').count():
            for kind, tab, selector in [('rule','r','rule'), ('section','s','section-select'),
                                        ('graph','g','graph-node'), ('stage','m','stage')]:
                await page.locator('#tab-'+tab).click()
                items = await options(page,'#'+selector)
                assert items
                for key,label in limited(items):
                    await record(kind,key,lambda:probe(page,kind,value=key))
        elif await page.locator('#filter').count():
            filters = await options(page,'#filter')
            items = await options(page,'#case')
            result['expectedCases']=len(items)
            for filter_key,label in filters:
                await page.locator('#filter').select_option(filter_key)
                filtered=await options(page,'#case')
                assert filtered and set(x[0] for x in filtered)<=set(x[0] for x in items)
                result['records'].append({'kind':'filter','id':filter_key,'details':{'count':len(filtered)}})
            await page.locator('#filter').select_option('all')
            sample = limited(items)
            if limit and not any(key in players for key,_ in sample):
                nested = next((item for item in items if item[0] in players), None)
                if nested:
                    sample.append(nested)
            for i,(key,label) in enumerate(sample):
                data = await record('catalog',key,lambda:probe(page,'catalog',value=key))
                if data and data['original']:
                    async def original():
                        await page.locator('#orig-details summary').click()
                        frame = await get_player(page,'#orig-frame iframe')
                        return await inspect_lesson(page,frame,players[key])
                    await record('embeddedOriginal',key,original)
                if (i+1)%25==0: print(path.name, i+1,'/',len(items),flush=True)
        elif await page.locator('#target').count():
            items=await options(page,'#case')
            result['expectedCases']=len(items)
            for key,label in limited(items):
                await page.locator('#case').select_option(key)
                async def exercise():
                    targets=await options(page,'#target')
                    variants=await options(page,'#variant')
                    assert targets and variants
                    readings=[]
                    for v,_ in variants:
                        for t,_ in targets:
                            readings.append(await probe(page,'example',variant=v,secondary=t))
                    await page.locator('details.checks summary').click()
                    n=await page.locator('#choices button').count()
                    feedback=[]
                    for index in range(n):
                        await page.locator('#choices button').nth(index).click()
                        feedback.append(await page.locator('#feedback').inner_text())
                    assert sum(text.startswith('正确') for text in feedback)==1
                    return {'heading':await page.locator('#case-body h2').inner_text(),'solutions':readings,'quizChoices':n}
                await record('textbookExample',key,exercise)
        else:
            assert path.name=='index.html'
            links=await page.locator('a[href]').evaluate_all('(els)=>els.map(e=>[e.getAttribute("href"),e.href])')
            assert links
            for label,url in links:
                target=Path(unquote(urlparse(url).path)).resolve()
                assert url.startswith('file:') and target.is_file() and target.is_relative_to(root)
                result['records'].append({'kind':'indexLink','id':label,'details':{'target':str(target.relative_to(root))}})
        if await page.locator('#case-next').count() and (await options(page,'#case-select')):
            await page.locator('#case-select').select_option(index=0)
            await page.locator('#case-next').click()
            assert await page.locator('#case-select').evaluate('e=>e.selectedIndex') == 1
            await page.locator('#case-prev').click()
            assert await page.locator('#case-select').evaluate('e=>e.selectedIndex') == 0
            result['buttonNavigation']=True
        elif await page.locator('#case').count():
            await page.locator('#case').select_option(index=0)
            await page.locator('#item-next').click()
            assert await page.locator('#case').evaluate('e=>e.selectedIndex') == 1
            await page.locator('#item-prev').click()
            assert await page.locator('#case').evaluate('e=>e.selectedIndex') == 0
            result['buttonNavigation']=True
        result['complete']=True
    except Exception as exc:
        result['errors'].append({'id':current['id'],'error':str(exc)})
        print('PAGE FAIL',path.name,str(exc)[:500],flush=True)
    finally:
        await context.close()
    print('DONE',page_name,len(result['records']),'errors',sum(len(result[k]) for k in ('errors','consoleErrors','pageErrors','externalRequests','forbiddenLocalRequests','failedRequests')),flush=True)
    return result


def compare_observations(report, baseline):
    # Canvas color counts can vary with antialiasing. Compare recording structure,
    # actual rendered shape counts, and the delivered STEP geometry files instead.
    def entries(document):
        values={}
        for page in document['files']:
            for r in page['records']:
                data=dict(r['details'])
                canvas=data.pop('canvas', None)
                if canvas:
                    data['canvasRenderer']=canvas['renderer']
                values[(Path(page['file']).name,r['kind'],r['id'])]=data
        return values
    observed,expected=entries(report),entries(baseline)
    differences=[]
    for key in sorted(observed.keys()|expected.keys()):
        a,b=expected.get(key,{}),observed.get(key,{})
        for field in sorted(a.keys()|b.keys()):
            if a.get(field)!=b.get(field):
                differences.append({'file':key[0], 'kind':key[1], 'id':key[2],
                                    'field':field, 'expected':a.get(field), 'observed':b.get(field)})
    return differences


async def test_export(browser, source, directory, players, expected):
    directory.mkdir(parents=True, exist_ok=False)
    context=await browser.new_context(offline=True)
    page=await context.new_page()
    page.set_default_timeout(90000)
    problems=[]
    page.on('pageerror',lambda error:problems.append(str(error)))
    page.on('console',lambda m:problems.append(m.text) if m.type=='error' else None)
    page.on('request',lambda r:problems.append(r.url) if urlparse(r.url).scheme in {'https','http','ws','wss'} else None)
    try:
        await page.goto(source.as_uri(),wait_until='load')
        assert not await page.evaluate('navigator.onLine')
        control=page.locator('#export-offline-page')
        await control.wait_for(state='visible')
        async with page.expect_download(timeout=90000) as started:
            await control.click()
        export=await started.value
        target=directory/source.name
        assert export.suggested_filename==source.name, 'export filename differs'
        await export.save_as(target)
        assert 0<target.stat().st_size<10_000_000, 'unexpected standalone file size'
        assert list(directory.iterdir())==[target]
        assert not problems, problems
    finally:
        await context.close()
    # Open a new context with no cache from the source. The network interceptor
    # also rejects any file URL other than this copy, including absolute paths.
    result=await audit_file(browser,target,directory,2,players,expected,isolated=True)
    result['export']={'bytes':target.stat().st_size,'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),
                      'path':str(target),'filesInDirectory':len(list(directory.iterdir()))}
    return result


async def run(args):
    root=args.root.resolve()
    candidates=sorted(p for p in root.rglob('*.html') if 'builtin' in p.relative_to(root).parts or 'examples' in p.relative_to(root).parts)
    assert candidates, f'No built-in or example HTML under {root}'
    files=[p for p in candidates if not args.only or p.name in args.only]
    if args.exports_dir:
        files=[p for p in files if p.name!='index.html']
        if args.exports_dir.exists() and any(args.exports_dir.iterdir()):
            raise ValueError('--exports-dir must be a new or empty directory')
    assert files
    reference_root=(args.reference or HERE.parent).resolve()
    expectations = args.expectations
    if expectations is None and not args.reference and (HERE/'browser-expectations.json').is_file():
        expectations = HERE/'browser-expectations.json'
    if expectations:
        manifest=json.loads(expectations.read_text())
        reference,players=manifest['catalog'],manifest['players']
    else:
        reference=reference_catalog(reference_root)
        players=reference_players(reference_root)
        if not any(players.values()):
            raise ValueError('Supply --reference with original teaching pages, or --expectations with a saved manifest')
    if args.save_expectations:
        write_report(args.save_expectations,{'catalog':reference,'players':players})
    reference_by_name={Path(p).name:groups for p,groups in reference.items()}
    async with async_playwright() as pw:
        browser=await pw.chromium.launch(executable_path=str(args.browser.resolve()) if args.browser else None,args=LAUNCH_ARGS)
        report={'root':str(root),'offline':True,'scheme':'file','chromium':browser.version,'files':[],
                'mode':'exports' if args.exports_dir else 'courses','completeEnumeration':not args.exports_dir and not args.only and args.limit==0, 'expectedFiles':len(files)}
        gate=asyncio.Semaphore(args.jobs)
        async def task(p):
            async with gate:
                plan=players.get(p.name,{})
                expected=reference_by_name.get(p.name,{})
                if args.exports_dir:
                    try:
                        data=await test_export(browser,p,(args.exports_dir/p.stem).resolve(),plan,expected)
                    except Exception as exc:
                        data={'file':str(p.relative_to(root)), 'records':[],'errors':[{'id':'standaloneExport','error':str(exc)}],
                              'consoleErrors':[],'pageErrors':[],'externalRequests':[],'forbiddenLocalRequests':[],'failedRequests':[]}
                        print('EXPORT FAIL',p.name,str(exc)[:380],flush=True)
                else:
                    data=await audit_file(browser,p,root,args.limit,plan,expected)
                report['files'].append(data)
                write_report(args.output,report)
        await asyncio.gather(*(task(p) for p in files))
        await browser.close()
    counts=collections.Counter()
    errors=collections.Counter()
    totals=collections.Counter()
    for page in report['files']:
        for key in ('errors','consoleErrors','pageErrors','externalRequests','forbiddenLocalRequests','failedRequests'):
            errors[key]+=len(page[key])
        for record in page['records']:
            kind=record['kind']
            counts[kind]+=1
            d=record['details']
            if kind in {'lesson','standalone','embeddedOriginal'}:
                totals['timelineActionsInInspectedLessons']+=d['actions']
                totals['chapterSelections']+=d['chapters']
                totals['stepDownloads']+=int(bool(d.get('download')))
                totals['planeStageSelections']+=d['planeStages']
                totals['partialStrokeGeometryChecks']+=int(d['partialStroke'])
            if d.get('canvas'):
                totals['canvas_'+d['canvas']['renderer']]+=1
            if 'solutions' in d:
                totals['textbookVariantTargetPairs']+=len(d['solutions'])
                totals['quizChoices']+=d['quizChoices']
    if report['completeEnumeration']:
        actual={}
        for item in report['files']:
            groups=collections.defaultdict(list)
            for record in item['records']:
                groups[record['kind']].append(record['id'])
            # The release ZIP sometimes has one wrapper directory.
            name=Path(item['file'])
            parts=name.parts
            start=parts.index('assets') if 'assets' in parts else parts.index('examples')
            actual[str(Path(*parts[start:]))]=dict(groups)
        mismatches=[]
        for key in reference.keys()|actual.keys():
            wanted,got=reference.get(key,{}),actual.get(key,{})
            for kind in wanted.keys()|got.keys():
                if wanted.get(kind,[])!=got.get(kind,[]):
                    mismatches.append({'file':key,'kind':kind,'expected':wanted.get(kind,[]),'actual':got.get(kind,[])})
        report['referenceCompared']=True
        report['catalogMismatches']=mismatches
        errors['referenceMismatches']=len(mismatches)
    if args.compare_report and report['completeEnumeration']:
        baseline=json.loads(args.compare_report.read_text())
        assert baseline.get('passed') and baseline.get('completeEnumeration')
        differences=compare_observations(report,baseline)
        report['baselineCompared']=str(args.compare_report)
        report['observationDifferences']=differences
        errors['observationDifferences']=len(differences)
    report['files'].sort(key=lambda p:p['file'])
    report['counts']=dict(counts)
    report['totals']=dict(totals)
    report['errorCounts']=dict(errors)
    report['passed']=not any(errors.values())
    write_report(args.output,report)
    print(json.dumps({k:report[k] for k in ('counts','totals','errorCounts','passed')},ensure_ascii=False),flush=True)
    return not report['passed']


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--browser',type=Path,help='Chromium executable (defaults to the Playwright-installed Chromium)')
    parser.add_argument('--exports-dir',type=Path,help='download each standalone HTML into its own new directory and test it offline')
    parser.add_argument('--expectations',type=Path,help='portable expected-case/geometry manifest from --save-expectations')
    parser.add_argument('--save-expectations',type=Path,help='write the expectations from the authored reference as JSON')
    parser.add_argument('--compare-report',type=Path,help='checked full browser report with original geometry counts and STEP file digests')
    parser.add_argument('--reference',type=Path,help='original authored unpacked catalog to compare every case ID and order')
    parser.add_argument('--only',nargs='*',default=[])
    parser.add_argument('--limit',type=int,default=0)
    parser.add_argument('--jobs',type=int,default=2)
    sys.exit(asyncio.run(run(parser.parse_args())))
