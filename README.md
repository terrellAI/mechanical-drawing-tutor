# 机械制图学习助手

**机械专业，也要跟上 AI 时代。**

看懂二维图对应的三维模型，知道辅助线从哪里来，再一笔一笔跟着画。

`mechanical-drawing-tutor` 是面向机械制图、工程制图和画法几何学习的 AI Skill。它指导支持 `SKILL.md` 的 AI 工具读题、建立几何模型、解释投影关系，并生成可在手机上查看的单文件 HTML 课件。

## 内置离线功能：安装后直接打开

[打开学习入口](assets/builtin/index.html) · [第3—4章投影教学](assets/builtin/projection_teaching_ch3_ch4.html) · [20个复杂模型测试](assets/builtin/projection_test_cases_20.html)

这两份HTML随技能安装，是可独立使用的成品。基础教学含36单元；复杂模型测试含12个教材结构和8个Skill模型。下载或复制后直接用浏览器打开，逐笔播放、模型切换、三维操作及现成STEP下载不依赖AI调用、Python、CAD软件、服务器或网络。GitHub页面只显示源码时，下载HTML后打开即可。

安装完成后先检查两份文件：已有就给直接入口；如果缺少其中一份或两份，提示用户是否先生成缺失文件。只有补齐内容或创建新题时才需要生成环境，查看课件无需配置环境。

**免费下载 · 免费技术支持**

