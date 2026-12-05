"""Twenty structural regression cases, separate from the foundation curriculum.

The source figures identify topology and construction, not inferred dimensions.
Textbook cases with authored dimensions and skill reconstructions/variants are
explicitly distinguished from directly reused, already parameterized examples.
"""

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
from copy import deepcopy


_TEXTBOOK = [
    ('hex_prism_triangular_bore', '六棱柱与三角贯通孔', '4-2', [134, 135], '图4-20',
     ['正六棱柱外形', '跨棱面的三角贯通孔', '内部孔壁棱'],
     ['孔口折线与外棱的空间对应', '前后孔壁的隐藏线', '通孔确实贯通且剩余体连通']),
    ('slotted_cylindrical_connector', '叉槽与凸榫圆柱接头', '4-3', [137, 138, 139], '图4-23、4-24',
     ['端部矩形叉槽', '另一端双面切削凸榫', '圆柱与多平面交边'],
     ['两端切削方向及槽底边', '圆弧和直线的实际接点', '被切掉的素线不再保留']),
    ('dual_cut_triangular_bore_cylinder', '三角通孔与双截圆柱', '4-3', [139, 140], '图4-25',
     ['三角贯通孔', '水平与倾斜双截面', '孔壁与外柱面的多组截线'],
     ['外圆柱与内部孔口同时裁剪', '两个截平面的交边', '孔壁隐藏棱与剩余轮廓']),
    ('three_plane_cut_cone', '三平面复合截切圆锥', '4-3', [143, 144, 145], '图4-28',
     ['过锥顶截平面', '圆弧与素线组合边界', '平行素线的抛物线型截切'],
     ['各段截线所属的平面', '截面互交边和实际保留范围', '曲线类型与截平面方向吻合']),
    ('sphere_valve_core', '带通孔和贯通槽的球阀芯', '4-3', [146, 147, 148], '图4-31',
     ['两侧切平面', '侧向圆通孔', '顶部贯通凹槽'],
     ['孔壁和槽底的独立遮挡', '切削后球轮廓的存留区间', '孔与槽的实际连通关系']),
    ('double_flat_toroidal_flange', '双切平面环面过渡回转体', '4-3', [149, 150], '图4-32、4-33',
     ['上下不同半径圆柱', '凹环面相切过渡', '前后对称切平面'],
     ['环面截线的非圆曲线形状', '曲面与平面交线的接续', '光滑相切处不增画实体棱']),
    ('hemisphere_rectangular_lug', '半球与方柱凸台相贯', '4-3', [150, 151, 152], '图4-34',
     ['半球基体', '侧向方柱并集', '四个平面与球面的分段交线'],
     ['非平面闭合相贯边', '相邻圆弧的公共端点', '并集内部棱清除']),
    ('offset_bored_hemisphere', '偏轴圆通孔半球体', '4-4', [154, 155, 156], '图4-38',
     ['半球曲面', '偏心铅垂贯通孔', '空间孔口与底面圆口'],
     ['偏轴孔口不是平面圆', '孔壁与球轮廓的遮挡', '内外分支及有限范围']),
    ('offset_frustum_sphere_union', '偏轴圆台与球相贯', '4-4', [159, 160, 161], '图4-42、4-43',
     ['轴线偏置的圆台', '球面并集', '无积聚投影的空间交线'],
     ['相贯点同时属于锥面与球面', '辅助截面约束与曲线分支', '两体内部轮廓删除']),
    ('oblique_cylinder_union', '斜交双圆柱接头', '4-4', [161, 162, 163], '图4-44',
     ['正平斜轴圆柱', '侧向圆柱单侧接入', '斜端面与空间相贯曲线'],
     ['斜轴和端面的真实投影', '相贯曲线极值与轮廓交接', '单侧并入的实际拓扑']),
    ('hemisphere_cylinder_three_body', '半球—大柱—小柱三体相贯', '4-4', [164, 165], '图4-47',
     ['半球与大圆柱相切', '侧向小圆柱并入', '三面公共交接点'],
     ['球柱相切接缝不误作棱线', '上段和下段相贯线共同接点', '三体并集后的真实外边界']),
    ('dimensioned_cone_cylinder_union', '教材尺寸圆锥—圆柱相贯', '4-4 / 4-5', [156, 157, 158, 159, 174, 175], '图4-39、表4-3',
     ['R25 / H50圆锥', 'R12 / 长35侧向圆柱', '轴高15的实体并集'],
     ['教材数值与模型尺寸一致', '非圆相贯线同时满足两曲面', '同一最终实体的投影与STEP']),
]

