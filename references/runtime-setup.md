# 安装与环境自检

## 先区分查看和生成

安装包内已包含三类离线课程：36单元投影教学、68组教材例题与方法、20个复杂模型测试。打开 `assets/builtin/index.html` 即可进入。每类课程使用拆分前的原文件名，以一个完整HTML提供全部目录、案例、逐笔、三维和已附STEP，可分别独立使用，无需相邻分册。它们在浏览器内运行，**不需要AI调用、Python、CadQuery、pythonocc、服务器或网络连接**。实际WebGL、触摸和文件下载能力由浏览器决定。

每个交付文件必须严格小于10MB（10,000,000字节），安装/发布目录全部交付文件合计不超过30MB（30,000,000字节）。按实际文件字节统计源码、测试、文档、示例、HTML和其他资源，不能以ZIP大小代替；仅排除`.git`版本历史及明确不交付的开发缓存、虚拟环境和`node_modules`。不能通过忽略交付文件来达标。

课程文档采用gzip+base64无损内嵌，选题时在浏览器内按需恢复。原文档、三维、逐笔、换面与STEP字节不变；原生`DecompressionStream`与已内嵌的pako回退均不下载代码或数据。查看已有课程不需要安装解压软件或JavaScript依赖。

安装完成先检查三个完整课程HTML与清单；缺失时列明具体文件，已有补齐授权直接执行，否则询问是否补齐，不把内置查看能力误判为必须先安装CAD。生成后、导出前和发布前必须在技能根目录运行统一预算检查，并对最终交付目录复核：

```bash
python -S scripts/drawing.py size_budget --root . --json
python -S scripts/drawing.py builtin_projection --status
python -S scripts/drawing.py builtin_projection --out /absolute/output --edition all
python -S scripts/verify_installation.py --builtin-only --out /absolute/output/installation-check
```

单文件达到或超过10,000,000字节时，报告具体文件与实际大小，提示按完整案例或连贯教学阶段拆分。总文件夹超过30,000,000字节时，报告实际总量与超出量，先去重、无损压缩或清理已确认可重建且不交付的开发产物；仅拆分不等于降低总量，不得删教学内容或降低精度。已有相应授权直接处理并重新检查。

仅在补齐缺失HTML、改动模型或生成新课件时，才需要下面的生成环境。补齐方法见 [内置教学与测试](projection-teaching.md)；固定生成程序不调用AI。

## 小红书分发后的资源检查与恢复

本次上传页保留了Python、Markdown、HTML、JavaScript、JSON和文本文件，旧版包由107个文件变成93个。除了7个开发用`.cjs`，还缺少许可证、源STEP、参考图、图标、平台配置和两个无后缀文件。已有课程HTML仍能打开，但独立许可证缺失会阻止完整课程封装，源STEP缺失会阻止第13个三筋支架案例重新生成。

本版将这7个原始资源无损保存为`assets/portable-resources.json`，由`scripts/portable_resources.py`校验大小与SHA-256。课程生成器自动选用现存原文件或资源包；源STEP仅在CAD导入需要文件路径时临时恢复，仍按原模型校验值检查。两个文件和更新后的生成代码必须一起分发，旧版93文件包应重新下载整包并重新上传。

**强制发布格式：最终上传目录只含`.md`、`.py`、`.js`、`.json`、`.html`、`.txt`。** GitHub源树可保留已纳入资源包的7个原文件；必要资源须完整保存及确定性读取，不能将丢失资源的目录标为完整。代码、测试和配置均须按此格式开发；不使用`.cjs`作为分发脚本，也不假定存在未经验证的文件数上限。

上传前从完整源码根目录生成外部分发目录：

```bash
python -S scripts/portable_resources.py --check
python -S scripts/portable_resources.py --export-xiaohongshu /absolute/output/mechanical-drawing-tutor-xiaohongshu
python -S /absolute/output/mechanical-drawing-tutor-xiaohongshu/scripts/portable_resources.py --check
python -S /absolute/output/mechanical-drawing-tutor-xiaohongshu/scripts/drawing.py size_budget --root /absolute/output/mechanical-drawing-tutor-xiaohongshu --json
python -S /absolute/output/mechanical-drawing-tutor-xiaohongshu/scripts/verify_installation.py --builtin-only --out /absolute/output/xiaohongshu-check
```

导出目标必须在源码树之外，只上传该导出目录。发布验收还须在它内部实际运行完整课程封装与三筋支架源模型读取，确认代码不依赖被过滤的本地原文件。每文件仍必须严格小于10,000,000字节，全部交付文件总量不超过30,000,000字节；格式检查与体积检查同时通过才可交付。

首次从小红书安装后，在技能根目录检查资源；需要恢复平台配置、图标、教材参考图及原始目录结构时执行：

```bash
python -S scripts/portable_resources.py --check
python -S scripts/portable_resources.py --restore
python -S scripts/portable_resources.py --check
python -S scripts/drawing.py size_budget --root . --json
python -S scripts/verify_installation.py --builtin-only --out /absolute/output/installation-check
```

