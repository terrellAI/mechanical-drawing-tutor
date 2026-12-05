# 手机交互式机械制图课件

## 目录

- [交付与默认状态](#交付与默认状态)
- [苹果风格与手机优先](#苹果风格与手机优先)
- [图层开关](#图层开关)
- [逐笔投影语义](#逐笔投影语义)
- [数据结构与脚本](#数据结构与脚本)
- [受限学习模式](#受限学习模式)
- [交付验证](#交付验证)

## 交付与默认状态

完整补图、实体分析和制图课件默认交付一个可独立打开的 `.html` 文件。所有几何数据、SVG、样式和脚本内联；不通过 CDN、网络字体或 API 加载内容。建模及消隐在生成阶段完成，手机只显示和交互，无需安装 CAD 软件。

打开时停在作图起点：已知视图和右下角同一模型的消隐轴测参考已经显示，待补视图留空。辅助线开关默认开启，已画出的辅助线会保留。用户点击“开始作图”后逐笔播放；完整结果是主动跳转入口，不是默认首页。

题目需要的三个正投影视图和轴测始终放在同一张图纸上；常见组合是主视、俯视、左视，具体名称由题图决定。移除视图选择按钮，不随步骤自动切换视图、裁切或移动镜头。使用当前笔尖、源点高亮和短说明引导注意力。

哪些视图是已知、哪个需要补全，由技能先根据题图摆放、标注和对正关系自动判断；页面不要求用户选择。播放器以每个图元的图层、阶段和动作定义为准，不硬编码“主/俯视已知、左视待补”。识别与三种投影路线见 `projection-and-visibility.md`。

最终提供 HTML 文件的可打开链接。PNG、SVG、PDF只在用户需要时附加；不能用静态截图、代码片段或仅有说明的页面代替可操作的HTML。

## 苹果风格与手机优先

采用苹果官网式的克制设计：浅灰页面、白色绘图区、足够留白、清晰的系统字体和少量蓝色操作控件。黑色实体轮廓保持主体地位，辅助线用细蓝线，45°转向用橙色；不添加品牌商标或无关装饰。

移动端布局与交互要求：

- 按360与390像素竖屏检查，控件合理换行，页面不横向溢出。
- 正文及表单文字至少16像素；按钮和开关有效触控区至少44×44像素。
- 步骤导航便于拇指操作，预留手机底部安全区及内容空间，不遮挡绘图区。
- 默认四区全图，尽量扩大图纸，本笔说明紧邻绘图区；不提供单视图选择按钮。
- 提供播放/暂停、上一笔、下一笔、从头、完整结果、倍速和进度；作图阶段下拉可用于章节跳转。
- 暂停后可单指拖动、双指缩放、加减缩放和适应全图；重要功能不依赖鼠标悬停。
- 正投影的坐标、比例和相互关系始终一致。整体观察窗口变化不改变原几何。

四区图的右下保留三维线稿；45°转向线及其投影路径须与该区域分开。标签、点号和步骤解释不可遮住孔口、交线或台阶。文字说明和交互控件放在图外。

## 图层开关

辅助线开关统一控制 `construction` 与 `transfer` 两层，包括这些层中的点、点号和箭头。关闭时只去掉作图辅助内容，实体隐藏线、中心线和轮廓不受影响。

切换步骤时保持辅助线开关状态。开关不能只改按钮样式；实际图元的可见性必须随之变化。完整结果的实体线采用黑色，避免把答案颜色与辅助线开关混为一谈。

## 逐笔投影语义

普通三视图补全按 [投影作图约束](projection-construction-contract.md) 接入共享规划器和独立验证器。答案端点、曲线支撑、有限45°基线、传入—转向点—传出顺序均为生成与导出条件；只填写非空 `sources` 不构成有效依据。完整证明只进入 `full` 文件，只服务于答案的新增辅助动作随答案披露级别过滤。

`stage` 只划分教学章节；实际显隐和绘制长度由 `timeline.actions` 控制。按真实落笔顺序安排动作，每次只画一条路径：

1. 指出两个已知视图中的对应点或边，说明这笔要确定什么。
2. 传递待求点的第一个坐标，明确长度、高度或深度来自哪个已知视图。
3. 从另一个已知视图传递第二个坐标；需要深度转向时先到45°线，停笔。
4. 转向后继续投向待补区；不需要转向时直接投影，停笔。
5. 标出等高线与深度线的交会点，说明它对应哪个空间点。
6. 等所需端点都已确定后，再连接属于同一棱或轮廓的点。
7. 曲线先投影端点、极值点和多个一般点，再绘制满足原几何的曲线；判定显隐后逐笔画实线、虚线与中心线。

用移动笔尖和按弧长延长的线条模拟手绘，保留准确坐标、圆弧和线型。在找点、转向、交会、连线后留停顿，默认节奏应能跟画；说明写成“现在画什么，以及为什么”。不能用整体淡入、整阶段跳显或只播放最终曲线代替推导过程。

“下一笔”从当前未完成动作继续，画完这一笔并停下；“上一笔”回到对应起点以便重画。暂停后时间和笔尖应冻结，续播从同一位置继续。进度拖动必须恢复相应部分路径，不能提前显露未来轮廓；切换到后台时暂停。倍速只改变时间，不改变几何或顺序。

已知图线与完整模式的三维参考可作为未被动作引用的第0阶段图元持续显示；新增三维参考仍属于 `solution` 层。其他新增线、点和标签都要有明确的动作，不能在开始时直接出现。

## 数据结构与脚本

`scripts/drawing.py interactive_lesson` 使用 Python 标准库，将结构化课程导出为单文件HTML：

```python
from interactive_lesson import write_lesson

lesson = {
    "version": 1,
    "title": "三视图补全",
    "subtitle": "从已知投影定位缺失视图",
    "scene": {"version": 1, "title": "投影作图", "width": 1200,
              "height": 900, "elements": [
        {"id": "known-edge", "type": "polyline", "layer": "given",
         "view": "front", "stage": 0, "points": [[60, 80], [220, 80]]},
        {"id": "height-guide", "type": "polyline", "layer": "construction",
         "view": "front", "stage": 1, "points": [[220, 80], [480, 80]]}
    ]},
    "steps": [
        {"id": "known", "title": "已知条件", "description": "辨认视向与轮廓。",
         "stage": 0, "disclosure": "given"},
        {"id": "height", "title": "传递高度", "description": "从对应点水平引线。",
         "stage": 1, "disclosure": "construction"}
    ],
    "views": {"front": {"label": "主视", "bounds": [30, 30, 500, 350]}},
    "timeline": {"version": 1, "actions": [
        {"id": "read-edge", "stage": 0, "kind": "observe", "targets": [],
         "sources": ["known-edge"], "title": "找到已知高度",
         "description": "先观察这条已知水平边。", "duration_ms": 1000,
         "hold_ms": 500, "disclosure": "given"},
        {"id": "draw-height", "stage": 1, "kind": "draw",
         "targets": ["height-guide"], "sources": ["known-edge"],
         "title": "水平传递高度", "description": "从已知边右端水平引线，高度保持不变。",
         "duration_ms": 1800, "hold_ms": 600, "disclosure": "construction"}
    ]},
    "initial_stage": 0,
    "note": "无尺寸题图采用一致比例重建。"
}
# 此最小例子只演示已知边与高度辅助线；完整例子见随附示例脚本。
write_lesson(lesson, "/absolute/output/lesson.html", mode="construction")
```

`scene` 遵循 `scene-format.md`。图元的 `view` 指向所属视图区，正投影键接受 `front`、`rear`、`left`、`right`、`top`、`bottom`，另有 `iso`、`guide`。按识别结果只声明本题需要的视图，不因支持多个方向而新增无关视图。`views.bounds` 保留几何范围信息，页面不据此生成视图选择按钮或自动聚焦。`stage` 为非负整数，步骤和动作分别按它非递减排序。播放器初始时间固定为0；旧 `initial_stage` 不改变逐笔模式的初始画面。

动作契约：

- `draw` 恰好引用一个 `polyline` 或 `circle`，沿路径逐笔绘制。
- `mark` 引用点和文字，给出已确定的对应点和点名。
- `observe` 的 `targets` 为空，`sources` 非空，只提示当前已存在的内容。
- 动作 `stage` 必须与其目标图元相同；每个 `stage > 0` 图元恰好被一个动作覆盖，不能漏画或反复计算不同坐标。
- `sources` 只能引用持续显示的第0阶段图元，或前面动作已经完成的图元。高亮不得透露未来答案。
- `duration_ms` 为绘制/观察时间，`hold_ms` 为结束停顿；每笔标题和说明同步更新。

旧数据缺少 `timeline` 时，导出器可生成按阶段排序的兼容序列。正式教学页须显式编排真实投影顺序，不能把兼容排序当作完成了教学设计。

```bash
python scripts/drawing.py example_interactive_lesson --out /absolute/output/lesson.html
python scripts/drawing.py interactive_lesson /absolute/input/lesson.json --out /absolute/output/lesson.html
```

示例脚本以第26题既有耳板模型构造课件；这道题恰好是主/俯视已知、补左视，含真实的高度、深度和孔口取点辅助线。新题须重新识别视图摆放、判断已知/待补关系并分析几何与步骤，不能替换标题套用示例答案。

## 受限学习模式

`disclosure` 指出步骤和动作文字属于已知条件、辅助构造还是答案。`construction` 模式在生成HTML之前移除 `solution` 图元、答案步骤与答案动作；`exercise` 只保留题目已知内容。过滤后不能残留指向已删除图元的动作、源点引用和答案说明。完整答案不得以隐藏DOM、透明SVG、JSON数据或注释留在受限文件内。

`title`、`subtitle`、`note` 在所有模式中都会保留，只能写共有说明；答案解释须放在 `disclosure:"solution"` 的步骤里。`exercise` 保留 `given/center/note` 图元及 `given` 步骤；`answer` 保留 `given/solution/center/note` 图元，移除辅助图元及 `construction` 步骤。各模式的说明必须与保留的画面一致，不可引用已被移除的轴测图或答案。

用户只要下一步提示时，继续只回答当前一步；不为生成HTML额外展开完整答案。若用户要求受限交互页，阶段与可用控件仅覆盖已授权的内容，不能通过“完整结果”按钮恢复被排除的答案。

## 交付验证

检查每笔开始、50%进度和结束：线条端点必须按真实路径前进，部分线长介于0与全长之间，笔尖落在当前端点；虚线不能在播放中变成实线。对底座、孔和曲线各检查完整的取点至连线顺序，末帧须与可信最终投影一致。

在手机尺寸、触屏环境实际打开HTML并操作：暂停/续播、上一笔/下一笔、从头、完整结果、进度、倍速、辅助开关、拖动、双指缩放和适应全图。确认四视图同纸、无视图选择按钮、无自动镜头切换、脚本错误、外部请求或底部控件遮挡。

核对辅助线开关不改变实体线，步骤确实改变几何显示，三维预览与正投影来自同一模型。对受限版本检查文件内容，确认被排除的答案字符串和图元已删除。测试通过后再保存并交付HTML。

## 离线三维实体与 STEP

用户需要可操作三维时，把与二维投影**同一 BRep** 的模型交给 `step_export.py` 导出、回读核验，再将该 STEP 和报告嵌入课件。不要从四幅独立图片各自造模。完整模式的右下三维区默认浅蓝灰渐变背景、灰银着色与深色真实棱边，可切换线框；这里借用常见 CAD 视窗的视觉方式，不嵌入商业软件界面或商标。

```python
from step_export import export_step
from mesh_export import attach_step_model
from interactive_lesson import write_lesson

export_step(final_shape, "model.step", source_mode="proportional",
            assumptions=["原题无尺寸，数值为一致比例重建。"])
lesson = attach_step_model(lesson, "model.step")
write_lesson(lesson, "lesson.html", mode="full")
```

已有模型文件及相邻的 `model.step.validation.json` 时：

```bash
python scripts/drawing.py interactive_lesson lesson.json --out lesson.html --model-step model.step
```

用 `--step-validation` 指定其他报告路径。报告必须通过、SHA-256 与 STEP 字节一致。当前网格化依赖 CadQuery/OCP；导出 STEP 可使用 pythonocc-core 或 OCP。浏览器只接收预先生成的网格，不需要 Python、CAD 内核或联网加载。网格用于显示，投影答案和 STEP 几何继续来自精确 BRep。

### 交互与布局

- 右下三维区可以单指/鼠标左键旋转，双指同时平移和缩放；鼠标中键、右键或 Shift 拖动平移，滚轮缩放。
- 三维工具栏提供旋转、平移、加减缩放、适应、重置，以及主/后/左/右/俯/仰/等轴视向、正交/透视投影和着色带边/着色/线框显示。视向按钮只改变三维相机，不能切换或镜像二维图纸。
- “展开三维”把可操作模型放大到图纸下方；原纸面继续保留三正投影和轴测线稿。收回后回到右下区域。
- 三维区捕获自身触摸事件，不触发整纸拖动；开始手动操作模型时暂停作图，避免同时追踪两个动作。
- HTML 内嵌网格、拓扑边、脚本、样式和 STEP 字节。没有外部脚本、CDN、fetch、字体或模型文件请求。CSP 禁止网络连接。下载 STEP 使用内嵌字节生成本地 Blob。
- 只有 `full` 和 `answer` 模式序列化模型与 STEP。`construction` 和 `exercise` 在生成时删除整个 `model3d` 字段及附件字节，也不内嵌渲染脚本，不能只隐藏下载按钮。
- WebGL 不可用或上下文丢失时，恢复原 SVG 轴测参考，保留逐笔作图与 STEP 下载，并明确三维暂不可用；不留下空白三维区。

### 三维数据与验证

`mesh_export.mesh_from_shape` 从每个 BRep 面网格化，统一面朝向并按面内共享顶点平均法向；真实拓扑边单独采样，过滤周期面参数缝，不绘制三角网格边。`attach_step_model` 返回原课件的副本并添加 `model3d`。输入仍需明确毫米单位和 `dimensioned`/`proportional`；无尺寸来源的比例模型不能在文案中说成真实测量尺寸。

导出器验证网格有限坐标、法向、三角数、包围盒、STEP 文件名、字节数和哈希。必须检查实际输出中完整课件动作数量不变，禁用辅助线不影响实体隐藏线，改变三维视向不改变二维图形。运行：

```bash
python -m unittest discover -s scripts -p 'test_mesh_export.py'
python scripts/drawing.py test_cad_viewer.js
python scripts/drawing.py test_interactive_player.js
```

测试入口使用 `.js` 后缀；`scripts/package.json` 显式指定 CommonJS，保证 Node.js 的模块加载方式与原测试一致。

这些检查覆盖真实 BRep/网格与 JavaScript 控制逻辑，**不等于真实浏览器 GPU、手机排版或原生触控验收**。交付前有可用浏览器时，应再检查 375–390 像素宽度下的控件、渲染、下载、展开/收回、两指平移缩放及 WebGL 失败回退；环境没有浏览器时如实说明这一验证限制。
