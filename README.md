# 机械制图学习助手

**机械专业，也要跟上 AI 时代。**

看懂二维图对应的三维模型，知道辅助线从哪里来，再一笔一笔跟着画。

`mechanical-drawing-tutor` 是面向机械制图、工程制图和画法几何学习的 AI Skill。它指导支持 `SKILL.md` 的 AI 工具读题、建立几何模型、解释投影关系，并生成可在手机上查看的单文件 HTML 课件。

发行版本 **v1.0.5**，课件内容版本 `2026.12.04-projection.17`。安装成功时会显示作者的小红书 ID 和关注提示。课件沿用统一投影作图约束：45°传递、端点定位、曲线支撑、作图先后及同源几何在生成和发布时验证。保留三个独立完整课程HTML及全部124个案例，兼容小红书资源格式；项目总文件夹不超过30MB，每个文件严格小于10MB。查看和使用均可离线完成，固定课程的本地生成同样不调用 AI。

在原理与建模课件打开「知识图谱」可查规则及先修关系，「第 5 章逐节研究与测试」按教材六节组织证据。求解按几何和目标选择规则。10 道编号例题均由参数实体、同源投影和可执行作图步骤生成；变式改变参数后重新投影。组合体回归仅收录多特征复杂实体，点线面保留双轴测。


