# 从题图到可核验 STEP

## 目录

1. 条件与建模
2. 可选几何后端
3. 导出与回读
4. 与四视图、HTML衔接
5. 验证边界

## 1. 条件与建模

使用“识别题图 → 记录尺寸与假设 → 建立同一 BRep → 生成三视图核对 → 导出 STEP → 回读核验”的顺序。

- 有尺寸时按给定尺寸，内部统一毫米。不能把照片像素当毫米。
- 无尺寸时记录比例基准，例如“底座宽度约定为 100 mm，所有长度按图中比例重建”。标记 `source_mode="proportional"`；名称、课件与报告均说明是学习用比例模型。
- 结构存在歧义时说明哪些孔、槽或深度暂作假设。不要将一个可能实体说成唯一答案。
- STEP 和三视图必须来自同一个最终 BRep。每次修改模型后重新生成受影响投影，并重新导出。
- 先按题目说明判断合适的实体数。单个零件默认一个实体；多个实体必须显式写明数量。

## 2. 可选几何后端

首次安装与已验证版本见 [runtime-setup.md](runtime-setup.md)。完整课件生成的推荐入口为随附 `requirements.txt` 加 `scripts/verify_installation.py`；它实际检查建模、投影、STEP 和 HTML 输出。

`scripts/drawing.py step_export` 兼容两种 Open CASCADE Python 绑定：

| 后端 | 导入名 | 输入形状 |
|---|---|---|
| pythonocc-core / pyocc | `OCC.Core` | `TopoDS_Shape` |
| OCP，可与 CadQuery 配合 | `OCP` | `TopoDS_Shape` 或 `cq.Shape` |

先探测实际可用环境，再选择后端。`backend="auto"` 对已有形状优先跟随其绑定，未给形状时先尝试 pythonocc 再尝试 OCP。显式 `backend="pythonocc"` 缺依赖时直接报错；不能偷偷使用另一后端并声称已运行 pyocc。

pythonocc 官方提供 conda 包。用户需要在自己的环境安装时，可按官方当前说明使用独立环境：

```bash
conda create -n drawing-cad -c conda-forge python=3.12 pythonocc-core
conda activate drawing-cad
python -c "from OCC.Core.gp import gp_Pnt; print(gp_Pnt(1,2,3).X())"
```

安装兼容性随版本变化；不要承诺一条命令适用于所有已有 CAD 环境。Skill 包不携带大型二进制库，也不要求手机安装几何内核。

OCC.Core 与 OCP 的形状对象不可直接互传。需要跨环境时，用已核验 STEP 作为中间文件，回读后再核对几何。已有 `cad_projection.py` 消隐路线使用 CadQuery/OCP；pyocc 建模结果可经 STEP 在该路线回读生成三视图。

官方依据：