恢复范围固定为`.gitignore`、`VERSION`、`agents/openai.yaml`、`assets/icon.svg`、`assets/projection-layout-reference.webp`、`assets/vendor/pako.LICENSE`与`examples/three-rib-bracket.step`。只补缺失文件，保留已有文件及用户修改；恢复后的原目录也须符合两项体积预算。上述步骤只需Python标准库，不调用AI、网络或CAD库。仅浏览现成HTML无需运行这些命令。

恢复后的原文件用于本地工作；再次发布仍通过`--export-xiaohongshu`生成仅含允许后缀的目录。

原7个`.cjs`开发测试已改为`.js`，同步更新引用，通过`scripts/package.json`中的`"type": "commonjs"`保持Node模块模式；发布目录保留 `scripts/test_suite.js` 与 CommonJS 配置。测试源码正常随包分发，不装入资源包；运行它们仍需Node及相应测试依赖，查看已有HTML无需Node。20个学习模型及其他教学案例仍全部包含在课程HTML中。

维护者仅在完整源树更新原始资源后运行`python -S scripts/portable_resources.py --refresh`，随后检查资源与实际过滤后的分发目录；不要刷新一个不完整旧包来把缺失记录改成正常。

## 生成环境与能力

生成课件分为以下能力：

| 能力 | 用途 | 依赖 |
|---|---|---|
| `basic` | 从已完成的场景 JSON 生成离线 HTML | Python 标准库 |
| `cad` | 真实 BRep 建模、三视图消隐及内嵌三维网格 | CadQuery 和其 OCP 绑定 |
| `step` | STEP 导出与回读核验 | 可用的 OCP 或 pythonocc 后端 |
| `pythonocc` | 明确使用 `OCC.Core`，禁止用 OCP 代替 | 独立安装的 pythonocc-core |

`requirements.txt` 固定重现内置课件的直接依赖。发布基线使用 CadQuery 2.7.0、cadquery-ocp 7.8.1.1.post1、NumPy 2.3.5、matplotlib 3.10.8 和 fonttools 4.61.1。NumPy 用于彩色解析示例；matplotlib/fonttools 用于额外的 PNG、PDF 及文字字体处理。文件没有把所有间接依赖冻结为完整系统镜像。

推荐新建 Python 3.12 虚拟环境。不要复用来源不明的 CAD 环境，也不要把系统 `site-packages` 软链接进新环境。OCP 的 PyPI 分发包名是 **`cadquery-ocp`**；不要安装名字相似的 `ocp` 包来替代。

复算原始课件时使用包内固定版本，运行 `python -B scripts/drawing.py ch56_regression --native`。该环境逐项重现全部 10 道例题的两组原始参数，另测每题一个新参数。用 OCP 7.9.3.1.1 重算时，例 5-1、5-2、6-3 的消隐边顺序或曲线采样会变化。浏览离线 HTML 和下载其中的 STEP 均直接使用发布数据。

## Windows：PowerShell，不要求激活脚本

以下将技能目录示例写为 `C:\drawing-tutor`，请替换为实际安装位置。先安装 Python 3.12 及 Python Launcher；`py -3.12 --version` 应能找到它。

```powershell
Set-Location 'C:\drawing-tutor'
py -3.12 -m venv "$((Get-Location).Path)\.venv"
$DrawingPython = Join-Path (Get-Location).Path '.venv\Scripts\python.exe'
& $DrawingPython -m pip install -r (Join-Path (Get-Location).Path 'requirements.txt')
& $DrawingPython -m pip check
& $DrawingPython scripts/drawing.py check_environment --require cad --require step --json "$((Get-Location).Path)\output\environment.json"
```

后续一律用 `& $DrawingPython` 调用同一虚拟环境的绝对 Python 路径。无需运行 `Activate.ps1`，也无需修改 PowerShell 执行策略。安装路径有空格时保留引号。

## Linux / macOS

先在系统中安装 Python 3.12；Linux 发行版可能还需要其提供的 `python3.12-venv` 包。下面的 `/absolute/path/to/drawing-tutor` 替换为技能实际目录：

```bash
cd /absolute/path/to/drawing-tutor
python3.12 -m venv "$PWD/.venv"
DRAWING_PYTHON="$PWD/.venv/bin/python"
"$DRAWING_PYTHON" -m pip install -r "$PWD/requirements.txt"
"$DRAWING_PYTHON" -m pip check
"$DRAWING_PYTHON" scripts/drawing.py check_environment --require cad --require step --json "$PWD/output/environment.json"
```

这里不依赖 shell 激活状态，后续继续使用 `"$DRAWING_PYTHON"`。若安装器明确报告 pip 过旧导致 wheel 识别失败，再用同一解释器运行 `-m pip install --upgrade pip`，然后重试安装。不要把“无匹配二进制包”当成已经安装成功。

## 自检与退出码

环境检查脚本自身只用标准库启动。四项能力分别在子进程中执行实际工作：基础 HTML 导出、24 mm³ 盒体构造和投影/网格、STEP 导出回读，以及强制 pythonocc 导出回读。一个原生库导入失败或子进程异常不会阻止其他能力生成结果。