[下载完整仓库 ZIP](https://github.com/terrellAI/mechanical-drawing-tutor/archive/refs/heads/main.zip) · [三筋支架交互示例](examples/three-rib-bracket.html) · [安装说明](references/runtime-setup.md) · [反馈问题](https://github.com/terrellAI/mechanical-drawing-tutor/issues)

## 它能帮你解决什么问题？

| 学习时卡住的地方 | 这个 Skill 的做法 |
| --- | --- |
| 看着两幅二维图，想不出零件的样子 | 用同一模型生成三视图和可旋转三维，对照孔、槽、台阶与加强筋的位置。 |
| 知道“长对正、高平齐、宽相等”，还是不会下笔 | 展示取点、传递坐标、必要的 45° 转向、交会和连线过程。 |
| 答案只有最后的轮廓，不知道中间怎么画 | 按真实路径逐笔绘制，支持暂停、上一笔、下一笔、倍速和进度回看。 |
| 实线、虚线和中心线容易混淆 | 结合视向与遮挡关系解释线型，辅助线可单独开关。 |
| 做完题不能及时核对 | 将自己的作图与投影视图、交互三维及导出的 STEP 对照，定位需要复查的点和线。 |
| 想先独立练习，不想直接看到答案 | 可要求只提示一步、只给辅助线或生成不含答案的练习版本。 |

## 课件长什么样？

默认在同一张图纸上保留三幅正投影视图和右下角三维模型，不需要来回切换二维视图。已知图线先显示，待补部分从起点逐笔画出。

- **投影过程**：源点高亮、辅助线延长、交点标注、轮廓连线和显隐判断。
- **跟画控制**：播放、暂停、逐笔前后、重播、倍速、进度和完整结果。
- **辅助线**：默认保留，可随时关闭；实体虚线和中心线继续显示。
- **三维操作**：旋转、平移、缩放、适应全图、七个常用视向、正交/透视切换。
- **三维显示**：银灰着色带边线、着色、线框；采用常见 CAD 视窗风格。
- **离线查看**：图形、数据、渲染代码和对应 STEP 附件内嵌于一个 HTML，不依赖 CDN 或旁边的模型文件。

三维窗口参考常见 UG/NX 视窗的视觉习惯；它不是 Siemens NX，也不提供 NX 的完整建模功能。

## 先试一下，不必先安装 CAD 库

打开 [三筋支架示例文件](examples/three-rib-bracket.html)，下载原始 HTML 后，用现代浏览器打开。

1. 点击“开始作图”，观察一个点的完整投影路线。
2. 暂停后在纸上跟画；用“下一笔”控制节奏。
3. 关闭辅助线，看清实体图线，再打开复查来源。
4. 转动右下角三维模型，对照不同视向；需要时下载内嵌 STEP，在 CAD 中查看。

GitHub 的文件预览页显示的是 HTML 源码，需要下载后打开才能交互。**只查看已经生成的课件，无需安装 Python、CadQuery、pythonocc 或 Node。** 实际三维显示、触摸和下载行为仍取决于浏览器支持。

## 安装 Skill

### 1. 下载完整文件夹

使用上方 ZIP 下载入口并解压，或运行：

```bash
git clone https://github.com/terrellAI/mechanical-drawing-tutor.git
```

保留 `SKILL.md`、`scripts/`、`references/`、`assets/` 和 `agents/` 的相对位置。只复制 `SKILL.md` 会丢失生成课件所需的脚本和模板。

### 2. 在 AI 工具中启用

将完整文件夹放入所用 AI 工具要求的技能目录，并按该工具的方式加载或启用。不同工具的安装入口不同；把 ZIP 解压到任意文件夹，并不代表已经启用了 Skill。

支持按名称调用的工具可以使用 `$mechanical-drawing-tutor`。如果工具不支持 Skill，需要采用该工具支持的工作流，不能仅上传一个 ZIP 就假定安装完成。

### 3. 要生成新课件，再配置 Python 环境

推荐使用独立的 **Python 3.12** 环境，并按 [完整安装与排错说明](references/runtime-setup.md) 操作。以下命令在仓库根目录执行。

**Windows PowerShell：**

```powershell
py -3.12 -m venv .venv
$DrawingPython = Join-Path (Get-Location).Path '.venv\Scripts\python.exe'
& $DrawingPython -m pip install -r requirements.txt
& $DrawingPython -m pip check
& $DrawingPython scripts/check_environment.py --require cad --require step --json output/environment.json
& $DrawingPython scripts/verify_installation.py --out output/installation-check
```

无需执行 `Activate.ps1` 或修改执行策略。后续继续用 `& $DrawingPython` 调用同一环境。

**Linux / macOS：**

```bash
python3.12 -m venv .venv
DRAWING_PYTHON="$PWD/.venv/bin/python"
"$DRAWING_PYTHON" -m pip install -r requirements.txt
"$DRAWING_PYTHON" -m pip check
"$DRAWING_PYTHON" scripts/check_environment.py --require cad --require step --json output/environment.json
"$DRAWING_PYTHON" scripts/verify_installation.py --out output/installation-check
```

自检会实际建模、投影并导出回读 STEP。完整验收会生成交互课件和受限练习版本；需要额外检查 PNG/PDF 时，在验收命令后加 `--with-raster`，并确保系统有合适的中文字体。

## 第一次使用，可以这样提问

安装成功以及每次新的用户级调用时，先检查两份内置HTML。已有时给直接打开或导出入口；缺失时明确列出文件，并提示是否先生成。可以先查看两份、只选一份或直接处理当前任务，同一任务保留已作出的选择。安装成功后还会用实际测试模型给出补图、辅助线、分步提示、作业检查、变体练习和STEP导出的可复制示例；这些是可选AI用法，不影响内置课件独立运行。

### 第3—4章基础投影课件

```text
先输出第3—4章的基本投影原理教学 HTML，
再输出带下拉列表的20个复杂模型测试 HTML，
使用教材复杂截交/相贯结构及skill已有复杂模型。
点、直线和零厚度平面也需要可旋转的真实三维图。
```

也可在已配置好运行环境后直接执行：

```bash
python scripts/projection_teaching.py --out output/projection-foundations
```

生成 `projection_teaching_ch3_ch4.html`（36个基础教学单元）和 `projection_test_cases_20.html`（20个复杂模型，含逐例用法）。每个文件可独立离线打开；坐标与默认视角沿用原课件，不另加翻转。课程内容、教材页码、适用条件与核验方法见[生成说明](references/projection-teaching.md)、[第3—4章规则](references/projection-chapters-3-4.md)和[复杂模型目录与调用示例](references/complex-model-tests.md)。

### 上传具体题图

上传清晰题图后，复制下面一段给已启用 Skill 的 AI 工具：

```text
请用 $mechanical-drawing-tutor 帮我学习这道视图补全题。
先根据题图的摆放、标注和投影关系识别已知视图与待补视图。
生成手机可查看的单文件 HTML，四幅视图始终同纸展示。
请从已知图线开始，逐笔演示取点、传递、交会和连线过程，
保留可开关的辅助线，支持暂停和逐笔跟画。
右下角放同源的可旋转三维模型，并提供核验后的 STEP 下载。
如果没有尺寸，请明确比例假设；有歧义时先解释清楚。
```

也可以按自己的学习进度调整要求：

- **刚开始学投影**：“先只讲一个角点怎么从已知两图投影到待补视图，等我画完再继续。”
- **独立做题**：“只保留必要辅助线，不要给补全轮廓、完整三维或 STEP 答案。”
- **检查作业**：“区分题目原线和我补画的线，逐条解释错在哪里、应该怎样改。”
- **已有 STEP**：“用这个实体生成三视图，解释孔槽在不同视向下的可见性。”
- **考前复习**：“围绕我刚才画错的知识点，再出一道同类练习，先不给答案。”

## CadQuery/OCP 和 pythonocc 怎么选？

**普通使用先装 `requirements.txt`。主流程已经支持 STEP，无需再装 pythonocc。**

| 路线 | 作用 |
| --- | --- |
| CadQuery + OCP | 主流程建模、三视图消隐、三维网格、STEP 导出与回读核验。 |
| pythonocc-core / `OCC.Core` | 独立可选后端，适合已有 pythonocc 代码或明确要求该绑定的场景。 |
| Python 标准库 | 从已经准备好的场景 JSON 导出基础离线 HTML。 |

OCP 对应的分发包是 **`cadquery-ocp`**，不要用名字相似的 `ocp` 包替代。pythonocc 使用独立 conda 环境安装，具体命令见 [pythonocc 安装说明](references/runtime-setup.md#pythonocc-独立环境)。

两种绑定的对象不能直接混传。pythonocc 生成的 STEP 可以交给 CadQuery/OCP 环境回读，再生成投影和三维网格。明确要求 pythonocc 时，需单独执行 `check_environment.py --require pythonocc`；OCP 自检通过不代表 pythonocc 已安装。

## 示例与源码入口

| 文件 | 用途 |
| --- | --- |
| [SKILL.md](SKILL.md) | AI 的读题、建模、教学和交付规范。 |
| [runtime-setup.md](references/runtime-setup.md) | 依赖安装、环境自检与故障排查。 |
| [projection-and-visibility.md](references/projection-and-visibility.md) | 投影对应、深度传递与显隐判断。 |
| [interactive-lessons.md](references/interactive-lessons.md) | 四图同纸、逐笔播放和手机交互要求。 |
| [cad-step-workflow.md](references/cad-step-workflow.md) | BRep、STEP 导出回读与后端交换。 |
| [example_interactive_lesson.py](scripts/example_interactive_lesson.py) | 生成圆头耳板示例课件，内嵌三维与 STEP。 |
| [four_view_sheet.py](scripts/four_view_sheet.py) | 从已有 STEP 或示例模型生成四区投影视图。 |
| [example_lessons.py](scripts/example_lessons.py) | 台阶组合体、典型相贯和切口四棱锥解析示例。 |

例如，配置好环境后，用该环境的 Python 运行：

```bash
python scripts/example_interactive_lesson.py --out output/ear-bracket.html
python scripts/four_view_sheet.py --step /absolute/path/to/model.step --out output/model-views
```

第一条生成的是随附圆头耳板示例，不是任意题图自动重建。新题需要重新读取条件、建立几何并判断显隐。

## 能力边界与验证范围

Skill 引导 AI 理解题目并组织学习过程；随附脚本处理已经明确结构和尺寸或比例的几何。它不是任意照片到复杂 CAD 的全自动重建器。

- 视图名称与投影法以题目为准，结合摆放及对正关系判断，不固定为“主视图＋俯视图”。
- 两视图可能不能唯一确定内部结构；缺少尺寸时只能做比例重建，不能将照片像素当成制造尺寸。
- STEP 回读检查合法性、实体数、体积、包围盒和单位；这些检查不能证明题目答案或工程设计一定正确。
- STEP 保留实体几何，不承诺恢复原 CAD 的草图约束或特征树。
- [已记录的安装验证](references/runtime-setup.md#本次验证范围与常见失败)覆盖 Linux x86_64 的独立 pip 与 conda 环境。Windows/macOS 安装步骤已提供，但没有这两个平台的实机验证。
- 脚本验收不等于真实手机浏览器验收。WebGL、触摸手势、显示和下载行为应在实际设备上检查。

## 免费技术支持

安装或使用遇到问题，可以在 [GitHub Issues](https://github.com/terrellAI/mechanical-drawing-tutor/issues) 提交反馈。请写明操作系统、Python 版本、执行的命令和完整错误信息；提供截图时遮住个人信息、令牌和无关文件路径。

第三方库安装失败，也可以在小红书对应笔记的评论区回复，获取安装包帮助。只想先体验学习效果，直接下载示例 HTML 即可。

希望这个工具能让学弟学妹少一些“看不懂就只能硬猜”的挫败感，多一些看得见、跟得上、能够自己核对的学习过程。