- [pythonocc-core 项目及安装说明](https://github.com/tpaviot/pythonocc-core/blob/master/README.md)
- [pythonocc 官方 STEP 读写实现](https://github.com/tpaviot/pythonocc-core/blob/master/src/Extend/DataExchange.py)
- [conda-forge pythonocc-core 包](https://anaconda.org/channels/conda-forge/packages/pythonocc-core)

## 3. 导出与回读

使用 `scripts/drawing.py example_step_model` 演示同一建模逻辑适配两种绑定：包含底座、立板、横向通孔及两个安装孔。它不是任意题图的求解器。

```bash
python scripts/drawing.py example_step_model --backend pythonocc --out /absolute/output/bracket.step
```

只安装OCP的环境改用 `--backend ocp`；两者均未安装则先完成环境配置。

直接传入用于投影的最终形状，导出前后均核验：

```python
from step_export import export_step

report = export_step(
    final_shape,                         # cq.Shape 或对应绑定的 TopoDS_Shape
    "/absolute/output/model.step",
    backend="auto",
    source_mode="dimensioned",
    assumptions=[],
    expected_solids=1,
)
```

比例模型必须写出假设：

```python
report = export_step(
    final_shape, "/absolute/output/proportional_model.step",
    source_mode="proportional",
    assumptions=["原题无尺寸；底座宽度约定为100 mm，仅按比例用于制图学习。"],
)
```

函数把输入坐标按毫米处理，不替调用者猜测或换算单位。默认输出 AP214IS，也可显式选择 AP203/AP242DIS；简单几何导出不会因此自动增加颜色、装配树或 PMI。

核验通过后写 `model.step` 与 `model.step.validation.json`。报告包含后端、单位、实体数、导出前后体积和包围盒、误差、文件 SHA-256、尺寸来源及假设。步骤失败时不把未验证候选文件提升为最终 STEP。

已知 STEP 可以单独检查：

```bash
python scripts/drawing.py step_export --input /absolute/model.step \
  --backend ocp --report /absolute/output/inspection.json
```

也可回读后重新导出并核验这一轮读写：

```bash
python scripts/drawing.py step_export --input /absolute/model.step \
  --out /absolute/output/validated.step --backend ocp \
  --source-mode proportional \
  --assumption '原图无尺寸；模型以名义毫米表示学习比例。'
```

只检查文件时报告为 `status="inspected"`，不能冒称已与原始 BRep 比对；完整导出回读通过时为 `status="passed"`。

## 4. 与四视图、HTML衔接

把与课件同源的核验后STEP接入完整HTML：

```bash
python scripts/drawing.py interactive_lesson /absolute/lesson.json \
  --out /absolute/output/lesson.html \
  --model-step /absolute/output/model.step
```

默认读取旁边的 `model.step.validation.json`；报告放在其他位置时用 `--step-validation /absolute/report.json`。程序接口为：

```python
from mesh_export import attach_step_model
from interactive_lesson import write_lesson

lesson = attach_step_model(lesson, "/absolute/output/model.step")
write_lesson(lesson, "/absolute/output/lesson.html", mode="full")
```

网格化路线目前使用CadQuery/OCP，从核验后的STEP读取并内嵌网格、边线、STEP字节及离线渲染代码。pyocc生成的STEP可在有OCP的环境走这一路线，不把它描述成原生OCC网格化已经运行。

- 完整教学交付包括逐笔 HTML、对应 STEP、简洁尺寸/假设与核验说明。将 STEP 作为可下载附件，或在完整 HTML 内嵌经过核验的 STEP 字节。
- 附件必须属于正在展示的模型。核对附件 SHA-256 与核验报告一致；更换模型后不能沿用旧报告或旧附件。
- 练习、仅提示、仅辅助线模式，若完整实体会揭露答案，生成时排除 STEP、三维网格、模型数据及其下载入口。把按钮隐藏起来不算排除答案。
- 浏览器的三角网格用于交互渲染，STEP 保留 BRep 几何；不得把屏幕截图、SVG 或三角网格伪装成精确实体 STEP。
- 在 CAD 中打开 STEP 后，可旋转、剖切、测量，再回到题图核对。STEP 不保留原软件的草图约束、特征历史或命名策略。

## 5. 验证边界

默认体积相对误差阈值 `1e-7`，包围盒绝对误差阈值 `1e-5 mm`。体积采用自适应Gauss积分，单面目标相对精度 `1e-9`；报告记录积分估计误差，避免相贯裁剪面的默认粗积分造成假差异。曲面传输失败时先查单位、积分精度、容差和几何合法性，不为了给出“通过”任意放宽阈值。

形状必须为合法闭合实体或仅由实体组成的复合体；拒绝空形状、单独壳/面/线。不能只检查文件存在或扩展名。

体积、包围盒和实体数一致是交换过程的核验，不足以证明答案完全正确。仍须对照题图检查三幅正投影、孔轴、台阶、相切及显隐；题图尺寸也须另行核对。不要把 STEP 回读成功称作生产级设计审核。

OCCT 交换设置是进程全局状态，脚本会恢复原设置；不要在同一个 Python 进程的多个线程同时运行 STEP 读写。