_SKILL = [
    ('three_rib_bracket', '三筋支架', '原例直接复用', 'examples/three-rib-bracket.step',
     ['三片加强筋', '台阶底座与耳板', '耳板孔及安装结构'],
     ['直接读取原STEP保持几何身份', '筋板与基体的有效接合', '孔和筋板相互遮挡']),
    ('ear_connected_holes', '圆头耳板与连通双孔底座', '原例直接复用', 'scripts/example_ear_model.py',
     ['半圆台阶底座', '圆头耳板', '横孔与竖孔连通'],
     ['两孔内部交线', '耳板和台阶的前后关系', '实体与原例参数一致']),
    ('semicylinder_d_union', '半圆柱与D形立柱相贯', '原解析例的实体化复现', 'scripts/example_lessons.py：q2',
     ['卧式半圆柱', 'D形立柱', '直边与曲面相贯组合'],
     ['原解析参数和D形截面', '相贯曲线与平面交边', '有限长度和高度的边界裁剪']),
    ('notched_pyramid', '贯穿楔形切口四棱锥', '原解析例的实体化复现', 'scripts/example_lessons.py：q3',
     ['四棱锥', '双切面楔形贯穿缺口', '保留的缩颈连接'],
     ['切面与各棱的实际交点', '切去棱与保留隐藏棱的区别', '切削后实体仍连通']),
    ('stepped_wing_lug', '高侧翼台阶与带孔耳板', '原q1三投影视图重建', 'scripts/example_lessons.py：q1',
     ['高侧翼与低台阶', '带圆孔的圆弧耳板', '前端贯通凹槽'],
     ['已给三视图的结构对应', '未约束部位的建模假设', '高低台阶及孔槽的显隐']),
    ('dimensioned_bracket', '立板横孔与双安装孔支架', '原例直接复用', 'scripts/example_step_model.py',
     ['台阶底座', '立板横孔', '双安装孔'],
     ['原例尺寸及孔轴方向', '底座与立板的有效结合', '三视投影与同源STEP']),
    ('ear_fork_slot', '连通双孔与叉形开槽底座', '在耳板原例上增加结构的变体', 'scripts/example_ear_model.py 的开槽变体',
     ['原连通横竖孔', '前端贯通U槽', '两侧叉形保留材料'],
     ['新槽切削的实际范围', '双孔继续连通', '叉形分支与耳板保持一体']),
    ('bracket_feed_slot', '连通进孔与长圆安装槽支架', '在支架原例上增加结构的变体', 'scripts/example_step_model.py 的孔槽变体',
     ['立板横孔', '顶部连通进孔', '长圆槽与圆安装孔'],
     ['进孔和横孔确实连通', '长圆槽端圆与直线相切', '变体不是原模型的等比缩放']),
]


