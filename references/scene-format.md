# 场景格式与通用渲染器

## 目录

- [页面与图元](#页面与图元)
- [分层、线型与步骤](#分层线型与步骤)
- [导出](#导出)
- [字体与可选依赖](#字体与可选依赖)

`scripts/drawing.py render_scene` 只负责绘制已经确定的二维图元，不推断实体、不计算投影、不判定显隐。投影坐标、曲线采样、可见性和教学步骤必须先由外部分析确定；不能用渲染成功代替几何正确。

## 页面与图元

输入为 UTF-8 JSON：

```json
{
  "version": 1,
  "title": "投影取点练习",
  "width": 480,
  "height": 320,
  "elements": [
    {"id": "given-outline", "type": "polyline", "layer": "given", "points": [[30, 60], [190, 60], [190, 160], [30, 160], [30, 60]]},
    {"id": "axis", "type": "polyline", "layer": "center", "points": [[110, 40], [110, 180]], "line_type": "center"},
    {"id": "projector", "type": "polyline", "layer": "construction", "points": [[150, 160], [150, 260]], "stage": 1},
    {"id": "miter", "type": "polyline", "layer": "transfer", "points": [[290, 180], [390, 280]], "stage": 1},
    {"id": "answer-hole", "type": "circle", "layer": "solution", "center": [110, 110], "radius": 25, "line_type": "hidden", "stage": 2},
    {"id": "P", "type": "point", "layer": "construction", "at": [150, 260], "radius": 3, "opacity": 1, "stage": 1},
    {"id": "heading", "type": "text", "layer": "note", "at": [30, 24], "text": "由俯视图取点 P", "size": 18, "bold": true}
  ]
}
```

根字段 `version`、`title`、`width`、`height`、`elements` 都必填。版本必须为整数 `1`；宽高必须是有限正数。`title` 是文档标题元数据；要在页面上显示标题，应另外添加 `text` 图元。

坐标原点在页面左上，x 向右、y 向下。坐标、半径、字号和线宽都用页面像素单位。所有格式保留页面比例：PNG 按 96 dpi 输出；PDF 中一页面单位为 `72/96` 点。常用整数宽高可得到对应像素大小的 PNG。输入小数宽高时，位图尺寸受整像素限制；SVG/PDF 保留连续尺寸。

| 图元 `type` | 必填几何字段 | 其他字段及默认值 |
|---|---|---|
| `polyline` | `points: [[x,y], ...]`，至少两个点 | 无填充；闭合轮廓须把首点再写为末点。曲线须先采样为足够密的点。 |
| `circle` | `center: [x,y]`、`radius` | 无填充；半径必须为有限正数。 |
| `text` | `at: [x,y]`、`text` | `size:16`、`anchor:"start"`、`bold:false`、`rotation:0`。 |
| `point` | `at: [x,y]` | 实心圆点；`radius:3`，必须为有限正数。 |

每个图元都必须有唯一、非空且不含空白字符的字符串 `id`，以及合法的 `layer`。数组顺序就是绘制顺序，后写的图元可覆盖先写的图元。文字默认无底色；不要用白色遮罩替代正确的断线或显隐计算。

`text.at` 是文字的垂直中心位置；SVG 使用 `dominant-baseline="central"`，PNG/PDF 使用居中对齐。`anchor` 可为 `start`、`middle`、`end`，分别表示横向左对齐、居中、右对齐。`rotation` 为顺时针角度，绕 `at` 旋转。换行符可用于简短多行注释；若需要精确控制每行位置，请分别建立文字图元。文字作为普通文字处理，`$` 不启用数学排版。

## 分层、线型与步骤

| `layer` | 用途 | 默认颜色 | 默认线宽 | 默认不透明度 |
|---|---|---|---:|---:|
| `given` | 已知轮廓 | `#202b33` | 2.0 | 1.0 |
| `construction` | 投影、辅助取点 | `#1489ad` | 0.8 | 0.50 |
| `transfer` | 45° 转向线 | `#c47a16` | 1.0 | 0.90 |
| `solution` | 补全轮廓、相贯线、答案标签 | `#d64337` | 2.2 | 1.0 |
| `center` | 中心线 | `#73869a` | 0.8 | 0.85 |
| `note` | 各版本均可显示的说明 | `#374655` | 1.0 | 1.0 |

可用 `color`、`width`、`opacity` 覆盖默认值。颜色仅接受 `#RGB` 或 `#RRGGBB`；不接受脚本、外部资源或 CSS paint URL。线宽为有限正数，不透明度在 `[0,1]` 内。

线图元可指定 `line_type`：`visible` 实线、`hidden` 虚线、`center` 细点划线。`center` 层默认用 `center` 线型，其他层默认 `visible`。虚线与点划线仅改变画法，不承担显隐判断。

`stage` 是非负整数，省略为 `0`。未传导出参数 `stage` 时显示所有步骤；指定 `stage=n` 后只绘制 `stage<=n` 的图元。模式过滤和步骤过滤同时生效。

| 模式 | 实际保留的图层 |
|---|---|
| `full` | 全部 |
| `construction` | `given, construction, transfer, center, note` |
| `answer` | `given, solution, center, note` |
| `exercise` | `given, center, note` |

被过滤的图元在序列化前删除；其坐标、标签、ID 不写入 SVG，也不隐藏在注释或元数据中。所有答案提示、答案点名和答案说明都应归入 `solution`，不要放进共用的 `note` 或根 `title`。渲染器不能识别被错误标成通用说明的答案文本。

## 导出

从技能目录运行：

```bash
python scripts/drawing.py render_scene scene.json --out output/lesson --mode full --formats svg,png,pdf
python scripts/drawing.py render_scene scene.json --out output/step1 --mode construction --stage 1 --formats svg,png
python scripts/drawing.py render_scene scene.json --out output/exercise --mode exercise --formats svg
python scripts/drawing.py render_scene scene.json --out output/answer --mode answer --formats pdf
```

Python 调用（把技能的 `scripts` 目录加入模块搜索路径后）：

```python
from render_scene import render

paths = render(scene_dict, "output/lesson", mode="full",
               formats=("svg", "png", "pdf"), stage=None)
```

返回生成文件的路径字符串列表，顺序与去重后的 `formats` 一致。文件扩展名追加到 `out_prefix` 后。无效场景或选项抛出 `ValueError`；缺少可选导出依赖抛出 `RuntimeError`；CLI 打印明确错误并返回非零退出码。整个场景先校验，包含当前模式排除的图元。NaN、Infinity、重复 ID、非法层/线型、非正半径、错误画布尺寸等都会被拒绝。一次导出的格式全部生成成功后才替换目标文件。

## 字体与可选依赖

SVG 由 Python 标准库生成，无需 matplotlib 或 fontTools；可以使用 `python -S scripts/drawing.py render_scene ... --formats svg` 验证这条路径。字体发现优先用系统 fontconfig，缺少 fontconfig 时扫描常见系统字体目录，并用标准库检查字体 Unicode 字符表。

PNG/PDF 需要 `matplotlib`；有文字时还需要 `fonttools`。系统须有覆盖实际用字的字体，中文可使用 **Noto Sans CJK SC**。每个字重使用一款覆盖该组文字的字体，缺字会报出 Unicode 码点，不会静默输出方框。

PDF 不直接嵌入 CFF 格式的 CJK TTC。`font_support.py` 从系统字体提取实际用字，用 `FontBuilder` 和 `Cu2QuPen` 转为临时 TrueType 子集，再以 PDF Type 42 嵌入，使中文保持可复制。子集另包含 matplotlib 行高度量所需的 `l`、`p` 和空格。临时文件随本次导出清理，不随技能打包，也不依赖预制字体或固定工作区路径。SVG 保留文字，其查看设备仍需安装对应字体或合适的替代字体。

可通过环境变量指定字体文件：`MECHANICAL_DRAWING_FONT`（常规）、`MECHANICAL_DRAWING_FONT_BOLD`（粗体）、`MECHANICAL_DRAWING_FONT_INDEX`（TTC 字体序号，默认 `0`）。未单独指定粗体文件时，显式指定的常规文件也用于粗体请求；需要真实粗体轮廓时应提供粗体文件。

测试命令：

```bash
python -m unittest discover -s scripts -p 'test_*.py' -v
```

渲染测试检查模式与步骤过滤不泄漏答案、数值和结构校验、XML 转义、纯标准库 SVG、PNG 实际尺寸及圆形比例、中文 PDF 文本提取和缺字报错。PNG/PDF 测试需可选依赖；PDF 文本提取优先用 `pdftotext`，没有该命令时使用 `pypdf`。
