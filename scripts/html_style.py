"""Validate final standalone drawing pages against the shipped visual templates."""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
import argparse
import importlib.util
from functools import lru_cache
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
BASES = {
    "course": ("assets/projection-course.html", "70736586d933d6fdf781f3c126118f2ff9ec835ed034620fe673f5b850e49b9d"),
    "lesson": ("assets/interactive-lesson.html", "9a363f9866003a8a07bd3c854edcae55acced5b3badff5d6d145051280824b50"),
    "hub": ("assets/builtin/index.html", "e002334a6ba67d040806a53dee23151d7bb99e63bef53292af6fc63a7d297481"),
}
SOURCE_TEMPLATES={"assets/projection-course.html","assets/interactive-lesson.html","assets/ch56-course.html"}
SHELL = {"course": {"course","course-header","eyebrow"}, "lesson": {"app","content","shell","drawing-card"},
         "hub": {"hub","intro","course-card"}}


@lru_cache(maxsize=None)
def _sibling(name):
    spec=importlib.util.spec_from_file_location("drawing_style_"+name, Path(__file__).with_name(name+".py"))
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class StylePage(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.styles = []
        self.in_style = False
        self.classes = set()
        self.main = set()
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        classes = set(values.get("class", "").split())
        self.classes.update(classes)
        if tag == "main":
            self.main.update(classes)
        if "style" in values or (tag=="link" and "stylesheet" in values.get("rel","").lower().split()):
            raise ValueError("课件风格不合格：发现内置模板以外的样式覆盖")
        if tag == "style":
            if any(key not in ("id","type") for key in values) or values.get("type","text/css")!="text/css":
                raise ValueError("课件风格不合格：样式未对所有屏幕生效")
            self.styles.append("")
            self.in_style=True

    def handle_data(self, value):
        if self.in_style:
            self.styles[-1]+=value

    def handle_endtag(self, tag):
        if tag=="style":
            self.styles[-1]=self.styles[-1].strip()
            self.in_style=False


@lru_cache(maxsize=None)
def base_style(role):
    name,digest=BASES[role]
    style,=StylePage((ROOT/name).read_text(encoding="utf-8")).styles
    if sha256(style.encode()).hexdigest()!=digest:
        raise ValueError("内置视觉基准发生变化，请先核对基准模板："+name)
    return style


@lru_cache(maxsize=1)
def chapter_components():
    layout=(ROOT/"assets/ch56-components.txt").read_text(encoding="utf-8").strip()
    if sha256(layout.encode()).hexdigest()!="1b1bcb4056abee7a85e69aebae1efd92cf3513b810e0068399d93d604769283d":
        raise ValueError("章节组件样式已变更，请先通过内置风格对照验收")
    select=re.search(r"#case-select \{([^}]+)\}",base_style("course"))[1].strip()
    cad=re.search(r"\.cad-host \{([^}]+)\}",base_style("lesson"))[1].strip()
    # Inside the stage card the viewport is in normal flow. The surface
    # paint, border and corner radii come directly from the lesson template.
    cad=cad.removeprefix("position: absolute;").strip()
    return layout.replace("__SELECT_DECLARATIONS__",select).replace("__CAD_SURFACE__",cad)


def validate_html(html, role=None):
    if re.search(r"<(?:img|image)\b|data:image/(?:png|jpeg|gif|webp|bmp|avif)",html,re.I):
        raise ValueError("作图须从几何与投影规则生成，课件不得嵌入截图")
    page=StylePage(html)
    if role is None:
        role=next((k for k,m in (("course","course"),("lesson","content"),("hub","hub")) if m in page.main),None)
        if role=="course" and len(page.styles)==2:
            role="chapter"
    if role not in (*BASES,"chapter"):
        raise ValueError("课件风格不合格：请选择内置课程、单题或学习入口模板")
    base="course" if role=="chapter" else role
    expected=[base_style(base)]
    if role=="chapter":
        expected.append(chapter_components())
    if (page.styles!=expected or not SHELL[base].issubset(page.classes)
            or {"course":"course","lesson":"content","hub":"hub"}[base] not in page.main):
        raise ValueError("课件风格不合格：请复用内置 "+base+" 模板的样式及页面结构")
    return role


def validate_deliverable(html):
    import base64, gzip, json
    builtin=_sibling("builtin_projection")
    _embedded_json,decode_case_document=builtin._embedded_json,builtin.decode_case_document
    role=validate_html(html)
    count=1
    if role=="course":
        for item in _embedded_json(html,"course-data")["cases"]:
            if item.get("document"):
                validate_html(decode_case_document(item),"lesson")
                count+=1
    if role=="chapter":
        payload=_embedded_json(html,"chapter-data")["payload"]
        data=json.loads(gzip.decompress(base64.b64decode(payload,validate=True)))
        for item in data.get("cases",[]):
            if item.get("original"):
                validate_html(gzip.decompress(base64.b64decode(item["original"],validate=True)).decode(),"lesson")
                count+=1
    return count


@lru_cache(maxsize=2)
def standalone_scripts(package):
    """Load the trusted JS used for a portable page, once per validation run."""
    from release_support import META, read_manifest
    from zipfile import ZipFile
    import tempfile
    names=("xz.js","catalog.js","geometry.js","engine.js","rule-runtime.js","rule-worker.js","data.js","open-course.js")
    base="assets/offline/"
    if (package/META).is_file():
        read_manifest(package)
        scripts=[(package/base/name).read_text(encoding="utf-8") for name in names]
    else:
        from release_zip import build
        with tempfile.TemporaryDirectory() as tmp:
            archive=Path(tmp)/"trusted.zip"
            build(package,archive)
            with ZipFile(archive) as z:
                scripts=[z.read(base+name).decode("utf-8") for name in names]
    # The browser serializes the two already compact JSON globals without whitespace.
    return [(name,(source.strip() if name in ("data.js","engine.js") else source))
            for name,source in zip(names,scripts)]


def style_document(path):
    from release_support import META, ROOT as package, original_tree, relative
    text=path.read_text(encoding="utf-8")
    if '<p id="loading" role="status">正在打开本地课件…</p>' not in text:
        return text
    key_match=re.search(r'<script(?: src="[^"]*/open-course\.js")? data-page="([^"]+)">',text)
    if not key_match:
        raise ValueError("离线课件入口缺少页面标识")
    key=relative(key_match[1])
    if key not in {p.relative_to(ROOT).as_posix() for folder in ("assets/builtin","examples")
                   for p in (ROOT/folder).glob("*.html")}:
        raise ValueError("未知离线课件："+key)
    if key_match[0].startswith('<script src='):
        physical=path.resolve()
        release=next((p for p in physical.parents if (p/META).is_file()),None)
        if release is None or physical!=release/key:
            raise ValueError("请从完整离线包中校验共享入口，或先导出独立 HTML")
        from release_zip import page_entry
        if text!=page_entry(key).decode("utf-8"):
            raise ValueError("共享入口文件与内置模板不一致")
        return (original_tree(release)/key).read_text(encoding="utf-8")
    scripts=[]
    for name,source in standalone_scripts(package):
        attr=' data-page="'+key+'"' if name=="open-course.js" else ''
        escaped=re.sub(r'</script',lambda _:'<'+chr(92)+'/script',source,flags=re.I)
        scripts.append('<script'+attr+'>'+escaped+'</script>')
    expected=('<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
              '<meta name="viewport" content="width=device-width,initial-scale=1">'
              '<title>机械制图学习助手</title><p id="loading" role="status">正在打开本地课件…</p>'
              +''.join(scripts)+'</html>')
    if text!=expected:
        raise ValueError("独立 HTML 与本版本离线导出模板或数据不一致")
    return (ROOT/key).read_text(encoding="utf-8")


def validate_files(paths):
    count=0
    for path in paths:
        try:
            count+=validate_deliverable(style_document(path))
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    return count


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pages",nargs="*",type=Path,help="HTML files or output directories. Default: installed pages and embedded lessons.")
    args=parser.parse_args()
    if args.pages:
        files=[p for path in args.pages for p in (sorted(path.rglob("*.html")) if path.is_dir() else [path])]
    else:
        inventory=_sibling("size_budget").measure_project(ROOT)["files"]
        files=[ROOT/r["path"] for r in inventory if r["path"].lower().endswith(".html") and r["path"] not in SOURCE_TEMPLATES]
    if not files:
        parser.error("No HTML pages found")
    print(f"HTML visual templates verified: {len(files)} files, {validate_files(files)} pages including embedded lessons")


if __name__=="__main__":
    main()
