# 投影作图约束

## 约束解决什么问题

几何求解器负责确定空间点、拓扑、曲线与遮挡；作图约束负责证明课件确实按已有条件完成坐标传递，再连接答案。正确的三维计算结果不能替代纸面上的构造过程。两视图可能存在的实体歧义仍由读题、尺寸和几何求解处理，这个模块不声称仅凭两张轮廓图就能恢复任意实体。

`scripts/projection_constraints.py` 只依赖标准库。生成时的规划器与发布时的验证器分开，验证器重查实际场景、动作和几何，不信任“通过”布尔值或非空依赖清单。

## 普通投影路线

| 待求投影 | 第一坐标 | 第二坐标 | 是否需要45° |
|---|---|---|---|
| 侧视 W | 正视 V 传高度 | 俯视 H 水平到基线、转向后竖直到 W | 需要 |
| 俯视 H | 正视 V 竖直传长度 | 侧视 W 竖直到基线、转向后水平到 H | 需要，方向反转 |
| 正视 V | 俯视 H 竖直传长度 | 侧视 W 水平传高度 | 不需要 |
| 已给视图中的新构造点 | 对应视图提供一个坐标 | 本视图的已有有限几何提供另一坐标 | 不把已在本图给出的宽度重复跨图传递 |
| 真正的新投影面 | 保留投影、新轴与垂线 | 到旧轴的有向距离 | 按换面法，不能替换为普通45° |

当前自动规划器支持等比例、共长和共高对齐的 V/H/左视 W 布局。非标准比例、右视布局或不同展开方式需先实现并测试对应规则；不能假装普通45°规则适用。

## 生成器接入

在 `validate_lesson()` 和 `write_lesson()` 之前调用：

```python
from projection_constraints import constrain_projection_lesson

report = constrain_projection_lesson(
    lesson,
    origins={"front": front_origin, "top": top_origin, "left": left_origin},
    scale=scale,
    given_views=given_views,
    source_paths=source_paths,
    point_sources=point_sources,
)
```

`source_paths` 以目标图元 ID 为键，记录与完整投影路径逐点对应的三维 `points`，并可记录真实曲线类型和参数。`project_shape(..., include_sources=True)` 返回可直接绑定的 `source_paths`；默认 CAD API 返回结构保持兼容。可见性分段、裁切和数值去重必须同步保留来源。

`point_sources` 将具名投影点图元 ID 绑定到求解器已求出的三维点。坐标必须由同一题设几何求出。构造器会检查投影位置，不能把此映射用作修改答案或伪造已知点的入口。没有同源几何时，普通点传递的两个源投影必须满足第三个公共坐标的对应关系。

换面课追加普通侧视时，可用 `view_aliases={"front":"V", "top":"H", "left":"left"}`，但实际视图身份必须一致。新增侧视会升级原来的两面构造范围，不能继承一个不包含侧视的豁免。

## 证明记录和可检验条件

- **有限图线上取点**：来源是给定图线、已验证图线或初始中心参考线；点在实际有限范围内。引用未完成或没有构造依据的计算线会被拒绝。
- **重合复用**：相同视图、相同实际坐标，原点先于新点存在。
- **坐标传递**：源视图正确，两个独立坐标都满足，传递路径与点坐标一致。普通同一点投影还检查剩余公共坐标；跨轮廓取高度和深度时绑定明确的同源几何。
- **45°转向**：有限基线的方程与两视图原点相符且覆盖转向点。传入、单独标转向点、传出按时间先后完成。非零段必须有真实 `draw` 动作，零距离必须是明确重合。
- **连接轮廓**：直线依赖真实端点；曲线还依赖极值、显著转折和弧长分布的一般点。闭合曲线不能用同一个首尾点冒充充分支撑，完整原曲线不被少数支撑点替代。
- **连接已知棱边**：已给顶点能按真实拓扑连成辅助直棱边。只有实际端点作为已有依赖的直线能成为后续取点的有限来源。
- **答案披露**：答案几何必须由动作控制，不能改成 `stage=0` 来跳过检查。只服务于答案的新增辅助动作继承答案披露级别。

所有证书依赖必须早于目标；已知原体参与的最终轮廓支撑点应在旧轮廓退出前完成。转向辅助线与点可随辅助开关隐藏，开关不改变时间轴或实体线的作图结果。

## 三层发布入口

1. `interactive_lesson.validate_lesson()` 检查源课件；只有 `full` 输出保留证书。`answer`、`construction`、`exercise` 不携带完整证明数据。
2. `course_packaging.py` 在写 HTML 前解读每个完整课件。新课程声明 `packaging.construction_contract_version=1`，缺证书、错误版本或证书失效均拒绝打包。
3. `builtin_projection.py` 解压安装资源并逐例复核。schema 3 清单要求全部课程声明同一约束版本；默认安装资源不能降级为旧课程。更新文档校验和不能掩盖构造缺失。

检查生成源与已安装成品：

```bash
python -B -m unittest discover -s scripts -p 'test_*.py'
python -B scripts/projection_teaching.py --edition all --out assets/builtin
python -B -S scripts/builtin_projection.py --refresh-manifest
python -B -S scripts/builtin_projection.py --verify
node scripts/test_projection_contract_player.js
python -B -S scripts/portable_resources.py --check
python -B -S scripts/size_budget.py --root . --json
```

回归输入应包括平移、缩放、不同已知视图、超过少数具名点的轮廓、曲线极值、闭合曲线和退化投影。负向测试删除基线、移动转向点、交换动作先后、删除端点依赖、替换无关来源、篡改视图别名或把答案提前显示，都应失败。不能按教材例题 ID 添加校验例外。