```bash
python scripts/drawing.py check_environment
python scripts/drawing.py check_environment --require cad --json /absolute/output/environment.json
python scripts/drawing.py check_environment --require cad --require step --json /absolute/output/environment.json
python scripts/drawing.py check_environment --require pythonocc --json /absolute/output/pythonocc-environment.json
```

以上 `python` 应替换为前面得到的虚拟环境绝对解释器路径。默认只要求 `basic`；可重复 `--require`。标准输出提供人类可读摘要，`--json` **写入指定文件**。所有必需能力通过时退出码为 `0`，任何必需能力未就绪或报告无法写入时为 `2`。可选 pythonocc 未安装不会使只要求 `cad` 的检查失败。

报告会记录解释器位置、平台、依赖版本、真实构造结果和失败原因。`step` 自动选择实际可用绑定；`pythonocc` 明确要求 `OCC.Core`，不会回退 OCP。完整安装验收另运行：

```bash
python scripts/verify_installation.py --out /absolute/output/installation-check
```

该命令验证当前解释器中的实际流程。能启动脚本或生成 JSON 不等于手机浏览器交互已验收；浏览器检查需单独完成。

## pythonocc 独立环境

pythonocc 官方使用 conda 包。先安装 conda（可选 Miniforge），然后建立独立环境：

```bash
conda create -n drawing-pyocc -c conda-forge python=3.12 pythonocc-core=8.0.1.2
conda run -n drawing-pyocc python -c "from OCC.Core.gp import gp_Pnt; print(gp_Pnt(1,2,3).X())"
conda run -n drawing-pyocc python /absolute/path/to/drawing-tutor/scripts/drawing.py check_environment --require pythonocc --json /absolute/output/pythonocc-environment.json
```

这里固定到本次实际验证的 pythonocc-core 8.0.1.2。Windows 同样可用 `conda run`，并将绝对文件路径替换为带引号的 Windows 路径。包的当前平台可用性、求解和下载必须实际成功后才算安装完成。不要把 pythonocc 安装到本技能的 pip 清单，也不要把 OCP 的测试结果描述成 pyocc 已通过。

`OCC.Core` 和 `OCP` 的对象不能直接互传。pythonocc 生成的 STEP 可以在另一个已装 CadQuery/OCP 的环境回读，生成三视图和内嵌网格；此时分别记录两个环境的实际后端。

## 本次验证范围与常见失败

已在 **Linux x86_64、glibc 2.41** 上分别完成两条独立安装与执行路线：

| 环境 | 实际版本 | 实际完成的检查 |
|---|---|---|
| 全新 pip venv，不含系统 site-packages | CPython 3.12.14；CadQuery 2.8.0；cadquery-ocp 7.9.3.1.1；NumPy 2.5.5、matplotlib 3.11.2、fonttools 4.69.1 | 无缓存正常 pip 安装、依赖一致性、基础 HTML、真实建模与消隐、SVG/PNG/PDF、同一 BRep 的 STEP 导出回读和内嵌模型 HTML、Python 回归套件 |
| 官方 Miniforge 创建的独立 conda 环境 | CPython 3.12.16；pythonocc-core 8.0.1.2；OCCT 8.0.1；conda 26.9.4 | `OCC.Core.gp` 导入、强制 `--require pythonocc` 自检、`--backend pythonocc` 示例建模及 STEP 导出回读；该 STEP 再由前述 OCP 环境回读并生成 SVG/PNG/PDF 三视图 |

两个环境分别从公开包源正常安装，没有使用系统 site-packages 软链接。pythonocc 环境未安装 CadQuery/OCP，其成功记录与 OCP 环境的成功记录相互独立；两个后端之间仅通过实际 STEP 文件交换。

Windows/macOS 命令是可复现安装步骤，**本次没有在这两个平台实测**。以上通过范围限于列出的 Linux 环境及版本，不保证所有 Python、CPU 或 CAD 版本。字体、浏览器 GPU 和真实手机手势也不能由依赖安装成功推断。

| 失败信息 | 下一步 |
|---|---|
| `No module named cadquery` / `OCP` | 检查报错中的解释器路径，用该解释器运行 `-m pip install -r requirements.txt`。 |
| `No module named OCC` | 此环境没有 pythonocc；使用独立 conda 流程，或明确选择已经通过的 OCP 路线。 |
| `No matching distribution found` | 核对 Python、CPU 架构及系统版本是否有兼容 wheel；不能只改提示文字忽略失败。 |
| 代理、DNS、TLS 或下载失败 | 安装尚未完成；保留原始错误，在能访问包源的环境重试。 |
| 原生库/共享库加载失败 | 保留自检的实际错误；重建独立环境并检查平台依赖，不混用两套绑定对象。 |
| 中文 PNG/PDF 缺字或字体错误 | 安装含对应汉字的系统字体后再验证；HTML 系统字体显示与图像导出是不同路径。 |

官方安装依据：[CadQuery 安装文档](https://cadquery.readthedocs.io/en/stable/installation.html)、[pythonocc-core 安装说明](https://github.com/tpaviot/pythonocc-core/blob/master/README.md)、[Miniforge](https://github.com/conda-forge/miniforge)。