def _usage_examples(number,title):
    target=f'复杂模型测试案例{number:02d}「{title}」'
    prefix=f'用 $mechanical-drawing-tutor 处理{target}。'
    return [
        dict(label='完整补视图',prompt=prefix+'给出主视图和俯视图，逐笔补出左视图，解释实线与虚线的依据，生成四图同屏、辅助线可开关、三维可旋转的HTML。'),
        dict(label='只给辅助线',prompt=prefix+'生成只含已知主俯视图和必要辅助线的练习HTML，不含补全轮廓、完整三维或STEP答案。'),
        dict(label='一次提示一笔',prompt=prefix+'先选一个关键孔口或相贯点，只提示第一笔及理由，等我说继续后再给下一笔。'),
        dict(label='检查我的作业',prompt=prefix+'我会附上补画视图，请对照该案例的真实模型，区分题目原线与我补的线，逐条检查遗漏、位置和实虚线，并给修改理由。'),
        dict(label='改结构再出题',prompt=prefix+'保留主要结构，改变一个孔槽或截切位置，明确新参数，重新生成同源三视图；先输出不含答案的练习文件，再单独给答案。'),
        dict(label='导出并核验STEP',prompt=prefix+'按该案例参数导出STEP并回读核验，附带同源三视图与可旋转三维HTML，说明尺寸来源和建模假设。'),
    ]


def complex_regression_specs():
    result=[]
    for key,title,section,pages,reference,features,focus in _TEXTBOOK:
        number=len(result)+1
        dimensioned=key=='dimensioned_cone_cylinder_union'
        basis=('圆锥R25/H50、圆柱R12/长35及轴高15采用教材表4-3；整体平移仅为排版。'
               if dimensioned else '按教材图中的复杂结构建模，尺寸为明确给出的自拟测试参数，不声称从扫描图恢复了实测尺寸。')
        result.append(dict(id='textbook-'+key.replace('_','-'),recipe=key,kind='solid',projection_task='complete-view',family='textbook_complex',
            title=title,section=section,source_pages=pages,
            source_group='教材复杂模型 · 12例',source_label='《机械制图》第7版 '+reference,
            source_basis=basis,complexity_features=features,test_focus=focus,
            goal='验证'+title+'的完整投影、显隐与实体一致性。',
            explanation=['模型来源：'+reference+'。'+basis,'本例结构：'+'；'.join(features)+'。',
                         '测试重点：'+'；'.join(focus)+'。','以第3章的点线面对应规则，核验第4章复杂立体的最终边界；三视图、三维和STEP使用同一实体。'],
            pitfall='按最终实体判断棱线和曲线的保留及遮挡；模型未约束的尺寸以本例参数为准。',
            usage_examples=_usage_examples(number,title)))
    for key,title,basis,reference,features,focus in _SKILL:
        number=len(result)+1
        result.append(dict(id='skill-'+key.replace('_','-'),recipe=key,kind='solid',projection_task='complete-view',family='skill_complex',
            title=title,section='Skill复杂模型',source_pages=[],
            source_group='Skill复杂模型 · 8例',source_label='mechanical-drawing-tutor · '+reference,
            source_basis=basis+'。',complexity_features=features,test_focus=focus,
            goal='验证'+title+'在复杂遮挡和孔槽条件下的补图能力。',
            explanation=['模型来源：'+reference+'。'+basis+'。','本例结构：'+'；'.join(features)+'。',
                         '测试重点：'+'；'.join(focus)+'。','先核对原模型或原投影约束，再由同一最终实体生成图线、三维与STEP。'],
            pitfall='原例、视图重建与结构变体分别标注；不能仅凭实体合法便认定孔槽位置或筋板形状正确。',
            usage_examples=_usage_examples(number,title)))
    return deepcopy(result)


def installation_usage_examples():
    """Examples shown on successful installation, with real catalog references."""
    cases=complex_regression_specs()
    by_recipe={case['recipe']:case for case in cases}
    choices=[('完整补视图','three_rib_bracket',0),('只给辅助线','dual_cut_triangular_bore_cylinder',1),
             ('一次提示一笔','hemisphere_cylinder_three_body',2),('检查作业','sphere_valve_core',3),
             ('结构变体练习','ear_connected_holes',4),('导出STEP','dimensioned_bracket',5)]
    return [dict(label=label,prompt=by_recipe[key]['usage_examples'][index]['prompt']) for label,key,index in choices]