所有新生成的 HTML 都复用对应的内置页面样式。交付时可用 `python -S scripts/drawing.py html_style 文件.html` 核对成品，详情见 [HTML 风格强约束](SKILL.md#强约束--所有-html-统一使用内置课件风格)。

[打开组合体投影逐笔练习](examples/composite-study.html) · 单文件离线 HTML，含 11 个组合体、44 组练习。每题可从轴测图画三视图，或从两张已知视图补主、俯、左视图。当前版本输出无尺寸标注的成图。


发布目录的制图命令统一使用 `python scripts/drawing.py 工具名 [参数]`。`--list` 可列出工具。`python scripts/drawing.py test-python` 运行 Python 测试，`node scripts/test_suite.js` 运行 JavaScript 测试。Python 模块和测试按原文件名集中在可读的 `scripts/modules.py`，Node 测试集中在可读的 `scripts/test_suite.js`。新增模块和测试自动合入对应文件。运行时按需在系统临时目录恢复模块、核验 SHA-256，保留原模块命名空间及源文件行号。需要原有脚本路径或单独修改模块时，运行 `python -B -S scripts/release_support.py --restore 新目录` 后在新目录操作。直接浏览内置 HTML 无需执行脚本。

## 成功后自动在浏览器中打开 HTML

每次面向用户的任务成功完成后，主动调用浏览器打开一个页面。首次安装、重新安装和更新自检通过时，打开实际安装目录的 `assets/builtin/index.html`。生成课件、答案或练习时打开本次交付的主 HTML；多个输出优先打开该批次的总入口，没有新总入口时打开第一个主课件。一次只开一页。纯问答或其他没有生成 HTML 的任务完成后打开内置首页。用户指定页面或要求本次不打开时遵照其选择。

统一命令行默认在成功退出后发起一次浏览器请求；已由命令发起时，助手无需再次打开。多步任务给中间命令加前置 `--no-open`，由最后一次交付负责打开。任务整体失败时只报告失败原因。对话生成的 HTML、无命令输出的任务和跨设备交付，由助手在结束前调用用户侧浏览器或宿主预览打开本次可访问的入口。桌面可执行 `python scripts/drawing.py open-html [HTML路径]`，省略路径会打开内置首页。云端执行机与用户设备分离时，应使用宿主提供的私有可访问预览；若浏览器未接受或宿主不支持，给出可打开的交付链接并说明实际结果。自动化回归设置 `MECHANICAL_DRAWING_NO_BROWSER=1`。


## 第 5、6 章

[作图原理与 AutoCAD 三维建模](assets/builtin/projection_teaching_ch5_ch6.html) · [10 道带教材解图的编号例题](assets/builtin/projection_textbook_cases_ch5_ch6.html) · [轴测图与组合体投影测试](assets/builtin/projection_tests_ch5_ch6.html)

第 5 章覆盖组合体三视图、形体构思、§5-4 尺寸标注原理及 CAD 出图，第 6 章覆盖正等测、斜二测和同一实体的轴测投影。测试课可筛选三种组合形式，核对源模型、轮廓与显隐。使用方法和尺寸依据见[作图规则](references/ch56-drawing-rules.md)。

## 内置离线功能：安装后直接打开

[打开学习入口](assets/builtin/index.html) · [第3—4章投影教学](assets/builtin/projection_teaching_ch3_ch4.html) · [教材完整例题与方法](assets/builtin/projection_textbook_cases_ch3_ch4.html) · [20个复杂模型测试](assets/builtin/projection_test_cases_20.html)

三类课程随技能安装，直接打开即可学习：

| 课件 | 内容 | 文件 |
| --- | --- | --- |
| 基础投影教学 | 原有36个知识点单元，包含真实点、直线和零厚度平面三维。 | 1个完整HTML，内含全部36个单元 |
| 教材完整例题与方法 | 40道完整编号例题＋28组补充方法，共68个任务族。 | 1个完整HTML，内含全部68项目录 |
| 复杂模型测试 | 原有20个复杂实体：12个教材结构、8个Skill模型。 | 1个完整HTML，内含全部20项下拉列表 |

下载或复制后直接用浏览器打开，逐笔播放、案例切换、三维操作及已附STEP下载均不依赖AI调用、Python、CAD软件、服务器或网络。GitHub页面只显示源码时，下载对应HTML后打开即可。教材例题与复杂模型各自有独立入口，新增基础题不会替代20个复杂实体。

**每个交付文件必须严格小于10MB（10,000,000字节）；项目安装/发布目录的全部交付文件合计不超过30MB（30,000,000字节）。** 每个课程HTML保留所属课程的完整目录、三维、逐笔过程和已附STEP，可独立离线使用，无需相邻分册。三个课程保持拆分前的文件名与划分：

| 文件 | 内嵌案例 | 本版实际大小 |
| --- | --- | ---: |
| [projection_teaching_ch3_ch4.html](assets/builtin/projection_teaching_ch3_ch4.html) | 教学单元1—36 | 2,196,244字节 |
| [projection_textbook_cases_ch3_ch4.html](assets/builtin/projection_textbook_cases_ch3_ch4.html) | 教材目录1—68：第3章与第4章全部任务族 | 5,833,135字节 |
| [projection_test_cases_20.html](assets/builtin/projection_test_cases_20.html) | 复杂模型1—20：12个教材模型与8个Skill模型 | 2,899,540字节 |

安装完成及每次新的用户级调用时先检查三个完整课程HTML和校验清单：完整就给直接入口；缺失则列出具体文件，未授权补齐时提示是否补齐。本轮已明确请求打开、导出或生成的，直接执行，不重复询问。固定课程由已安装依赖环境中的本地程序生成，不调用AI、在线API或CDN；查看成品无需配置生成环境。

若要用标准库脚本导出副本：

```bash
python -S scripts/drawing.py size_budget --root . --json
python -S scripts/drawing.py builtin_projection --status
python -S scripts/drawing.py builtin_projection --out output/courses --edition all
python -S scripts/drawing.py builtin_projection --out output/textbook --edition textbook
```

`all`导出三个完整课程HTML；`textbook`导出教材一个HTML。不传`--edition`或使用`both`继续选择原36教学与20复杂模型两个HTML。也可直接通过文件管理器复制需要的课程，无需Python；保留`index.html`与三个课程文件的相对位置即可使用统一入口。

### 项目体积与交付检查

两项预算按实际文件字节统计，不能用ZIP大小代替目录总量。源码、测试、文档、示例、全部HTML和其他资源都计入；仅排除`.git`版本历史和明确不随包交付的开发缓存、虚拟环境、`node_modules`，不得通过忽略交付文件来达标。生成后、导出前和发布前，必须运行`python -S scripts/drawing.py size_budget --root . --json`，并复核最终交付目录。

课程文档使用无损内嵌压缩，选题时按需恢复；压缩/解压不改变文档、三维、逐笔、换面与STEP数据。修改生成器后重新生成课程并核验构造证书。原生浏览器解码与内嵌pako回退均无需下载，不改变直接打开HTML的使用方式。

单文件达到或超过10,000,000字节时，报告具体文件与实际大小，提示按完整案例或连贯教学阶段拆分。总文件夹超过30,000,000字节时，报告实际总量与超出量，先去重、无损压缩或清理已确认可重建且不交付的开发产物；只拆分不能降低总量，不能删教学内容或降三维精度。已获相应处理授权时直接完成优化与复核。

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
| 换面后不清楚新轴、量距和回传的关系 | 在二维逐点作图，并在三维看到真实新面立起、投射和每轮结果；支持选轮及重放。 |

## 课件长什么样？

补视图任务默认在同一张图纸上保留三幅正投影视图和右下角三维模型。教材例题按题设使用两面、三面或新增换面图；已知图线先显示，待求部分按解答依赖逐笔出现。

- **投影过程**：源点高亮、辅助线延长、交点标注、轮廓连线和显隐判断。
- **跟画控制**：播放、暂停、逐笔前后、重播、倍速、进度和完整结果。
- **辅助线**：默认保留，可随时关闭；实体虚线和中心线继续显示。
- **三维操作**：旋转、平移、缩放、适应全图、七个常用视向、正交/透视切换。
- **三维显示**：银灰着色带边线、着色、线框；采用常见 CAD 视窗风格。
- **离线查看**：每个课程的图形、数据、渲染代码和对应 STEP 附件内嵌于该课程 HTML；每个文件严格小于10MB、项目总量不超过30MB，不依赖 CDN 或旁边的模型文件。
- **教材核对**：题号、图号、印刷页、已知条件、作图步骤、可展开答案和几何核验随例显示。
- **逐次换面**：选择每轮三维结果，重放真实新面立起与投射；二维保留显式投影轴、逐点有向量距及逆传。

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

### 经小红书上传或下载

本次观察到的旧版上传包由107个文件变成93个：除了7个`.cjs`，还遗漏许可证、三筋支架源STEP等7个资源。它能打开已有课程，但完整课程生成所需的文件不齐全。本版把7个开发测试改为`.js`，并用JSON资源包保存其余被过滤资源。

**小红书格式是开发与发布的强制约束：最终上传目录仅使用已验证的`.md`、`.py`、`.js`、`.json`、`.html`、`.txt`六类后缀。** 必要资源必须在允许格式中完整保存并由代码确定性读取，不能静默删除。GitHub可保留7个原始资源用于维护，发布时统一生成专用目录；不规定未经验证的文件数量上限。

请重新下载本版完整源码，在根目录执行以下命令，将目标路径替换为源码目录之外的位置，再上传导出目录：

```bash
python -S scripts/portable_resources.py --check
python -S scripts/portable_resources.py --export-xiaohongshu /absolute/output/mechanical-drawing-tutor-xiaohongshu
```

7个可能被过滤的原始资源完整保存在JSON中。上传前、上传后按导出命令实际报告的`file_count`及文件清单核对，不能只以“上传成功”判断完整性；文件数量随源码与测试更新，不把某版文件数当作平台上限。

核对实际上传目录中包含以下三个文件及更新后的生成脚本：

- `assets/portable-resources.json`：无损保存7个原始资源，逐项记录大小和SHA-256。
- `scripts/portable_resources.py`：标准库读取、校验与恢复工具。
- `scripts/package.json`：以`"type": "commonjs"`保持7份`.js`开发测试原来的模块运行方式。

课程生成器自动读取原文件或资源包中的许可证和STEP。上传前必须在导出目录中运行`--check`与安装自检，复核后缀、资源、完整课程封装、源模型读取及两项体积限制。查看已有HTML不需要恢复资源；首次从小红书安装、需要原始目录结构及教材参考图时，在技能根目录运行：

```bash
python -S scripts/portable_resources.py --check
python -S scripts/portable_resources.py --restore
python -S scripts/portable_resources.py --check
python -S scripts/drawing.py size_budget --root . --json
python -S scripts/verify_installation.py --builtin-only --out /absolute/output/installation-check
```

恢复只补缺失文件，保留已经存在的原文件及用户修改；字节、校验值或目录预算不符时报告原因。恢复出的原始文件用于本地工作，再次发布仍运行`--export-xiaohongshu`生成符合白名单的目录。资源检查、恢复及课程生成均不需要AI补写资源。JavaScript 开发测试以可读的 `scripts/test_suite.js` 合并随包提供，不装入资源包；运行它们需要Node和相应测试依赖。它们与面向学习者的20个模型测试案例是不同内容，查看课程仍无需Node。

维护者修改这些原始资源或版本、平台配置后，须在完整源树中运行`python -S scripts/portable_resources.py --refresh`，再做资源与交付校验。不要在已经丢失原文件的旧包上刷新资源记录来掩盖缺失。详细范围见[安装与资源恢复](references/runtime-setup.md)。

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
& $DrawingPython scripts/drawing.py check_environment --require cad --require step --json output/environment.json
& $DrawingPython scripts/verify_installation.py --out output/installation-check
```

无需执行 `Activate.ps1` 或修改执行策略。后续继续用 `& $DrawingPython` 调用同一环境。

**Linux / macOS：**

```bash
python3.12 -m venv .venv
DRAWING_PYTHON="$PWD/.venv/bin/python"
"$DRAWING_PYTHON" -m pip install -r requirements.txt
"$DRAWING_PYTHON" -m pip check
"$DRAWING_PYTHON" scripts/drawing.py check_environment --require cad --require step --json output/environment.json
"$DRAWING_PYTHON" scripts/verify_installation.py --out output/installation-check
```

自检会实际建模、投影并导出回读 STEP。完整验收会生成交互课件和受限练习版本；需要额外检查 PNG/PDF 时，在验收命令后加 `--with-raster`，并确保系统有合适的中文字体。

## 第一次使用，可以这样提问

每次调用会询问一次是否需要全部提示词。有具体题目时先完成本题；回复“全部”即可获取 9 类 64 条场景提示词及按课件名称编排的案例附录。[查看完整提示词手册](references/prompt-examples.md)

安装成功以及每次新的用户级调用时，先检查三个完整课程HTML与校验清单。完整时给直接入口；尚无具体选择时提示是否先打开投影教学、教材例题或20模型测试；缺失且尚未授权补齐时提示是否补齐。同一任务保留已作出的选择。安装成功后还会用实际测试模型给出补图、辅助线、分步提示、作业检查、变体练习和STEP导出的可复制示例；这些是可选AI用法，使用课件本身无需AI。

### 第3—4章基础投影课件

```text
先输出第3—4章的基本投影原理教学 HTML，
再输出带下拉列表的20个复杂模型测试 HTML，
使用教材复杂截交/相贯结构及skill已有复杂模型。
点、直线和零厚度平面也需要可旋转的真实三维图。
每个文件严格小于10MB，项目总文件夹不超过30MB，
保留原课程划分和完整案例下拉列表。
```

也可在已配置好运行环境后直接执行：

```bash
python scripts/drawing.py projection_teaching --out output/projection-foundations
```

生成 `projection_teaching_ch3_ch4.html`（全部36个基础教学单元）和 `projection_test_cases_20.html`（全部20个复杂模型，含逐例用法）。两个课程各用一个完整HTML，每个文件严格小于10MB，可独立离线打开；项目全部交付文件同时受30MB总量约束。坐标与默认视角沿用原课件，不另加翻转。课程内容、教材页码、适用条件与核验方法见[生成说明](references/projection-teaching.md)、[第3—4章规则](references/projection-chapters-3-4.md)和[复杂模型目录与调用示例](references/complex-model-tests.md)。

### 教材完整例题：68个任务族

新增页面完整覆盖《机械制图》第7版第3章例3-1—3-23、第4章例4-1—4-17，共40道有完整解答的编号题；另含28组补充构造、方法和直接度量构型。子问、两解、同题替代方法和立体/投影子图保留在同一任务族中，不重复计数。

印刷101—115页图3-51—3-70的方法均有对应任务。换面保持物体不动，逐轮建立新面和新轴，按当前体系的有向距离作新图，再按需要逐级逆传。旋转保持原投影面，用同一轴和同一转角转动刚体，单独分类。图3-63的七幅已是特殊位置的直接度量构型，不虚构额外换面。

在三维区用“逐次换面的三维结果”选择各轮，并用“重放本次换面”重新观察新面立起、投射与结果。反求题先从已知投影构造答案；未知深度、垂足或定点不会提前作为完整已知点出现，被排除的候选也不会当作最终解。

下面四段可以直接用于定位和学习既有例题：

```text
打开内置教材完整例题HTML，定位例3-15。
已知a′b′、a和β=45°，B在A后方。
逐笔演示保留V、作X1、在新图选后方分支，再逆传到原俯图。
不要先把B的未知深度给出来。
```

```text
打开内置例3-18，求点A到一般位置三角形BCD的距离。
按教材先作面内正平线BE，保留V使平面积聚，
在新图求垂足和真距，再把K逐级回传。
同时让我在三维里看新面的方位和垂直关系。
```

```text
打开内置例3-20，在三角形ABC内求D，
要求D在H上10 mm，且CD=20 mm。
演示两次换面、水平截线与圆求交及逆传；
检查有限三角域，把不满足题设的候选单独标明。
```

```text
打开内置例4-1：斜三棱柱及表面折线PQR。
从给定的正面、水平投影和可见p′q′r′出发，
先求棱柱侧视，再用所属面内的辅助线求PQR其余投影，
逐段解释可见与隐藏关系。
```

已有文件直接打开即可。需要在已配置依赖的环境中维护重建时，本地执行：

```bash
python scripts/drawing.py projection_teaching --edition textbook --out output/textbook
python scripts/drawing.py projection_teaching --edition all --out output/all-courses
```

生成过程不请求AI或网络服务。详见[教材完整例题说明](references/textbook-worked-examples.md)和[公开来源索引](references/textbook-source-index.json)。索引只含整理后的题设、页码、图号、方法与判据，不附教材PDF或扫描页。教材未标注的坐标和尺寸明确标为独立测试参数。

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
| [textbook-worked-examples.md](references/textbook-worked-examples.md) | 68个教材任务族、换面/旋转规则、具体用法与脚本入口。 |
| [textbook-source-index.json](references/textbook-source-index.json) | 40道完整编号题和28组补充方法的公开可追溯索引。 |
| [interactive-lessons.md](references/interactive-lessons.md) | 四图同纸、逐笔播放和手机交互要求。 |
| [cad-step-workflow.md](references/cad-step-workflow.md) | BRep、STEP 导出回读与后端交换。 |
| `python scripts/drawing.py example_interactive_lesson` | 生成圆头耳板示例课件，内嵌三维与 STEP。 |
| `python scripts/drawing.py four_view_sheet` | 从已有 STEP 或示例模型生成四区投影视图。 |
| `python scripts/drawing.py example_lessons` | 台阶组合体、典型相贯和切口四棱锥解析示例。 |

例如，配置好环境后，用该环境的 Python 运行：

```bash
python scripts/drawing.py example_interactive_lesson --out output/ear-bracket.html
python scripts/drawing.py four_view_sheet --step /absolute/path/to/model.step --out output/model-views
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
