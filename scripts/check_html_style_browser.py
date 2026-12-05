"""Compare rendered course styles to the installed reference at two viewport sizes."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
BUILTIN=ROOT/"assets/builtin"
PROPERTIES={
    "body":("backgroundColor","color","fontFamily","fontSize","lineHeight"),
    ".course":("width","paddingLeft","paddingRight","paddingTop"),
    "h1":("fontSize","fontWeight","letterSpacing","lineHeight"),
    ".eyebrow":("color","fontSize","fontWeight"),
    ".chooser":("borderRadius","borderColor","backgroundColor","paddingLeft","display"),
    "selector":("borderRadius","borderColor","minHeight","fontSize","backgroundColor"),
    "next":("borderRadius","backgroundColor","color","minHeight","fontWeight"),
}


def signature(page,legacy):
    values={}
    for key,properties in PROPERTIES.items():
        selector={"selector":"#case-select" if legacy else ".chapter-selector", "next":"#case-next" if legacy else "#item-next"}.get(key,key)
        values[key]=page.locator(selector).first.evaluate(
            "(e,keys)=>keys.map(k=>getComputedStyle(e)[k])",list(properties))
    return values


def check(browser,width):
    page=browser.new_page(viewport={"width":width,"height":844})
    errors=[]
    page.on("pageerror",lambda error:errors.append(str(error)))
    page.goto((BUILTIN/"projection_teaching_ch3_ch4.html").as_uri())
    page.wait_for_function("document.querySelector('#case-select').options.length>0")
    expected=signature(page,True)
    for filename in ("projection_teaching_ch5_ch6.html","projection_textbook_cases_ch5_ch6.html","projection_tests_ch5_ch6.html"):
        page.goto((BUILTIN/filename).as_uri())
        page.locator("#item-next").wait_for()
        actual=signature(page,False)
        for key,reference in expected.items():
            if reference!=actual[key]:
                raise ValueError(f"{filename} at {width}px, {key}: {actual[key]} != {reference}")
        def no_overflow():
            if page.evaluate("document.documentElement.scrollWidth > innerWidth"):
                raise ValueError(f"{filename}: horizontal overflow at {width}px")
        no_overflow()
        chooser=page.locator(".chooser .chapter-selector").last
        before=chooser.input_value()
        page.locator("#item-next").click()
        if before==chooser.input_value():raise ValueError("Next item did not update the picker")
        page.locator("#item-prev").click()
        if before!=chooser.input_value():raise ValueError("Previous item did not restore the picker")
        if filename=="projection_teaching_ch5_ch6.html":
            page.locator("#tab-s").click()
            for i in range(6):
                page.locator("#section-select").select_option(str(i))
                if not page.locator("#section-body .score").inner_text():raise ValueError("Missing section test outcome")
            page.locator("#section-select").select_option(label="§5-4 组合体的尺寸标注")
            reading=page.locator("#section-body")
            if not all(term in reading.inner_text() for term in ("图 5-25","2×Ø7","基准")) or reading.locator("svg,canvas").count():
                raise ValueError("The textbook's dimension-reading section is missing or draws annotations")
            page.locator("#tab-g").click()
            page.locator("#graph-node").select_option("complex-scope")
            if "区分基本体" not in page.locator("#graph-info").inner_text():raise ValueError("Knowledge prerequisites missing")
            page.locator("#tab-m").click()
            stages=page.locator("#stage option")
            if stages.count()!=7:raise ValueError("The modeling course must show seven stages")
            shapes=[]
            for step in range(stages.count()):
                page.locator("#stage").select_option(str(step))
                views=page.locator("#stage-views figure")
                if views.count()!=4 or not page.locator("#cmd").inner_text().strip():
                    raise ValueError(f"Missing command or projection at modeling stage {step}")
                shapes.append(views.evaluate_all("(xs)=>xs.map(x=>[...x.querySelectorAll('polyline')].map(p=>p.getAttribute('points')).join('|')).join('/')"))
                if any(not paths for paths in shapes[-1].split('/')):raise ValueError("An intermediate view is empty")
            if len(set(shapes))!=len(shapes):raise ValueError("Two modeling stages use identical projections")
            if page.locator("#tab-d,#dimension-view").count():raise ValueError("Unexpected dimension drawing controls")
            no_overflow()
        elif filename=="projection_tests_ch5_ch6.html":
            picker=page.locator("#filter")
            for value in ("combo","叠加型","切割型","综合型","all"):
                picker.select_option(value)
                expected_ids=page.evaluate("f=>data.cases.filter(r=>f==='all'||(f==='combo'?r.family:r.family===f)).map(r=>r.id)",value)
                actual_ids=page.locator("#case option").evaluate_all("xs=>xs.map(x=>x.value)")
                if not expected_ids or actual_ids!=expected_ids or page.locator("#item-count").inner_text()!=f"1 / {len(expected_ids)}":
                    raise ValueError(f"Wrong case list or navigation count for {value}")
                if page.locator("#axis-views figure").count()!=2:raise ValueError("Missing axonometric view pair")
                if not page.locator("#hidden").is_visible():raise ValueError("The visibility control cannot be reached")
                original=page.locator("#orig-details")
                if (value!="all")!=bool(original.count()):raise ValueError(f"Wrong original-lesson entry for {value}")
                if page.locator("#dimension-view,#dim-select-0").count():raise ValueError("Unexpected dimension sheet in the catalog")
                no_overflow()
        else:
            for i in range(page.locator("#case option").count()):
                page.locator("#case").select_option(str(i))
                def run():
                    if page.locator("#case-body img,#case-body image").count():raise ValueError("Raster exercise")
                    if page.locator('[data-role="constructed"]').count():raise ValueError("Answer visible at start")
                    page.locator("#stroke").evaluate("e=>{e.value=e.max;e.dispatchEvent(new Event('input'))}")
                    strokes=page.locator('[data-role="constructed"]')
                    if not strokes.count():raise ValueError("Missing projected answer")
                    return strokes.evaluate_all("els=>els.map(e=>e.getAttribute('points')).join('|')")
                changed=False
                for target in page.locator("#target option").evaluate_all("items=>items.map(x=>x.value)"):
                    page.locator("#target").select_option(target)
                    page.locator("#variant").select_option("0");first=run()
                    page.locator("#variant").select_option("1")
                    changed |= run()!=first
                if not changed:raise ValueError("Parameter disconnected from all rendered target views")
                no_overflow()
    page.close()
    if errors:raise ValueError(errors)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser",help="Optional path to an installed Chromium executable")
    args=parser.parse_args()
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(executable_path=args.browser,headless=True,args=["--no-sandbox","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"])
        for width in (390,1280):
            check(browser,width)
            print(f"Matched the built-in course at {width}px")
        browser.close()
