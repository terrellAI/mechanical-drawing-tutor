"""29 fully worked chapter-four textbook fixtures, in x-right/y-back/z-up.

Numbered examples 4-1..4-17 and twelve additional complete constructions.
Unspecified dimensions are authored values. Table 4-3 supplies example 4-14.
This module returns ONE real final BRep per task; generate every view, HLR,
mesh and STEP from that shape. Auxiliary curves remain actual finite surface
constructions, never independent drawings of an assumed answer.

API: list_textbook_ch4_specs(); build_textbook_ch4_case(id).
Partial givens are recorded per projection; result_points are not initially
known 3D points. The schema includes actual construction_lines, sequence,
point_methods, method_branches, and real plane_changes for section true shapes.
"""
from __future__ import annotations

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE
from copy import deepcopy
import math
from functools import lru_cache

_SPECS = {'ch4-ex-4-1': {'id': 'ch4-ex-4-1',
                'category': 'numbered',
                'example_number': '4-1',
                'title': '斜三棱柱及表面折线 PQR 的投影',
                'source_pages': [118, 119],
                'source_pdf_pages': [125, 126],
                'source_figures': ['4-6'],
                'known': ['给斜三棱柱正面、水平投影和表面折线 PQR 的可见正面投影 p′q′r′；顶、底为水平面，后面 ADFC 为正平面，前面 ADEB、BEFC '
                          '为一般位置平面，侧棱为正平线。'],
                'goal': '作棱柱侧面投影，并求 PQR 的水平、侧面投影。',
                'solution_steps': ['由后面 ADFC 的积聚水平投影及长对正、高平齐、宽相等，作侧面投影。',
                                   '延长 p′q′至 a′d′交 m′，由 m′、q′求面内辅助线 MQ 的水平、侧面投影，再由 p′定位 P。',
                                   '在另一所属面 BEFC 中按同样面内线法作 QR，分别判定各段显隐。'],
                'answer_summary': 'PQ 属 ADEB；QR 属 BEFC。两段正面投影均可见；PQ 的水平、侧面投影可见，QR 的水平、侧面投影不可见。',
                'parameter_note': '原例无数字尺寸；以下坐标、长度和角度为保持原题拓扑与几何关系的独立自拟复现。',
                'book_numeric_givens': [],
                'required_structure': ['真实斜三棱柱，不替换成正棱柱', '顶/底水平，侧棱正平', '折线跨越两个前棱面'],
                'point_methods': ['面内任意直线', '从已知正投影选所属面', '分段显隐'],
                'implementation_cautions': [],
                'given_view_descriptions': ['front:完整棱柱及 p′q′r′', 'top:棱柱，无所求 pq/qr'],
                'solution_view_descriptions': ['left:棱柱', 'top:PQR', 'left:PQR']},
 'ch4-ex-4-2': {'id': 'ch4-ex-4-2',
                'category': 'numbered',
                'example_number': '4-2',
                'title': '相切半球—圆柱表面闭合线 ABCDEFGA',
                'source_pages': [125, 126, 127],
                'source_pdf_pages': [132, 133, 134],
                'source_figures': ['4-15'],
                'known': ['给同一侧垂轴上的左半球、右圆柱三面投影及闭合线 ABCDEFGA 的正面投影；闭合线前后对称。'],
                'goal': '求闭合线的水平、侧面投影。',
                'solution_steps': ['识别 ABC 为左半球上水平半圆，AG/CD 为圆柱侧垂素线，GF/DE 为前后圆柱面上的椭圆弧，FE 为右端面正垂线。',
                                   '先作 ABC 的水平真形和侧面直径，作 AG/CD。',
                                   '求 GF/DE 端点、最前/最后素线上的切点 III/IV，再补中间重影点 I/II，按原曲线顺序连接。',
                                   '以 III/IV 为水平投影显隐分界；作右端 FE 的隐藏侧投影。'],
                'answer_summary': '上半圆柱上的曲线水平投影可见，下半曲线段不可见；III/IV 是与水平转向轮廓相切且显隐转换的点。侧视 GF/DE '
                                  '在大圆轮廓上积聚，虽被半球挡住但与可见轮廓重合，应保留轮廓实线；FE 侧视为虚线。',
                'parameter_note': '原例无数字尺寸；以下坐标、长度和角度为保持原题拓扑与几何关系的独立自拟复现。',
                'book_numeric_givens': [],
                'required_structure': ['左半球与右圆柱相切组合', '水平半圆+两素线+两椭圆弧+端面弦的闭合表面线'],
                'point_methods': ['纬圆', '柱面积聚', '特殊切点', '分段曲线与重影显隐'],
                'implementation_cautions': ['组合线是表面标线，不是开槽，不应把它切进 BRep。', '完整三视图中的实体轮廓为已知，所求线的其他投影不可初始全部显示。'],
                'given_view_descriptions': ['front/top/left:完整组合体', 'front:闭合线已知投影'],
                'solution_view_descriptions': ['top:闭合线', 'left:闭合线']},
 'ch4-ex-4-3': {'id': 'ch4-ex-4-3',
                'category': 'numbered',
                'example_number': '4-3',
                'title': '双斜切触头的截交线',
                'source_pages': [137],
                'source_pdf_pages': [144],
                'source_figures': ['4-22'],
                'known': ['给轴为侧垂线、由一大一小同轴圆柱组成的触头；大柱左端由上下对称的两个正垂斜面切削，两面均经过左端面内的一条水平直径 AE。'],
                'goal': '补全截交线的水平投影。',
                'solution_steps': ['标共同直径 AE，识别它是两个截线半椭圆的短轴。',
                                   '取最高点 C（长轴端），由前/侧投影定位水平点 c。',
                                   '补重影一般点 B/D，按 a-b-c-d-e 连成半椭圆。'],
                'answer_summary': '两条空间半椭圆上下对称，水平投影完全重合，只画一个半椭圆；共同直径 AE 的水平投影已知。',
                'parameter_note': '原例无数字尺寸；以下坐标、长度和角度为保持原题拓扑与几何关系的独立自拟复现。',
                'book_numeric_givens': [],
                'required_structure': ['同轴阶梯圆柱', '大柱端两对称正垂切面，共同直径', '不能替换成单个斜切柱'],
                'point_methods': ['圆柱积聚', '半椭圆轴端', '上下重影分支'],
                'implementation_cautions': [],
                'given_view_descriptions': ['front:切后轮廓', 'left:圆形积聚投影', 'top:除所求半椭圆外的轮廓'],
                'solution_view_descriptions': ['top:截交线']},
 'ch4-ex-4-4': {'id': 'ch4-ex-4-4',
                'category': 'numbered',
                'example_number': '4-4',
                'title': '接头左槽口与右凸榫',
                'source_pages': [137, 138, 139],
                'source_pdf_pages': [144, 145, 146],
                'source_figures': ['4-23', '4-24'],
                'known': ['给接头部分正面、水平投影及圆柱侧投影。左槽由两个正平面 P/Q 和一个侧平面 R 构成；右凸榫由上下两个水平面与一个侧平面切圆柱形成。'],
                'goal': '补全接头正面、水平投影。',
                'solution_steps': ['在圆柱积聚侧圆上求左槽四条侧垂素线 AA0/BB0/CC0/DD0，再传正面。',
                                   '求槽底侧平面 R 的两段圆弧，以及 P-R、Q-R 的交线。',
                                   '用两水平面与侧平面的同类方法求右凸榫及相应平面互交线。',
                                   '清除被切除的旧轮廓，按最终实体判实虚。'],
                'answer_summary': '左槽侧壁与圆柱交四条轴向直线，槽底与圆柱交两圆弧；左右槽底的平面互交棱不可漏。槽底两条正平面/侧平面交棱在正视被柱面挡住，用虚线。右端是原圆柱削出凸榫，不是另接细圆柱。',
                'parameter_note': '原例无数字尺寸；以下坐标、长度和角度为保持原题拓扑与几何关系的独立自拟复现。',
                'book_numeric_givens': [],
                'required_structure': ['单一圆柱的左端贯通槽', '同一圆柱的右端上下切削凸榫', '真实差集后一个封闭实体'],
                'point_methods': ['素线', '侧平面截圆', '多截平面相交'],
                'implementation_cautions': ['图 4-24a/b/c 是同例分步解答，d 为结果，不得算四道新题。',
                                            '用阶梯圆柱替代右凸榫会改变俯视与侧视，是结构性错误。'],
                'given_view_descriptions': ['front:局部轮廓', 'top:局部槽口', 'left:圆及已知定位'],
                'solution_view_descriptions': ['front:槽口截线与隐棱', 'top:右凸榫及缺失轮廓']},
 'ch4-ex-4-5': {'id': 'ch4-ex-4-5',
                'category': 'numbered',
                'example_number': '4-5',
                'title': '带三棱柱通孔的圆柱复合切削',
                'source_pages': [139, 140],
                'source_pdf_pages': [146, 147],
                'source_figures': ['4-25'],
                'known': ['侧垂圆柱有侧垂三棱柱通孔；被水平面和正垂面截去左上部分。给完整切后正面投影、侧圆和孔三角形的部分侧投影。体前后对称。'],
                'goal': '补全侧面投影，作切后水平投影。',
                'solution_steps': ['标水平切面与左端面、柱面交线及两切面交棱；标正垂斜面与外柱面的椭圆弧。',
                                   '求孔三条轴向棱与斜切平面的 A/B/C，得到孔壁与切面交三角形。',
                                   '利用柱面与孔壁积聚投影完成侧视。',
                                   '先取斜截弧最前/最后点 VI/VII，再补 VIII/IX；作孔口三角形和仍存在的孔壁棱。'],
                'answer_summary': '外边界含水平切段、椭圆弧和两切面交边；斜面上的孔口是三角形。三棱柱孔三条仍存的轴向棱在水平投影中为虚线；其余所求边均可见或与可见投影重合。',
                'parameter_note': '原例无数字尺寸；以下坐标、长度和角度为保持原题拓扑与几何关系的独立自拟复现。',
                'book_numeric_givens': [],
                'required_structure': ['真实三棱柱贯穿孔', '水平与正垂斜面形成分段屋面', '孔口/孔壁/外截线均保留'],
                'point_methods': ['柱面积聚', '孔棱求交', '多平面截线', '轮廓极值取点'],
                'implementation_cautions': [],
                'given_view_descriptions': ['front:切后完整投影', 'left:圆与孔三角形，缺部分外截线'],
                'solution_view_descriptions': ['left:完整投影', 'top:完整投影']},
 'ch4-ex-4-6': {'id': 'ch4-ex-4-6',
                'category': 'numbered',
                'example_number': '4-6',
                'title': '正平面切圆锥所得双曲线',
                'source_pages': [141, 142],
                'source_pdf_pages': [148, 149],
                'source_figures': ['4-26'],
                'known': ['铅垂轴圆锥被正平面 P 切去前方一部分，已给三维关系及水平投影 PH。'],
                'goal': '补出 P 与圆锥面交线的正面投影。',
                'solution_steps': ['先求交线与底圆的端点 A/E。',
                                   '用水平辅助纬圆求对称轴上的最高点 C。',
                                   '由任取 B/D 的水平投影，作过锥顶的素线定位正投影。',
                                   '按 a′-b′-c′-d′-e′连接可见双曲线段。'],
                'answer_summary': '与锥轴平行而不过轴的 P 截圆锥面为双曲线的一支；其 V 投影反映真形。有限实体的截面还由底面弦闭合，不能画无限双曲线全支。',
                'parameter_note': '原例无数字尺寸；以下坐标、长度和角度为保持原题拓扑与几何关系的独立自拟复现。',
                'book_numeric_givens': [],
                'required_structure': ['铅垂圆锥', '偏轴正平截平面', '仅保留有限双曲线弧及底弦'],
                'point_methods': ['底圆端点', '纬圆求顶点', '素线取一般点'],
                'implementation_cautions': [],
                'given_view_descriptions': ['front:圆锥与切除辅助轮廓', 'top:截平面及底圆定位'],
                'solution_view_descriptions': ['front:双曲线弧']},
 'ch4-ex-4-7': {'id': 'ch4-ex-4-7',
                'category': 'numbered',
                'example_number': '4-7',
                'title': '圆锥斜截椭圆、真形及侧视',
                'source_pages': [142, 143],
                'source_pdf_pages': [149, 150],
                'source_figures': ['4-27'],
                'known': ['铅垂圆锥被正垂面 P 截去左上端，切平面不经过锥顶、不截底面，属于完整椭圆截线。给切后正面与相关原体投影。'],
                'goal': '作截交线水平投影、断面真形，并补切后圆锥侧面投影。',
                'solution_steps': ['以左右素线交点 I/II 为真长轴端，求水平点 1/2。',
                                   '取 I/II 真长中点，用纬圆定位短轴端 III/IV。',
                                   '求最前/最后素线上的 V/VI（侧视相切点），补一般点 VII/VIII。',
                                   '按 1-7-3-5-2-6-4-8 闭合水平椭圆；用与 P 平行的新投影面、保留有符号深度作断面真形。',
                                   '投到侧视并修剪原轮廓，曲线在 V/VI 与存留轮廓相切。'],
                'answer_summary': '截线为空间平面椭圆；H 投影为椭圆但长轴被缩短，真形须另经换面/距离转移。侧视的 V/VI 是轮廓相切点，不应漏掉。',
                'parameter_note': '原例无数字尺寸；以下坐标、长度和角度为保持原题拓扑与几何关系的独立自拟复现。',
                'book_numeric_givens': [],
                'required_structure': ['圆锥完整椭圆截面', '真形辅助视图', '侧面轮廓切点与裁剪'],
                'point_methods': ['轴端点', '纬圆', '换面真形', '轮廓切点'],
                'implementation_cautions': [],
                'given_view_descriptions': ['front:截面积聚直线与切后轮廓', 'top:原底圆/锥轴'],
                'solution_view_descriptions': ['top:截线', 'auxiliary:断面真形', 'left:切后实体']},
 'ch4-ex-4-8': {'id': 'ch4-ex-4-8',
                'category': 'numbered',
                'example_number': '4-8',
                'title': '侧向圆锥经 P/Q/R 三平面切削',
                'source_pages': [143, 144, 145],
                'source_pdf_pages': [150, 151, 152],
                'source_figures': ['4-28'],
                'known': ['圆锥轴为侧垂线、锥顶在左；正垂面 P 的延长面通过锥顶 S，Q 是侧平面，正垂面 R 平行未切圆锥的最高素线。三个截面形成分段切口，切去左上部分。'],
                'goal': '补全切后侧面投影，并作水平投影。',
                'solution_steps': ['标 P 与底面正垂弦 I/II，P 与圆锥面的两素线 I-III、II-IV，以及 P-Q 交棱 III-IV。',
                                   'Q 与锥面为侧平圆上的两弧 III-V、IV-VI；Q-R 交棱为 V-VI。',
                                   'R 平行锥面的一条素线，截线是抛物线 V-VII-VI；先作最低素线上的顶点 VII，再用过 S 的素线取 VIII/IX。',
                                   '保留 V/VI 右方原前/后素线，删除其左方被切除的段。'],
                'answer_summary': '同一个切口中同时出现两条素线、侧平圆弧、抛物线及两条截平面互交棱。三平面的有效面域不同，不能把全锥与三个半空间简单统一相交后得到另一个模型。',
                'parameter_note': '原例无数字尺寸；以下坐标、长度和角度为保持原题拓扑与几何关系的独立自拟复现。',
                'book_numeric_givens': [],
                'required_structure': ['锥轴 x、左顶右底', 'P 过锥顶的延长面', 'Q 侧平阶面', 'R 抛物截面', '分段切口布尔差集'],
                'point_methods': ['两素线', '侧平圆', '抛物线素线法', '多平面交线'],
                'implementation_cautions': [],
                'given_view_descriptions': ['front:分段切后投影', 'left:待补底圆/辅助轮廓'],
                'solution_view_descriptions': ['left:完整切后投影', 'top:完整切后投影']},
 'ch4-ex-4-9': {'id': 'ch4-ex-4-9',
                'category': 'numbered',
                'example_number': '4-9',
                'title': '球的正垂斜截与俯视轮廓',
                'source_pages': [145, 146],
                'source_pdf_pages': [152, 153],
                'source_figures': ['4-30'],
                'known': ['球被正垂面切去左上部分；给切后正面投影，水平投影中原球轮廓尚未确定。'],
                'goal': '补全球被截后的水平投影。',
                'solution_steps': ['由正平直径 AB 求 H 投影短轴 a/b。',
                                   '取 AB 中点，借球面水平纬圆求正垂直径 CD，得到 H 椭圆长轴 c/d。',
                                   '求截圆与球上/下分界大圆的 E/F，作为 H 椭圆与原球轮廓的切点。',
                                   '依次连 a-e-c-b-d-f-a，删除 E/F 左侧不存在的原球轮廓弧。'],
                'answer_summary': '空间截线真形为圆，H 投影为椭圆；CD 的 H 投影为长轴，AB 的 H 投影为短轴。原球 H 轮廓只保留 E/F 右侧部分。',
                'parameter_note': '原例无数字尺寸；以下坐标、长度和角度为保持原题拓扑与几何关系的独立自拟复现。',
                'book_numeric_givens': [],
                'required_structure': ['球的单个斜截口', '左上切除方向', '切圆及存留球轮廓联合裁剪'],
                'point_methods': ['球纬圆', '投影椭圆轴端', '切点/轮廓存留'],
                'implementation_cautions': [],
                'given_view_descriptions': ['front:截后完整投影', 'top:待定球轮廓'],
                'solution_view_descriptions': ['top:截圆椭圆和修剪轮廓']},
 'ch4-ex-4-10': {'id': 'ch4-ex-4-10',
                 'category': 'numbered',
                 'example_number': '4-10',
                 'title': '球阀阀芯：双侧平切、侧向通孔与贯通槽',
                 'source_pages': [146, 147, 148],
                 'source_pdf_pages': [153, 154, 155],
                 'source_figures': ['4-31'],
                 'known': ['给阀芯正面投影，以及其侧垂圆柱孔的侧面投影。阀芯左右、前后对称：球左右两侧被侧平面截圆，轴向圆孔沿 x，上部前后贯通凹槽由两侧平面及一水平底面构成。'],
                 'goal': '补出阀芯水平、侧面投影。',
                 'solution_steps': ['作左右侧圆、孔的 H/W 投影，孔的 H 轮廓为虚线。',
                                    '延展槽侧平面在 V 的投影，求球截圆半径，作左右槽壁圆弧在 W 的真形。',
                                    '延展槽底水平面，求前后两圆弧的 H 真形；作槽底/槽壁两条正垂交棱。',
                                    '仅保留两侧截面之间的球 H 轮廓与槽底以下的球 W 轮廓；清除临时原球弧。'],
                 'answer_summary': '球体有两平切端、一个侧向通孔、一个贯通 y 的上槽。槽左右弧 W 投影重合，按可见左弧画实线；槽底与两槽壁交棱的 W 重影线被球遮挡，用虚线。',
                 'parameter_note': '原例无数字尺寸；以下坐标、长度和角度为保持原题拓扑与几何关系的独立自拟复现。',
                 'book_numeric_givens': [],
                 'required_structure': ['球双侧截切', '穿通 x 圆孔', '前后贯通上凹槽', '一个封闭真实差集实体'],
                 'point_methods': ['球平面截圆', '孔投影', '槽平面互交', '逐区间轮廓裁剪'],
                 'implementation_cautions': [],
                 'given_view_descriptions': ['front:阀芯完整投影', 'left:孔圆', 'top/left:其余原球轮廓待定'],
                 'solution_view_descriptions': ['top:完整阀芯', 'left:完整阀芯']},
 'ch4-ex-4-11': {'id': 'ch4-ex-4-11',
                 'category': 'numbered',
                 'example_number': '4-11',
                 'title': '圆柱—环面组合回转体的对称正平切口',
                 'source_pages': [149, 150],
                 'source_pdf_pages': [156, 157],
                 'source_figures': ['4-33'],
                 'known': ['给同轴上/下圆柱与中间环面形成的组合体；前后对称正平面 P/Q 各切去一部分。图 4-33 的表面为顶面、上柱面、环面、下柱面、底面。'],
                 'goal': '补全切后正面投影。',
                 'solution_steps': ['作 P 与底面交线 AG、下柱面交线 BA/FG。',
                                    '求 P 与环面交线的最低连接点 B/F、最高点 D；以通过各点的水平纬圆求一般点 C/E。',
                                    '依次连接 BCDEF，与直线边界拼接；裁去前后截切范围内的原接合圆投影。'],
                 'answer_summary': '前后截线 V 投影重合且反映真形；前线可见，后线不可见，重合取实线。环面截线为左右对称非圆曲线，不能用一段圆弧任意拟合。',
                 'parameter_note': '原例无数字尺寸；以下坐标、长度和角度为保持原题拓扑与几何关系的独立自拟复现。',
                 'book_numeric_givens': [],
                 'required_structure': ['真实内凹环面过渡', '直接接下柱，无环形平台', '两平行正平面前后切削'],
                 'point_methods': ['组合面分段截交', '环面纬圆', '最高/最低连接点'],
                 'implementation_cautions': [],
                 'given_view_descriptions': ['front:原组合体与待定切线', 'top:切后平面边界'],
                 'solution_view_descriptions': ['front:截线与存留轮廓']},
 'ch4-ex-4-12': {'id': 'ch4-ex-4-12',
                 'category': 'numbered',
                 'example_number': '4-12',
                 'title': '侧垂四棱柱单端穿入半球',
                 'source_pages': [150, 151, 152],
                 'source_pdf_pages': [157, 158, 159],
                 'source_figures': ['4-34'],
                 'known': ['侧垂四棱柱从左侧全部穿入上半球，未从右侧穿出，两体有共同前后对称面。给相贯体部分 V/H 与侧视定位。'],
                 'goal': '作相贯线并补全正面、水平投影。',
                 'solution_steps': ['上/下水平棱面分别截半球得到不同半径的水平圆弧 ABC、DEF，先求公共对称面内 B/E 再作弧。',
                                    '前后正平棱面分别截球得到相互对称、V 重合的圆弧 AD/CF。',
                                    '连接四段弧；只保留棱柱伸出球面部分的轮廓，删除埋入球内的原棱。'],
                 'answer_summary': '相贯线由四个不同平面内的圆弧构成闭环；上水平弧 H 可见，下水平弧 H 隐藏，前后正平圆弧 V 重合按前弧实线。',
                 'parameter_note': '原例无数字尺寸；以下坐标、长度和角度为保持原题拓扑与几何关系的独立自拟复现。',
                 'book_numeric_givens': [],
                 'required_structure': ['上半球+单端进入的侧垂矩形棱柱', '真并集', '四段圆弧闭环'],
                 'point_methods': ['球与水平/正平面截圆', '面面交接点', '并集裁边'],
                 'implementation_cautions': [],
                 'given_view_descriptions': ['front/top:未完成相贯边界', 'left:棱柱/半球定位'],
                 'solution_view_descriptions': ['front:相贯线与轮廓', 'top:相贯线与轮廓']},
 'ch4-ex-4-13': {'id': 'ch4-ex-4-13',
                 'category': 'numbered',
                 'example_number': '4-13',
                 'title': '半球上的偏置铅垂圆柱通孔',
                 'source_pages': [154, 155, 156],
                 'source_pdf_pages': [161, 162, 163],
                 'source_figures': ['4-38'],
                 'known': ['半球中穿通一铅垂圆柱孔，孔轴在球心左方，孔与球有共同前后对称面；底孔口在半球底面内。给孔的积聚圆及原体定位。'],
                 'goal': '补全穿孔半球正面、侧面投影。',
                 'solution_steps': ['识别上孔口为空间闭曲线、下孔口为底面水平圆。',
                                    '在 H 孔圆取最左/右 A/E 和最前/后 C/G；A/E 也是本图最高/最低点，借球面辅助圆作 C/G。',
                                    '补 B/D/F/H，按圆周顺序连接 V/W 投影。',
                                    '柱孔壁的最左/右、最前/后转向轮廓只延至孔口。'],
                 'answer_summary': '上口是非平面空间曲线，其 H 投影恰为孔圆；V 前后分支重合。相贯线在左半球，W 孔口线均可见；孔壁转向轮廓为隐藏线。下口圆仍存在，不得漏掉。',
                 'parameter_note': '原例无数字尺寸；以下坐标、长度和角度为保持原题拓扑与几何关系的独立自拟复现。',
                 'book_numeric_givens': [],
                 'required_structure': ['偏置圆柱贯通孔', '空间上口+平面底口', '保留真实孔壁'],
                 'point_methods': ['柱面积聚', '球辅助圆', '特殊点+一般点', '孔壁截断'],
                 'implementation_cautions': [],
                 'given_view_descriptions': ['top:半球及孔圆', 'front/left:原体轮廓待补'],
                 'solution_view_descriptions': ['front:孔口与孔壁轮廓', 'left:孔口与孔壁轮廓']},
 'ch4-ex-4-14': {'id': 'ch4-ex-4-14',
                 'category': 'numbered',
                 'example_number': '4-14',
                 'title': '圆柱单端穿入圆锥的相贯线',
                 'source_pages': [156, 157, 158, 159],
                 'source_pdf_pages': [163, 164, 165, 166],
                 'source_figures': ['4-39', '4-41'],
                 'known': ['侧垂圆柱从左方全部穿入铅垂圆锥，两轴所在前后对称面共用，柱右端在锥内；相贯线为一条闭合空间曲线。给相贯体部分三视图。'],
                 'goal': '作相贯线并补全水平投影。',
                 'solution_steps': ['用公共正平对称面 N 作最高 B、最低 A。',
                                    '用通过柱轴的水平面 P 作最前/后 C/D，并据此截断圆柱俯视转向轮廓。',
                                    '用过锥顶且与柱面相切的两个侧垂辅助面 Q/S 作 E/F，限定相贯范围。',
                                    '另取水平面 R，柱上截两素线、锥上截纬圆；共同点 G/H 才是相贯点。',
                                    '按圆柱侧积聚圆的参数顺序连接，H 上上半柱面弧可见，下半弧隐藏。'],
                 'answer_summary': 'V 前后分支重合为可见线；H 的 cebfd 可见，dhagc 隐藏（书中字母顺序）。E/F 是界限构造点，书中明确说难以直接作最右点，不能把 '
                                   'E/F 标成精确最右极值。',
                 'parameter_note': '图 4-39 本身无数字尺寸；采用表 4-3 明确用于图 4-39 的建模尺寸。世界坐标位置是等价改写。',
                 'book_numeric_givens': [{'parameter': 'cone_radius',
                                          'value': 25,
                                          'unit': 'mm',
                                          'source': '表4-3第2步',
                                          'pages': [174]},
                                         {'parameter': 'cone_height',
                                          'value': 50,
                                          'unit': 'mm',
                                          'source': '表4-3第2步',
                                          'pages': [174]},
                                         {'parameter': 'cylinder_radius',
                                          'value': 12,
                                          'unit': 'mm',
                                          'source': '表4-3第4步',
                                          'pages': [175]},
                                         {'parameter': 'cylinder_length',
                                          'value': 35,
                                          'unit': 'mm',
                                          'source': '表4-3第4步，局部Z方向-35',
                                          'pages': [175]},
                                         {'parameter': 'cylinder_axis_height',
                                          'value': 15,
                                          'unit': 'mm',
                                          'source': '表4-3第5步上移15',
                                          'pages': [175]}],
                 'required_structure': ['铅垂锥+左侧侧垂柱的真实并集', '一条有限闭环', '辅助平面两类法'],
                 'point_methods': ['水平辅助平面', '过锥顶的柱面切平面', '柱面积聚法对照'],
                 'implementation_cautions': ['图 4-40 为实物形状类比，不把其孔、法兰等添加到本例模型。',
                                             '表 4-3 明确是图 4-39 的建模复现，不重复算一道新例题。'],
                 'given_view_descriptions': ['front/left:形状与积聚圆', 'top:原体/部分边界，柱轮廓端点待定'],
                 'solution_view_descriptions': ['front:相贯线', 'top:相贯线及柱轮廓裁剪']},
 'ch4-ex-4-15': {'id': 'ch4-ex-4-15',
                 'category': 'numbered',
                 'example_number': '4-15',
                 'title': '偏轴圆台与球相贯',
                 'source_pages': [159, 160, 161],
                 'source_pdf_pages': [166, 167, 168],
                 'source_figures': ['4-42', '4-43b'],
                 'known': ['圆台轴不通过球心，圆台从球左上全部穿入；两体共用前后对称面。两个曲面均无圆柱式积聚投影。'],
                 'goal': '求相贯线并补全侧面投影。',
                 'solution_steps': ['公共正平对称面 S 中求圆台最左/右素线上的 A/B。',
                                    '过台轴的侧平面 T 求圆台最前/后素线上的 C/D，用作 W 转向轮廓终点。',
                                    '在 A 与 C/D 的高度之间取水平辅助面 P，同时截球和圆台为两圆，两圆交点 E/F 是一般点。',
                                    '按原曲线次序连接各视图并判实虚。'],
                 'answer_summary': 'H 相贯线全部可见；V 前后支重合画实线；W 图 c″e″a″f″d″可见，d″b″c″不可见。圆台表面的 C/D '
                                   '是其侧视轮廓上的交点，不能滥称所有方向的全局极值。',
                 'parameter_note': '原例无数字尺寸；以下坐标、长度和角度为保持原题拓扑与几何关系的独立自拟复现。',
                 'book_numeric_givens': [],
                 'required_structure': ['偏轴真实圆台', '完整球', '单端插入布尔并集', '侧视隐藏相贯弧'],
                 'point_methods': ['公共对称面', '侧平辅助面', '水平辅助两圆求交'],
                 'implementation_cautions': ['图 4-43a 是轴承盖实物类比，不把其孔、底板或局部截取添加到例题的球+实心台模型。'],
                 'given_view_descriptions': ['front/top:原体与已知相贯定位', 'left:台轮廓端点待定'],
                 'solution_view_descriptions': ['front/top/left:相贯线', 'left:补全轮廓']},
 'ch4-ex-4-16': {'id': 'ch4-ex-4-16',
                 'category': 'numbered',
                 'example_number': '4-16',
                 'title': '斜交圆柱相贯',
                 'source_pages': [161, 162, 163],
                 'source_pdf_pages': [168, 169, 170],
                 'source_figures': ['4-44'],
                 'known': ['大圆柱轴为侧垂线，小圆柱轴为正平斜线；小柱从左上全部穿进大柱上半柱面，两体共用前后对称面。'],
                 'goal': '求两圆柱相贯线并补全水平投影。',
                 'solution_steps': ['用公共正平面 P 求 A/B，均在大柱最高素线上，同时是相贯线最高点和最左/右点。',
                                    '取与小柱相切的前后正平面 Q/R，得最前/后 C/D，也是最低点、H 轮廓终点。',
                                    '取一般正平辅助面 S/T，同时截两柱成素线，求 E/F/G/H。',
                                    '按 A-E-C-F-B-H-D-G-A 次序连接；按小柱上/下半面区分 H 显隐。'],
                 'answer_summary': 'H 曲线 c-f-b-h-d 可见，d-g-a-e-c 隐藏；V 前后支重合而画可见实线。不能套垂直相交柱的对称曲线形状。',
                 'parameter_note': '原例无数字尺寸；以下坐标、长度和角度为保持原题拓扑与几何关系的独立自拟复现。',
                 'book_numeric_givens': [],
                 'required_structure': ['斜交双圆柱真实并集', '两轴同一正平面', '单端穿入、单闭环'],
                 'point_methods': ['正平辅助面', '两组素线求交', '切平面特殊点', '实虚支序'],
                 'implementation_cautions': [],
                 'given_view_descriptions': ['front/left:已知柱形', 'top:部分轮廓端点待定'],
                 'solution_view_descriptions': ['front:相贯线', 'top:相贯线及完整轮廓']},
 'ch4-ex-4-17': {'id': 'ch4-ex-4-17',
                 'category': 'numbered',
                 'example_number': '4-17',
                 'title': '半球—大圆柱—小圆柱三体组合相贯',
                 'source_pages': [164, 165],
                 'source_pdf_pages': [171, 172],
                 'source_figures': ['4-47'],
                 'known': ['大铅垂圆柱上接相切半球；左侧小侧垂圆柱的轴通过球心，且位于球—大柱接合高度。小柱上半穿入球，下半穿入大柱。'],
                 'goal': '求三体组合相贯线。',
                 'solution_steps': ['球与小柱以同一水平轴看作同轴回转体，上段相贯为侧平半圆。',
                                    '小柱下半与大铅垂柱相交，用两柱积聚性求下段空间曲线。',
                                    '在前/后两处三面公共点拼接上下段；只保留最终整体的边界。'],
                 'answer_summary': '上段平面半圆和下段两柱空间曲线接成一个闭环；球与大柱相切圆不画。H 上段积聚成可见直线，下段落在大柱积聚圆上并被小柱上表面遮挡而为虚线。',
                 'parameter_note': '原例无数字尺寸；以下坐标、长度和角度为保持原题拓扑与几何关系的独立自拟复现。',
                 'book_numeric_givens': [],
                 'required_structure': ['半球与大柱相切', '小柱轴经过球心', '分属两对曲面的上下相贯段', '两处三面共同点'],
                 'point_methods': ['同轴回转体交圆', '两柱积聚', '三面共点接合'],
                 'implementation_cautions': [],
                 'given_view_descriptions': ['front/top/left:基本形体与待补相贯边界'],
                 'solution_view_descriptions': ['front/top:组合相贯线', 'left:按积聚圆对应']},
 'ch4-fig-4-3': {'id': 'ch4-fig-4-3',
                 'title': '正五棱柱表面重影点 F/G',
                 'known': ['五棱柱三视图和重合的 f′/(g′)，F 正视可见、G 正视不可见。'],
                 'goal': 'F/G 的水平、侧面投影。',
                 'category': 'supplemental',
                 'example_number': None,
                 'source_pages': [117],
                 'source_pdf_pages': [124],
                 'source_figures': ['4-3'],
                 'parameter_note': '图示无数字尺寸；配置为独立自拟，保持原图结构和分支。',
                 'book_numeric_givens': [],
                 'solution_steps': ['F 属前面 BB0A0A，G 属后面 DD0E0E；各自由所属面积聚图定位，再传第三视图。'],
                 'answer_summary': 'F 属前面 BB0A0A，G 属后面 DD0E0E；各自由所属面积聚图定位，再传第三视图。',
                 'required_structure': ['正五棱柱，必须保留同正投影不同前后面的两个空间点。'],
                 'point_methods': ['平面积聚'],
                 'given_view_descriptions': ['front/top/left:棱柱', 'front:F可见/G不可见共点'],
                 'solution_view_descriptions': ['top:F/G', 'left:F/G']},
 'ch4-fig-4-4': {'id': 'ch4-fig-4-4',
                 'title': '三棱锥表面点 D/E 与三种面内线法',
                 'known': ['三棱锥两面投影，重合的 d/(e)，D 在可见侧面 SAB，E 在不可见底面 ABC。'],
                 'goal': '求 d′/e′，D 分别用三法。',
                 'category': 'supplemental',
                 'example_number': None,
                 'source_pages': [117, 118],
                 'source_pdf_pages': [124, 125],
                 'source_figures': ['4-4a', '4-4b', '4-4c'],
                 'parameter_note': '图示无数字尺寸；配置为独立自拟，保持原图结构和分支。',
                 'book_numeric_givens': [],
                 'solution_steps': ['E 从底面积聚正投影定位；D 可过锥顶作 SD、过 D 作平行 AB 的 DG，或过 D 作面内任意线 MN。三法同解。'],
                 'answer_summary': 'E 从底面积聚正投影定位；D 可过锥顶作 SD、过 D 作平行 AB 的 DG，或过 D 作面内任意线 MN。三法同解。',
                 'required_structure': ['真实三棱锥与同 H 投影的侧面/底面两个点。'],
                 'point_methods': ['锥顶连线', '平行已知边', '任意面内直线'],
                 'given_view_descriptions': ['front/top:棱锥', 'top:D可见/E不可见共点'],
                 'solution_view_descriptions': ['front:D/E；D三法对照']},
 'ch4-fig-4-9': {'id': 'ch4-fig-4-9',
                 'title': '圆柱表面可见/不可见重影点 A/B',
                 'known': ['铅垂圆柱和重合的 a′/(b′)，A 在前、B 在后，两点均在左半柱面。'],
                 'goal': '作 A/B 的 H/W 投影。',
                 'category': 'supplemental',
                 'example_number': None,
                 'source_pages': [121],
                 'source_pdf_pages': [128],
                 'source_figures': ['4-9'],
                 'parameter_note': '图示无数字尺寸；配置为独立自拟，保持原图结构和分支。',
                 'book_numeric_givens': [],
                 'solution_steps': ['以 H 圆与已知 x 的两根配前/后分支，再传侧投影；两点 W 均可见。'],
                 'answer_summary': '以 H 圆与已知 x 的两根配前/后分支，再传侧投影；两点 W 均可见。',
                 'required_structure': ['铅垂圆柱而非圆锥积聚。'],
                 'point_methods': ['柱面积聚'],
                 'given_view_descriptions': ['front/top/left:柱体', 'front:A可见/B不可见共点'],
                 'solution_view_descriptions': ['top:A/B', 'left:A/B']},
 'ch4-fig-4-11': {'id': 'ch4-fig-4-11',
                  'title': '圆锥表面点 A：素线与纬圆两法',
                  'known': ['铅垂圆锥三视图及可见正投影 a′；A 在前、左半锥面。'],
                  'goal': '求 a/a″，两法同解。',
                  'category': 'supplemental',
                  'example_number': None,
                  'source_pages': [122, 123],
                  'source_pdf_pages': [129, 130],
                  'source_figures': ['4-11a', '4-11b'],
                  'parameter_note': '图示无数字尺寸；配置为独立自拟，保持原图结构和分支。',
                  'book_numeric_givens': [],
                  'solution_steps': ['素线法先延锥顶-A 至底圆取前支；纬圆法用 A 高度求实际纬圆半径再取前支。'],
                  'answer_summary': '素线法先延锥顶-A 至底圆取前支；纬圆法用 A 高度求实际纬圆半径再取前支。',
                  'required_structure': ['圆锥三投影均无柱面积聚性。'],
                  'point_methods': ['素线法', '纬圆法'],
                  'given_view_descriptions': ['front/top/left:锥体', 'front:A'],
                  'solution_view_descriptions': ['top:A', 'left:A']},
 'ch4-fig-4-12': {'id': 'ch4-fig-4-12',
                  'title': '球面点 A 的辅助圆定位',
                  'known': ['球三视图和可见 a′；A 在上、左、前半球。'],
                  'goal': '求 a/a″。',
                  'category': 'supplemental',
                  'example_number': None,
                  'source_pages': [123],
                  'source_pdf_pages': [130],
                  'source_figures': ['4-12'],
                  'parameter_note': '图示无数字尺寸；配置为独立自拟，保持原图结构和分支。',
                  'book_numeric_givens': [],
                  'solution_steps': ['由高度平面与球求纬圆，在 H 选择前半圆点，再宽相等传 W；H/W 均可见。'],
                  'answer_summary': '由高度平面与球求纬圆，在 H 选择前半圆点，再宽相等传 W；H/W 均可见。',
                  'required_structure': ['完整球；辅助圆半径不同于球半径。'],
                  'point_methods': ['水平辅助圆'],
                  'given_view_descriptions': ['front/top/left:球', 'front:A'],
                  'solution_view_descriptions': ['top:A', 'left:A']},
 'ch4-fig-4-13': {'id': 'ch4-fig-4-13',
                  'title': '环面四个正面重影点 E/F/G/H',
                  'known': ['环面及四点同正投影，按由前到后 E/F/G/H；四点在上半环面。'],
                  'goal': '作四点 H 投影。',
                  'category': 'supplemental',
                  'example_number': None,
                  'source_pages': [123, 124],
                  'source_pdf_pages': [130, 131],
                  'source_figures': ['4-13'],
                  'parameter_note': '图示无数字尺寸；配置为独立自拟，保持原图结构和分支。',
                  'book_numeric_givens': [],
                  'solution_steps': ['E/H 属前/后外环面，F/G 属前/后内环面；同高度有内外两纬圆，每圆再取前后两根。四点 H 均可见。'],
                  'answer_summary': 'E/H 属前/后外环面，F/G 属前/后内环面；同高度有内外两纬圆，每圆再取前后两根。四点 H 均可见。',
                  'required_structure': ['环孔存在，保留四个真实分支。'],
                  'point_methods': ['内外环面水平纬圆'],
                  'given_view_descriptions': ['front/top:环面', 'front:四点排序与重影'],
                  'solution_view_descriptions': ['top:E/F/G/H']},
 'ch4-fig-4-16': {'id': 'ch4-fig-4-16',
                  'title': '三棱锥正垂截交三角形及真形',
                  'known': ['三棱锥 SABC 和正垂截平面 P。'],
                  'goal': '截交线三面投影及断面真形。',
                  'category': 'supplemental',
                  'example_number': None,
                  'source_pages': [127, 128, 129],
                  'source_pdf_pages': [134, 135, 136],
                  'source_figures': ['4-16a', '4-16b', '4-16c'],
                  'parameter_note': '图示无数字尺寸；配置为独立自拟，保持原图结构和分支。',
                  'book_numeric_givens': [],
                  'solution_steps': ['I/II/III 分别在 SA/SB/SC，与 P 共面；H 三边可见，W 的 SBC 上边隐藏；保留 V、替换 H 使新轴平行 Pv '
                                     '求真形。'],
                  'answer_summary': 'I/II/III 分别在 SA/SB/SC，与 P 共面；H 三边可见，W 的 SBC 上边隐藏；保留 V、替换 H 使新轴平行 Pv '
                                    '求真形。',
                  'required_structure': ['截平面仅切三条侧棱，不切底面。'],
                  'point_methods': ['棱平面求交', '换面真形'],
                  'given_view_descriptions': ['front/top/left:原锥', 'front:P积聚线'],
                  'solution_view_descriptions': ['front/top/left:截交三角形', 'auxiliary:真形']},
 'ch4-fig-4-17': {'id': 'ch4-fig-4-17',
                  'title': '五棱柱切去左上角与五边形断面真形',
                  'known': ['正五棱柱正/水平投影，用正垂 P 切去左上部分；切面同时截侧面与顶面。'],
                  'goal': '截线、切后三视图、断面真形。',
                  'category': 'supplemental',
                  'example_number': None,
                  'source_pages': [129, 130],
                  'source_pdf_pages': [136, 137],
                  'source_figures': ['4-17a', '4-17b'],
                  'parameter_note': '图示无数字尺寸；配置为独立自拟，保持原图结构和分支。',
                  'book_numeric_givens': [],
                  'solution_steps': ['截线为 F-G-H-I-J 五边形；F/G/J 在三条侧棱，H/I 在顶面边；顶面交线 HI 为正垂线。W 原 AA0 的被切段与仍存 '
                                     'CC0 投影重合，相关段改虚线而非全部删除。'],
                  'answer_summary': '截线为 F-G-H-I-J 五边形；F/G/J 在三条侧棱，H/I 在顶面边；顶面交线 HI 为正垂线。W 原 AA0 的被切段与仍存 CC0 '
                                    '投影重合，相关段改虚线而非全部删除。',
                  'required_structure': ['切平面必须到达顶面，不能替换成只切五条侧棱的通用斜截五棱柱。'],
                  'point_methods': ['有限棱/面交点', '无轴换面真形'],
                  'given_view_descriptions': ['front:切后图', 'top:原棱柱'],
                  'solution_view_descriptions': ['top/left:切后图', 'auxiliary:五边形真形']},
 'ch4-fig-4-18': {'id': 'ch4-fig-4-18',
                  'title': '缺口三棱锥：水平/正垂两切面',
                  'known': ['三棱锥有一侧缺口，给其正投影；由水平面和正垂面切出，SA 中段 GD 被删除。'],
                  'goal': '补全 H/W。',
                  'category': 'supplemental',
                  'example_number': None,
                  'source_pages': [130, 131],
                  'source_pdf_pages': [137, 138],
                  'source_figures': ['4-18a', '4-18b'],
                  'parameter_note': '图示无数字尺寸；配置为独立自拟，保持原图结构和分支。',
                  'book_numeric_givens': [],
                  'solution_steps': ['水平面侧截线 DE/DF 分别平行底边 AB/AC；斜面交线 GE/GF；两面交棱 EF 为正垂线。SA 仅 SG、DA 存在，中间 GD '
                                     '真实不存在。'],
                  'answer_summary': '水平面侧截线 DE/DF 分别平行底边 AB/AC；斜面交线 GE/GF；两面交棱 EF 为正垂线。SA 仅 SG、DA 存在，中间 GD '
                                    '真实不存在。',
                  'required_structure': ['凹缺口，锥顶和底部都保留，不能作单个半空间斜切。'],
                  'point_methods': ['同面交线', '两截平面互交'],
                  'given_view_descriptions': ['front:缺口锥'],
                  'solution_view_descriptions': ['top:缺口锥', 'left:缺口锥']},
 'ch4-fig-4-19': {'id': 'ch4-fig-4-19',
                  'title': '正垂三棱柱单端穿入铅垂六棱柱',
                  'known': ['正垂三棱柱从六棱柱前方全部穿入，未从后方穿出；共用左右对称面。'],
                  'goal': '作相贯体三视图及闭合七段折线。',
                  'category': 'supplemental',
                  'example_number': None,
                  'source_pages': [132, 133, 134],
                  'source_pdf_pages': [139, 140, 141],
                  'source_figures': ['4-19a', '4-19b'],
                  'parameter_note': '图示无数字尺寸；配置为独立自拟，保持原图结构和分支。',
                  'book_numeric_givens': [],
                  'solution_steps': ['闭环 A-B-C-D-E-F-G-A：依次为两体各面交线；只有一组相贯线。进入另一体内部的旧棱不得保留成虚线。'],
                  'answer_summary': '闭环 A-B-C-D-E-F-G-A：依次为两体各面交线；只有一组相贯线。进入另一体内部的旧棱不得保留成虚线。',
                  'required_structure': ['六棱柱 z轴，三棱柱 y轴，真实单端并集。'],
                  'point_methods': ['积聚面求折点', '真并集裁边'],
                  'given_view_descriptions': ['front/top:部分原体投影'],
                  'solution_view_descriptions': ['front/top/left:相贯边界']},
 'ch4-fig-4-20': {'id': 'ch4-fig-4-20',
                  'title': '正六棱柱的正垂三棱柱贯穿孔',
                  'known': ['六棱柱有正垂三棱柱通孔，给正投影及未穿孔的正六边形水平投影。左右、前后对称。'],
                  'goal': '补 H 并作 W。',
                  'category': 'supplemental',
                  'example_number': None,
                  'source_pages': [134, 135],
                  'source_pdf_pages': [141, 142],
                  'source_figures': ['4-20a', '4-20b'],
                  'parameter_note': '图示无数字尺寸；配置为独立自拟，保持原图结构和分支。',
                  'book_numeric_givens': [],
                  'solution_steps': ['前/后各一组七边形孔口互相镜对称；还须画三条孔壁轴向棱 AA0/CC0/EE0，在 H/W 均隐藏。'],
                  'answer_summary': '前/后各一组七边形孔口互相镜对称；还须画三条孔壁轴向棱 AA0/CC0/EE0，在 H/W 均隐藏。',
                  'required_structure': ['与图4-19外形同类，但操作为穿透差集，保留孔壁，不能直接复用并集线型。'],
                  'point_methods': ['双孔口', '孔壁真实棱线'],
                  'given_view_descriptions': ['front:穿孔投影', 'top:未穿孔六边形'],
                  'solution_view_descriptions': ['top:穿孔投影', 'left:穿孔投影']},
 'ch4-fig-4-36': {'id': 'ch4-fig-4-36',
                  'title': '不等径正交圆柱单端相贯',
                  'known': ['大柱侧垂轴，小柱铅垂轴，两轴垂直相交；小柱全部穿入大柱但不穿透。前后、左右对称。'],
                  'goal': '作两柱相贯线。',
                  'category': 'supplemental',
                  'example_number': None,
                  'source_pages': [153, 154],
                  'source_pdf_pages': [160, 161],
                  'source_figures': ['4-36a', '4-36b'],
                  'parameter_note': '图示无数字尺寸；配置为独立自拟，保持原图结构和分支。',
                  'book_numeric_givens': [],
                  'solution_steps': ['H 落在小柱积聚圆，W 落在大柱上半积聚圆；V 前后分支重合。相贯线为一条闭合空间曲线，不是等径两平面椭圆特例。'],
                  'answer_summary': 'H 落在小柱积聚圆，W 落在大柱上半积聚圆；V 前后分支重合。相贯线为一条闭合空间曲线，不是等径两平面椭圆特例。',
                  'required_structure': ['R>r，单端插入，只一组闭环。'],
                  'point_methods': ['双柱面积聚'],
                  'given_view_descriptions': ['front/top/left:两柱部分边界'],
                  'solution_view_descriptions': ['front:相贯线', 'top/left:积聚轮廓与裁剪']}}

CASE_IDS = tuple(_SPECS)

TOL = 3e-6
TAU = 2*math.pi


def _add(a,b): return [x+y for x,y in zip(a,b)]
def _sub(a,b): return [x-y for x,y in zip(a,b)]
def _mul(a,t): return [t*x for x in a]
def _dot(a,b): return sum(x*y for x,y in zip(a,b))
def _cross(a,b): return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
def _norm(a): return math.sqrt(_dot(a,a))
def _unit(a): return _mul(a,1/_norm(a))
def _lerp(a,b,t): return _add(a,_mul(_sub(b,a),t))
def _angles(n=96): return [TAU*i/n for i in range(n+1)]


def _project(p,view):
    x,y,z=p
    return {'V':[x,-z],'H':[x,-y],'W':[-y,-z]}[view]


def _circle(center,radius,u=(1,0,0),v=(0,1,0),start=0,end=TAU,n=96):
    return [_add(center,_add(_mul(u,radius*math.cos(t)),_mul(v,radius*math.sin(t))))
            for t in [start+(end-start)*i/n for i in range(n+1)]]


def _box(cq,lo,hi):
    return cq.Solid.makeBox(*(b-a for a,b in zip(lo,hi)),pnt=lo)


def _xz_prism(cq,polygon,front=-90,back=20):
    plane=cq.Plane(origin=(0,back,0),xDir=(1,0,0),normal=(0,-1,0))
    return cq.Workplane(plane).polyline(polygon).close().extrude(back-front).val()


def _yz_prism(cq,polygon,start=-90,end=20):
    plane=cq.Plane(origin=(start,0,0),xDir=(0,1,0),normal=(1,0,0))
    return cq.Workplane(plane).polyline(polygon).close().extrude(end-start).val()


def _polyhedron(cq,polygons):
    faces=[cq.Face.makeFromWires(cq.Wire.makePolygon([cq.Vector(*p) for p in poly],close=True)) for poly in polygons]
    return cq.Solid.makeSolid(cq.Shell.makeShell(faces))


def _pyramid_geometry(cq,height=48):
    pts={'S':[-35.,-35.,height],'A':[-59.,-35.,0.],
         'B':[-23.,-35-12*math.sqrt(3),0.],'C':[-23.,-35+12*math.sqrt(3),0.]}
    shape=_polyhedron(cq,[[pts[n] for n in names] for names in ['ACB','ABS','BCS','CAS']])
    return shape,pts


def _pentagon(cq,height=46):
    # Front vertex B, rear horizontal edge DE: the textbook's orientation.
    angles=[math.radians(d) for d in (-162,-90,-18,54,126)]
    vertices=[[-35+24*math.cos(t),-35+24*math.sin(t),0.] for t in angles]
    shape=cq.Workplane('XY').polyline([p[:2] for p in vertices]).close().extrude(height).val()
    return shape,vertices


def _cut_above(cq,shape,height,slope,cx=-35):
    pl=cq.Plane(origin=(cx,-35,height),xDir=(1,0,slope),normal=(-slope,0,1))
    return shape.cut(cq.Workplane(pl).rect(300,300).extrude(200).val()).clean()


def _face_distance(cq,shape,p):
    vertex=cq.Vertex.makeVertex(*p)
    return min(vertex.distance(f) for f in shape.Faces())


def _edge_distance(cq,shape,p):
    vertex=cq.Vertex.makeVertex(*p)
    return min(vertex.distance(e) for e in shape.Edges())


def _ray_visible(shape,point,view):
    """Exact face intersections plus strict solid classification of intervals.

    A second collinear boundary is not automatically an occluder: midpoint
    classification must be IN, not ON. This preserves actual silhouette
    visibility when a hidden surface curve shares a visible contour.
    """
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    from OCP.gp import gp_Lin,gp_Pnt,gp_Dir
    from OCP.BRepClass3d import BRepClass3d_SolidClassifier
    from OCP.TopAbs import TopAbs_IN
    direction={'front':(0,-1,0),'top':(0,0,1),'left':(-1,0,0)}[view]
    inter=IntCurvesFace_ShapeIntersector()
    inter.Load(shape.wrapped,1e-8)
    inter.Perform(gp_Lin(gp_Pnt(*point),gp_Dir(*direction)),1e-5,300.)
    distances=sorted({0.,*[float(inter.WParameter(i)) for i in range(1,inter.NbPnt()+1)],300.})
    for a,b in zip(distances,distances[1:]):
        if b-a<1e-6: continue
        middle=_add(point,_mul(direction,(a+b)/2))
        classifier=BRepClass3d_SolidClassifier(shape.wrapped,gp_Pnt(*middle),1e-8)
        if classifier.State()==TopAbs_IN:
            return False
    return True


def _views(descriptions):
    result=[]
    for desc in descriptions:
        for name in desc.split(':',1)[0].split('/'):
            if name in ('front','top','left','auxiliary') and name not in result:
                result.append(name)
    return result


def list_textbook_ch4_specs():
    return [dict(deepcopy(spec),given_views=_views(spec['given_view_descriptions']),
                 solution_views=_views(spec['solution_view_descriptions'])) for spec in _SPECS.values()]


_GIVEN_SHAPES = {
    'ch4-ex-4-1': {'front':'final','top':'final'},
    'ch4-ex-4-2': {'front':'final','top':'final','left':'final'},
    'ch4-ex-4-3': {'front':'final','left':'original','top':'original'},
    'ch4-ex-4-4': {'front':'final','top':'final','left':'original'},
    'ch4-ex-4-5': {'front':'final','left':'original'},
    'ch4-ex-4-6': {'front':'original','top':'original'},
    'ch4-ex-4-7': {'front':'final','top':'original'},
    'ch4-ex-4-8': {'front':'final','left':'original'},
    'ch4-ex-4-9': {'front':'final','top':'original'},
    'ch4-ex-4-10': {'front':'final','left':'original','top':'original'},
    'ch4-ex-4-11': {'front':'original','top':'final'},
    'ch4-ex-4-12': {'front':'original','top':'original','left':'final'},
    'ch4-ex-4-13': {'top':'final','front':'original','left':'original'},
    'ch4-ex-4-14': {'front':'final','left':'original','top':'original'},
    'ch4-ex-4-15': {'front':'final','top':'final','left':'original'},
    'ch4-ex-4-16': {'front':'final','left':'original','top':'original'},
    'ch4-ex-4-17': {'front':'final','top':'final','left':'original'},
    'ch4-fig-4-16': {'front':'original','top':'original','left':'original'},
    'ch4-fig-4-17': {'front':'final','top':'original'},
    'ch4-fig-4-18': {'front':'final'},
    'ch4-fig-4-19': {'front':'original','top':'original'},
    'ch4-fig-4-20': {'front':'final','top':'original'},
    'ch4-fig-4-36': {'front':'original','top':'original','left':'original'},
}


class _Case:
    def __init__(self,cq,key):
        self.cq=cq
        self.data=deepcopy(_SPECS[key])
        self.data.update(points={},given_points=[],result_points=[],point_methods={},derived_points={},
            initial_point_views={},given_projections={'V':{},'H':{},'W':{}},partial_givens=[],
            lines=[],faces=[],sequence=[],checks=[],parameters={},centerlines=[],
            given_views=_views(self.data['given_view_descriptions']),
            solution_views=_views(self.data['solution_view_descriptions']))
        self.shape=None;self.original=None

    def point(self,name,p,role='solution',known=(),method='有限曲面交点',description=None,depends=()):
        p=[float(v) for v in p]
        if name in self.data['points'] and math.dist(self.data['points'][name],p)>1e-8:
            raise ValueError('Point name reused at a different location: '+name)
        self.data['points'][name]=p
        self.data['initial_point_views'][name]=list(known)
        if role=='given':
            if name not in self.data['given_points']:self.data['given_points'].append(name)
            known=('V','H','W') if not known else known
            self.data['initial_point_views'][name]=list(known)
        elif role=='solution':
            if name not in self.data['result_points']:self.data['result_points'].append(name)
            info=dict(description=description or method,method=method,depends_on=list(depends))
            self.data['point_methods'][name]=info
            self.data['derived_points'][name]=dict(at=p,**info)
        for view in known:
            self.data['given_projections'][view][name]=_project(p,view)
        if role!='given' and known:
            self.data['partial_givens'].append(dict(point_name=name,views={v:_project(p,v) for v in known},description=description or method))
        return p

    def line(self,identifier,points,role='construction',title='',description='',method='',names=(),boundary=False,surface='space',views=None):
        raw=[self.data['points'][p] if isinstance(p,str) else list(p) for p in points]
        item=dict(id=identifier,points=raw,point_names=list(names),role=role,title=title or method or identifier,
                  description=description or title or method,method=method,boundary_curve=boundary,surface_scope=surface)
        if views is not None:item['views']=list(views)
        if any(l['id']==identifier for l in self.data['lines']):raise ValueError('duplicate line '+identifier)
        self.data['lines'].append(item)
        if role!='given':
            self.data['sequence'].append(dict(id='draw-'+identifier,title=item['title'],description=item['description'],
                point_ids=list(names),line_ids=[identifier],view_ids=views or self.data['solution_views'],method=method))
        return item

    def residual(self,name,value,tolerance=TOL):
        self.data['checks'].append(dict(name=name,measured=float(value),expected=f'<= {tolerance:g}',
                                       tolerance=tolerance,passed=bool(value<=tolerance)))

    def check(self,name,value,expected,passed):
        self.data['checks'].append(dict(name=name,measured=value,expected=expected,passed=bool(passed)))

    def mark_visibility(self,identifier,midpoints=None):
        line=next(x for x in self.data['lines'] if x['id']==identifier)
        pts=line['points']
        mids=midpoints if midpoints is not None else [_lerp(a,b,.5) for a,b in zip(pts,pts[1:])]
        if len(mids)!=len(pts)-1:raise ValueError('One true surface midpoint per rendered interval is required')
        line['visibility_segment_midpoints']=[list(p) for p in mids]
        self.residual(identifier+'_visibility_midpoints_on_surface_mm',
                      max(_face_distance(self.cq,self.shape,p) for p in mids))
        by_view={}
        for view in ('front','top','left'):
            # Visibility belongs to intervals. A lone visible shared endpoint
            # does not make its following hidden segment visible.
            bits=[_ray_visible(self.shape,p,view) for p in mids]
            runs=[];start=0
            for i in range(1,len(bits)):
                if bits[i]!=bits[i-1]:
                    runs.append(dict(start=start,end=i,visible=bits[i-1]));start=i
            runs.append(dict(start=start,end=len(pts)-1,visible=bits[-1]))
            by_view[view]=runs
        line['visibility_runs']=by_view
        middle=pts[len(pts)//2]
        result={v:_ray_visible(self.shape,middle,v) for v in ('front','top','left')}
        self.data.setdefault('surface_mark_visibility',{})[identifier]=result
        return result

    def finish(self):
        shape=self.shape.clean();self.shape=shape
        original=self.original or shape
        self.data.update(shape=shape,original_shape=original)
        self.data['given_shape_by_view']=dict(_GIVEN_SHAPES.get(self.data['id'],{v:'final' for v in self.data['given_views']}))
        self.data['construction_lines']=[l for l in self.data['lines'] if l['role']=='construction']
        self.data['solution_lines']=[l for l in self.data['lines'] if l['role']=='solution']
        self.data['given_lines']=[l for l in self.data['lines'] if l['role']=='given']
        self.data.setdefault('initial_line_views',{}).update({l['id']:l.get('views',self.data['given_views']) for l in self.data['given_lines']})
        # Marks do not exist in BRep HLR. Their missing projections and the
        # missing physical outline fragments are distinct input contracts.
        marked=[l['id'] for l in self.data['solution_lines'] if l.get('visibility_runs')]
        self.data['given_solution_mask_by_view']={v:list(marked)
             for v in self.data['given_views'] if v in self.data['solution_views'] and marked}
        self.data['given_solution_mask_paths']=_initial_answer_mask_paths(self)
        if not self.data['construction_lines']:
            raise ValueError('Every case must have an actual geometric construction')
        self.check('valid_brep',shape.isValid(),True,shape.isValid())
        self.check('one_solid',len(shape.Solids()),1,len(shape.Solids())==1)
        closed=all(s.Closed() for s in shape.Shells())
        self.check('closed_shells',closed,True,closed)
        volume=shape.Volume(tol=1e-9)
        self.check('positive_adaptive_volume_mm3',volume,'> 0',volume>0)
        result=self.data['result_points']
        self.residual('result_points_on_final_surface_mm',max(_face_distance(self.cq,shape,self.data['points'][n]) for n in result))
        boundary=[p for l in self.data['solution_lines'] if l['boundary_curve'] for p in l['points']]
        if boundary:self.residual('all_solution_curve_samples_on_final_edges_mm',max(_edge_distance(self.cq,shape,p) for p in boundary))
        auxiliary=[p for l in self.data['construction_lines'] if l['surface_scope']=='original' for p in l['points']]
        if auxiliary:self.residual('surface_construction_samples_on_original_faces_mm',max(_face_distance(self.cq,original,p) for p in auxiliary))
        masked=[p for paths in self.data['given_solution_mask_paths'].values() for path in paths for p in path['points']]
        if masked:self.residual('initial_answer_masks_are_actual_surface_curves_mm',max(_face_distance(self.cq,shape,p) for p in masked))
        line_roles={l['id']:l['role'] for l in self.data['lines']}
        construction_steps=[st for st in self.data['sequence'] if all(line_roles[x]=='construction' for x in st['line_ids'])]
        solution_steps=[st for st in self.data['sequence'] if any(line_roles[x]=='solution' for x in st['line_ids'])]
        revealed={n for st in construction_steps for n in st['point_ids']}
        locate_steps=[]
        for name in result:
            if name not in revealed:
                info=self.data['point_methods'][name]
                locate_steps.append(dict(id='locate-'+name,title='定位 '+name,description=info['description'],
                    point_ids=[name],line_ids=[],view_ids=self.data['solution_views'],method=info['method']))
        self.data['sequence']=construction_steps+locate_steps+solution_steps
        self.data['construction_sequence']=deepcopy(self.data['sequence'])
        self.data['point_visibility']={n:{v:_ray_visible(shape,self.data['points'][n],v) for v in ('front','top','left')} for n in result}
        self.data['source_mode']='dimensioned'
        self.data['source']={'label':'机械制图 第7版','reference':', '.join(self.data['source_figures']),
             'basis':'textbook_dimensions' if self.data['book_numeric_givens'] else 'textbook_structure_dimensions_self_authored'}
        self.data['notes']=[self.data['parameter_note'],*self.data.get('implementation_cautions',[])]
        failed=[q for q in self.data['checks'] if not q['passed']]
        if failed:raise ValueError(self.data['id']+' failed geometry validation: '+repr(failed))
        return self.data


def _true_shape(c,names):
    from projection_plane_change import standard_system,plane_true_shape_plane,change_plane
    points={n:c.data['points'][n] for n in names}
    system=standard_system('VH')
    plane=plane_true_shape_plane(system,'V',list(points.values()),new_name='H1')
    change=change_plane(system,points,keep='V',new_plane=plane)
    record=change.to_dict();coords={n:list(record['points'][n]['new_2d']) for n in points}
    errors=[abs(math.dist(coords[a],coords[b])-math.dist(points[a],points[b]))
            for a,b in zip(names,names[1:]+names[:1])]
    c.residual('true_shape_edge_lengths_mm',max(errors))
    c.data['plane_changes']=[record]
    curves=[]
    for line in c.data['lines']:
        if line['role']!='solution':continue
        if all(abs(plane.signed_distance(p)-plane.signed_distance(points[names[0]]))<TOL for p in line['points']):
            curves.append(dict(id=line['id'],points_2d=[list(change.system.project('H1',p)) for p in line['points']],
                               points_3d=deepcopy(line['points']),closed=math.dist(line['points'][0],line['points'][-1])<1e-7))
    c.data['true_shape']=dict(point_names=names,points_2d=coords,curves=curves,plane=plane.to_dict(),
                             method='保留V，以平行截面的H1替换H')


def _line_to_edge_plane(a,b,n,d):
    denom=_dot(n,_sub(b,a))
    if abs(denom)<1e-12:return None
    t=(d-_dot(n,a))/denom
    return _lerp(a,b,t) if -1e-10<=t<=1+1e-10 else None


def _xy_line_edge_intersection(p,direction,a,b):
    """Recover a finite 3-D edge point from its XY intersection alone."""
    e=_sub(b,a);den=direction[0]*e[1]-direction[1]*e[0]
    if abs(den)<1e-12:raise ValueError('Horizontal projections are parallel')
    offset=_sub(p,a)
    t=(direction[0]*offset[1]-direction[1]*offset[0])/den
    if not -1e-9<=t<=1+1e-9:raise ValueError('Auxiliary point lies beyond finite edge')
    return _lerp(a,b,t)


def _planar_section_points(edges,n,d):
    pts=[]
    for a,b in edges:
        p=_line_to_edge_plane(a,b,n,d)
        if p is not None and not any(math.dist(p,q)<1e-7 for q in pts):pts.append(p)
    center=[sum(p[i] for p in pts)/len(pts) for i in range(3)]
    u=_unit(_sub(pts[0],center));v=_unit(_cross(n,u))
    return sorted(pts,key=lambda p:math.atan2(_dot(_sub(p,center),v),_dot(_sub(p,center),u)))


def _basic_points(c,fig):
    cq=c.cq
    if fig==3:
        c.shape,vertices=_pentagon(cq)
        c.original=c.shape
        x,z=-42.,25.
        hits=[]
        for a,b in zip(vertices,vertices[1:]+vertices[:1]):
            if abs(b[0]-a[0])>1e-10:
                t=(x-a[0])/(b[0]-a[0])
                if 0<=t<=1:hits.append(a[1]+t*(b[1]-a[1]))
        for name,y in zip('FG',sorted(hits)):
            p=c.point(name,[x,y,z],known=('V',),method='所属棱面的积聚投影',description='用正视显隐选择前面F或后面G，在该面内保持同一x、z。')
            c.line('generator-'+name,[[x,y,0],p,[x,y,46]],method='face_accumulation',title='在所属棱面定位 '+name,names=[name],surface='original')
        c.residual('F_G_same_front',math.dist(_project(c.data['points']['F'],'V'),_project(c.data['points']['G'],'V')))
        c.data['parameters']=dict(radius=24,height=46,center_xy=[-35,-35])
    elif fig==4:
        c.shape,base=_pyramid_geometry(cq)
        c.original=c.shape
        for n,p in base.items():c.point(n,p,'given')
        S,A,B=base['S'],base['A'],base['B']
        D=_add(_add(_mul(A,.4),_mul(B,.25)),_mul(S,.35))
        E=[D[0],D[1],0.]
        c.point('D',D,known=('H',),method='三种真实面内辅助线',description='D在可见SAB面，已知水平位置；三法都从面内线求同一高度。')
        c.point('E',E,known=('H',),method='底面积聚',description='E在被遮挡底面ABC，正视积聚于底边。')
        # Construct each helper from the known horizontal d and given edges;
        # the unknown D height/barycentric coordinates are not solver inputs.
        dxy=[D[0],D[1],0.]
        foot=_xy_line_edge_intersection(S,_sub(dxy,S),A,B)
        base_direction=_sub(B,A)
        J=_xy_line_edge_intersection(dxy,base_direction,S,A)
        K=_xy_line_edge_intersection(dxy,base_direction,S,B)
        M=_add(_mul(A,.8),_mul(S,.2))
        N=_xy_line_edge_intersection(M,_sub(dxy,M),S,B)
        branches=[]
        for identifier,ends,title in [('through-apex',[S,foot],'过锥顶作SD'),('parallel-base-edge',[J,K],'过D作AB平行线'),('arbitrary-face-line',[M,N],'过D作另一条面内线')]:
            a,b=ends;v=_sub(b,a)
            t=((D[0]-a[0])*v[0]+(D[1]-a[1])*v[1])/(v[0]**2+v[1]**2)
            recovered=_lerp(a,b,t)
            c.line(identifier,[a,D,b],method=identifier,title=title,names=['D'],surface='original')
            branches.append(dict(id=identifier,result_point=recovered,construction_line_ids=[identifier],
                                 known_projection=list(dxy[:2]),source_edges=['SA','SB','AB']))
            c.residual(identifier+'_independent_recovery_mm',math.dist(D,recovered))
        c.line('base-point-E',[base['A'],E,base['B']],method='base_plane',title='利用底面正视积聚定位E',names=['E'],surface='original')
        c.data['method_branches']=branches
        c.data['parameters']=dict(vertices=base,D_barycentric_SAB=[.35,.4,.25])
    elif fig==9:
        c.shape=cq.Solid.makeCylinder(20,45,(-35,-35,0))
        c.original=c.shape
        x,z=-42.,28.;dy=math.sqrt(400-(x+35)**2)
        for name,y in [('A',-35-dy),('B',-35+dy)]:
            c.point(name,[x,y,z],known=('V',),method='圆柱积聚圆的前后分支')
            c.line('generator-'+name,[[x,y,0],[x,y,45]],method='cylinder_generator',title='由积聚圆选择 '+name+' 的前后位置',names=[name],surface='original')
        c.line('cylinder-base-circle',_circle([-35,-35,0],20),method='accumulation_circle',title='柱面H投影积聚圆',surface='original')
        c.data['parameters']=dict(radius=20,height=45,center_xy=[-35,-35])
    elif fig==11:
        R,H=22.,48.;S=[-35.,-35.,H]
        c.shape=cq.Solid.makeCone(R,0,H,(-35,-35,0));c.original=c.shape
        c.point('S',S,'given');x,z=-42.,20.;r=R*(1-z/H)
        A=[x,-35-math.sqrt(r*r-(x+35)**2),z]
        c.point('A',A,known=('V',),method='素线法与纬圆法',description='由可见正视给定选择前半锥面；两方法求同一空间A。')
        t=(H-z)/H
        foot_x=S[0]+(x-S[0])/t
        foot=[foot_x,-35-math.sqrt(R*R-(foot_x+35)**2),0.]
        via_line=_lerp(S,foot,t)
        via_circle=[x,-35-math.sqrt(r*r-(x+35)**2),z]
        c.line('cone-generatrix',[S,A,foot],method='generatrix',title='延长S-A到前半底圆B',names=['A'],surface='original')
        theta=math.atan2(A[1]+35,A[0]+35)
        c.line('cone-latitude',_circle([-35,-35,z],r,start=theta,end=theta+TAU),method='latitude_circle',title='过已知高度作实际纬圆',names=['A'],surface='original')
        c.data['method_branches']=[dict(id='generatrix',result_point=via_line,construction_line_ids=['cone-generatrix']),
            dict(id='latitude_circle',result_point=via_circle,construction_line_ids=['cone-latitude'])]
        c.residual('two_independent_cone_methods_mm',math.dist(via_line,via_circle))
        c.data['parameters']=dict(radius=R,height=H,latitude_radius=r)
    elif fig==12:
        center=[-35,-35,27];R=25.;x,z=-45.,42.
        c.shape=cq.Solid.makeSphere(R,center,angleDegrees1=-90,angleDegrees2=90);c.original=c.shape
        r=math.sqrt(R*R-(z-center[2])**2)
        A=[x,-35-math.sqrt(r*r-(x+35)**2),z]
        c.point('A',A,known=('V',),method='球面水平辅助圆',description='同高纬圆的前支对应正视可见点，不能用球外轮廓半径直接定位。')
        angle=math.atan2(A[1]+35,A[0]+35)
        c.line('sphere-latitude',_circle([-35,-35,z],r,start=angle,end=angle+TAU),method='latitude_circle',title='作过A的水平纬圆',names=['A'],surface='original')
        c.residual('sphere_A_radial_mm',abs(math.dist(A,center)-R))
        c.data['parameters']=dict(center=center,radius=R,latitude_radius=r)
    elif fig==13:
        center=[-35,-35,16];R,r=24.,8.;x,z=-27.,20.
        c.shape=cq.Solid.makeTorus(R,r,center);c.original=c.shape
        q=math.sqrt(r*r-(z-center[2])**2)
        inner,outer=R-q,R+q
        yi=math.sqrt(inner*inner-(x+35)**2);yo=math.sqrt(outer*outer-(x+35)**2)
        for name,y in zip('EFGH',[-35-yo,-35-yi,-35+yi,-35+yo]):
            c.point(name,[x,y,z],known=('V',),method='内外纬圆的四个真实分支')
        c.line('torus-outer-latitude',_circle([-35,-35,z],outer),method='outer_latitude',title='作外环面水平圆',names=['E','H'],surface='original')
        c.line('torus-inner-latitude',_circle([-35,-35,z],inner),method='inner_latitude',title='作内环面水平圆',names=['F','G'],surface='original')
        c.residual('four_torus_points_mm',max(abs(math.hypot(math.hypot(p[0]+35,p[1]+35)-R,p[2]-16)-r) for p in c.data['points'].values()))
        c.data['parameters']=dict(center=center,major_radius=R,minor_radius=r,latitude_radii=[inner,outer])
    return c.finish()


def _polyhedral_sections(c,fig):
    cq=c.cq
    if fig==16:
        original,base=_pyramid_geometry(cq)
        c.original=original;c.shape=_cut_above(cq,original,24,.35)
        c.line('given-cutting-trace',[[-64,-35,24+.35*(-64+35)],[-6,-35,24+.35*(-6+35)]],
               role='given',title='题给正垂截平面P的正视积聚线',views=['front'])
        for n,p in base.items():c.point(n,p,'given')
        names=['I','II','III']
        for n,vertex in zip(names,['A','B','C']):
            p=_line_to_edge_plane(base['S'],base[vertex],[-.35,0,1],24+.35*35)
            c.point(n,p,method='有限侧棱与正垂截面求交',depends=['S',vertex])
            c.line('original-edge-'+vertex,[base['S'],base[vertex]],method='edge_plane',title='在侧棱S'+vertex+'上求'+n,names=[n],surface='original')
        c.line('section-triangle',[c.data['points'][n] for n in names+[names[0]]],role='solution',title='依所属面连接截交三角形',boundary=True,names=names)
        _true_shape(c,names)
        c.data['section_vertices']=names
        c.data['parameters']=dict(height=48,cut_height=24,cut_slope=.35)
    elif fig==17:
        original,vertices=_pentagon(cq)
        c.original=original;c.shape=_cut_above(cq,original,40,.8)
        top=[_add(p,[0,0,46]) for p in vertices]
        n,d=[-.8,0,1],68.
        named={
            'F':_line_to_edge_plane(vertices[0],top[0],n,d),
            'G':_line_to_edge_plane(vertices[1],top[1],n,d),
            'H':_line_to_edge_plane(top[1],top[2],n,d),
            'I':_line_to_edge_plane(top[3],top[4],n,d),
            'J':_line_to_edge_plane(vertices[4],top[4],n,d)}
        if any(p is None for p in named.values()):raise ValueError('Pentagonal top-cut topology changed')
        for name,p in named.items():c.point(name,p,method='三条侧棱与两条顶边的有限交点')
        for index in [0,1,4]:
            c.line('pentagon-vertical-'+str(index),[vertices[index],top[index]],method='edge_plane',title='区分已删除前棱与存留后棱',surface='original')
        c.line('pentagon-top-edge',[top[3],top[4]],method='top_edge_intersection',title='截平面与顶边的真实交点',names=['I'],surface='original')
        names=list('FGHIJ')
        c.line('pentagonal-section',[named[n] for n in names+[names[0]]],role='solution',title='五边形FGHIJ',boundary=True,names=names)
        _true_shape(c,names);c.data['section_vertices']=names
        c.check('section_has_three_side_and_two_top_vertices',sum(abs(p[2]-46)<1e-8 for p in named.values()),2,sum(abs(p[2]-46)<1e-8 for p in named.values())==2)
        c.data['parameters']=dict(radius=24,height=46,cut_height=40,cut_slope=.8)
    else:
        original,base=_pyramid_geometry(cq,50)
        c.original=original
        xe=-35+4/1.4
        cutter=_xz_prism(cq,[(-90,14),(xe,14),(-90,-1.4*(-90+35)+18)])
        c.shape=original.cut(cutter).clean()
        for n,p in base.items():c.point(n,p,'given')
        D=_lerp(base['S'],base['A'],.72)
        b14=_lerp(base['S'],base['B'],.72);c14=_lerp(base['S'],base['C'],.72)
        E=_lerp(D,b14,(xe-D[0])/(b14[0]-D[0]));F=_lerp(D,c14,(xe-D[0])/(c14[0]-D[0]))
        G=_line_to_edge_plane(base['S'],base['A'],[1.4,0,1],-31.)
        for n,p in zip('DEFG',[D,E,F,G]):c.point(n,p,method='水平面和正垂面在同一棱锥上的交点')
        c.line('horizontal-original-section',[D,b14,c14,D],method='parallel_base',title='水平截面三边分别平行底边',surface='original')
        c.line('original-SA',[base['S'],base['A']],method='deleted_edge_interval',title='SA仅保留SG与DA',surface='original')
        for pair in ['DE','DF','GE','GF','EF']:
            c.line(pair,[c.data['points'][n] for n in pair],role='solution',title='缺口交棱'+pair,boundary=True,names=list(pair))
        c.data['parameters']=dict(height=50,horizontal_height=14,slanted_plane=[1.4,0,1,-31])
        c.data['deleted_edge_intervals']=[dict(edge='SA',endpoints=['G','D'])]
    return c.finish()


def _hex_tasks(c,fig):
    cq=c.cq;R=28.;cx=cy=-35.
    vertices=[[cx+R*math.cos(t),cy+R*math.sin(t)] for t in _angles(6)[:-1]]
    body=cq.Workplane('XY').polyline(vertices).close().extrude(50).val()
    tri=[(-55.,10.),(-15.,10.),(-35.,38.)]
    branch=_xz_prism(cq,tri,front=-70 if fig==19 else -80,back=-35 if fig==19 else 10)
    c.original=cq.Compound.makeCompound([body,branch]) if fig==19 else body
    c.shape=(body.fuse(branch) if fig==19 else body.cut(branch)).clean()
    front=lambda x:cy-math.sqrt(3)*(R/2 if abs(x-cx)<=R/2 else R-abs(x-cx))
    xz=[(-55.,10.),(-49.,18.4),(-35.,38.),(-21.,18.4),(-15.,10.),(-21.,10.),(-49.,10.)]
    groups=[]
    for rear in ([False] if fig==19 else [False,True]):
        group=[]
        for n,(x,z) in zip('ABCDEFG',xz):
            name=n+'0' if rear else n;y=2*cy-front(x) if rear else front(x)
            c.point(name,[x,y,z],method='棱柱面与六棱柱侧面的共有折点');group.append(name)
        c.line('rear-rim' if rear else 'front-rim',[c.data['points'][n] for n in group+[group[0]]],
            role='solution',title='后孔口七段折线' if rear else '前侧七段相交折线',names=group,boundary=True)
        groups.append(group)
    c.data['rim_point_groups']=groups
    c.line('triangular-prism-front',[[x,-70,z] for x,z in tri+[tri[0]]],method='prism_face_accumulation',title='三棱柱三棱面的正视积聚关系')
    c.line('hexagonal-horizontal-section',[[x,y,10] for x,y in vertices+[vertices[0]]],method='hex_face_accumulation',title='六棱柱侧面的俯视积聚关系',surface='original')
    if fig==20:
        walls=[]
        for n in 'ACE':
            c.line('hole-wall-'+n,[c.data['points'][n],c.data['points'][n+'0']],role='solution',title='真实孔壁交棱'+n+n+'0',boundary=True)
            walls.append([n,n+'0'])
        c.data['hole_wall_edges']=walls
    c.data['parameters']=dict(hex_radius=R,hex_height=50,triangle_xz=tri,operation='union' if fig==19 else 'cut')
    return c.finish()


def _orthogonal_entry(c):
    cq=c.cq
    main=cq.Solid.makeCylinder(20,60,(-65,-35,25),(1,0,0))
    small=cq.Solid.makeCylinder(12,35,(-35,-35,25),(0,0,1))
    c.original=cq.Compound.makeCompound([main,small]);c.shape=main.fuse(small).clean()
    def point(t):
        return [-35+12*math.cos(t),-35+12*math.sin(t),25+math.sqrt(400-144*math.sin(t)**2)]
    ang={'A':math.pi,'B':0,'C':1.5*math.pi,'D':.5*math.pi,'E':1.25*math.pi,'F':1.75*math.pi,'G':.75*math.pi,'H':.25*math.pi}
    for n,t in ang.items():c.point(n,point(t),method='两圆柱积聚圆交会')
    samples=[point(t) for t in _angles()]
    c.line('orthogonal-cylinder-intersection',samples,role='solution',title='依H圆周顺序连接单闭环',names=list(ang),boundary=True)
    c.line('small-cylinder-horizontal-circle',_circle([-35,-35,45],12),method='small_cylinder_accumulation',title='小柱面H积聚圆',surface='original')
    c.line('main-cylinder-side-circle',_circle([-35,-35,25],20,u=(0,1,0),v=(0,0,1)),method='main_cylinder_accumulation',title='大柱面W积聚圆',surface='original')
    c.residual('unequal_cylinder_projected_hyperbola_mm2',max(abs((p[2]-25)**2-(p[0]+35)**2-256) for p in samples))
    c.data['intersection_components']=[dict(id='single-entry-loop',line_ids=['orthogonal-cylinder-intersection'],closed=True)]
    c.data['parameters']=dict(main_radius=20,small_radius=12,single_entry=True)
    return c.finish()


def _physical_edges(shape):
    faces=shape.Faces();result=[]
    for edge in shape.Edges():
        if edge.Length()<1e-7:continue
        adjacent=[f for f in faces if any(edge.isSame(e) for e in f.Edges())]
        if len(adjacent)<2:continue
        point=edge.positionAt(.37)
        normals=[f.normalAt(point) for f in adjacent]
        if all(abs(normals[0].dot(n))>1-1e-8 for n in normals[1:]):continue
        result.append(edge)
    return result


def _initial_answer_mask_paths(c):
    """Only the omitted strokes in each source view, not all solution edges.

    Coordinates are actual final-surface curves. A renderer projects them and
    clips local coincidence from the selected initial HLR; it must leave other
    known strokes intact. View contours in example 4-4 are explicitly finite.
    """
    key=c.data['id'];result={}
    def add(view,identifier,points,basis,kind='physical_edge',source_line=None):
        record=dict(id=identifier,points=deepcopy(points),kind=kind,source_basis=basis,
                    coincidence_tolerance_mm=.18)
        if source_line is not None:record['source_line_id']=source_line
        result.setdefault(view,[]).append(record)
    if key=='ch4-ex-4-4':
        basis='印刷137页图4-23a、138页图4-24：主视只补左槽，俯视只补右凸榫；另一端已给。'
        for index,edge in enumerate(_physical_edges(c.shape)):
            samples=[list(edge.positionAt(i/48).toTuple()) for i in range(49)]
            if max(p[0] for p in samples)<=-43+1e-7:
                add('front','left-slot-boundary-'+str(index),samples,basis)
            if min(p[0] for p in samples)>=-25-1e-7:
                add('top','right-tongue-boundary-'+str(index),samples,basis)
        # These are cylinder silhouette generators, not topological edges.
        for sign in (-1,1):
            add('top','right-tongue-contour-'+str(sign),[[-25,-35+sign*22,28],[-5,-35+sign*22,28]],
                basis,kind='view_contour')
    selection={
        'ch4-ex-4-14':{'front':['cone-cylinder-intersection']},
        'ch4-ex-4-15':{'front':['frustum-sphere-intersection'],'top':['frustum-sphere-intersection']},
        'ch4-ex-4-16':{'front':['oblique-cylinder-intersection']},
        'ch4-ex-4-17':{'front':['upper-sphere-circle','lower-cylinder-curve'],'top':['upper-sphere-circle']}}
    source_basis={
        'ch4-ex-4-14':'印刷156页图4-39a：主视相贯线待作；俯视原体轮廓的端点另待确定。',
        'ch4-ex-4-15':'印刷159页图4-42a：三视相贯线待作；主/俯视的其它已知轮廓保持。',
        'ch4-ex-4-16':'印刷161页图4-44a：主视相贯线待作，已知大小柱外形保持。',
        'ch4-ex-4-17':'印刷164—165页图4-47：补球柱交线主/俯视及两柱交线主视；两柱交线俯视与已知大柱圆弧重合，保留。'}
    lines={line['id']:line for line in c.data['solution_lines']}
    for view,identifiers in selection.get(key,{}).items():
        for identifier in identifiers:
            add(view,'missing-'+identifier+'-'+view,lines[identifier]['points'],source_basis[key],
                kind='intersection_curve',source_line=identifier)
    return result


def _final_edges(c,prefix='final-edge',predicate=None):
    for i,e in enumerate(_physical_edges(c.shape)):
        pts=[list(e.positionAt(t/48).toTuple()) for t in range(49)]
        if predicate is None or predicate(pts):
            c.line(prefix+'-'+str(i),pts,role='solution',title='最终实体上的真实边界',method='final_brep_boundary',boundary=True)


def _example_1(c):
    cq=c.cq
    D,E,F=[-65,-25,0],[-40,-55,0],[-15,-25,0];t=[10,0,45]
    A,B,C=[_add(p,t) for p in (D,E,F)]
    c.shape=_polyhedron(cq,[[D,F,E],[A,B,C],[D,E,B,A],[E,F,C,B],[F,D,A,C]])
    c.original=c.shape
    for n,p in zip('ABCDEF',[A,B,C,D,E,F]):c.point(n,p,'given',known=('V','H'))
    Q=_add(E,_mul(t,.6));P=_add(_lerp(D,E,.5),_mul(t,.45));R=_add(_lerp(E,F,.5),_mul(t,.75))
    for n,p in zip('PQR',[P,Q,R]):c.point(n,p,known=('V',),method='所属有限棱面内的直线定位')
    M=_sub(_mul(P,2),Q);N=_sub(_mul(R,2),Q)
    c.point('M',M,'construction');c.point('N',N,'construction')
    c.line('face-line-MQ',[M,P,Q],method='face_line',title='在ADEB面内延长PQ到AD上的M',names=['P','Q'],surface='original')
    c.line('face-line-QN',[Q,R,N],method='face_line',title='在BEFC面内延长QR到CF上的N',names=['R'],surface='original')
    for identifier,a,b in [('PQ',P,Q),('QR',Q,R)]:
        c.line(identifier,[_lerp(a,b,i/20) for i in range(21)],role='solution',title='按所属面连接'+identifier,names=list(identifier))
        c.mark_visibility(identifier)
    c.data['initial_line_views']={identifier:['front'] for identifier in ['PQ','QR']}
    c.data['parameters']=dict(bottom={'D':D,'E':E,'F':F},translation=t)
    return c.finish()


def _example_2(c):
    cq=c.cq;center=[-45,-35,28];R=24.;rho=math.sqrt(320)
    hemi=cq.Solid.makeSphere(R,center,dir=(-1,0,0),angleDegrees1=0,angleDegrees2=90)
    cyl=cq.Solid.makeCylinder(R,45,center,(1,0,0))
    c.shape=hemi.fuse(cyl).clean();c.original=c.shape
    def cy_point(x,sign):
        z=44-.8*(x+37)
        return [x,-35+sign*math.sqrt(576-(z-28)**2),z]
    pts={'A':[-45,-35-rho,44],'B':[-45-rho,-35,44],'C':[-45,-35+rho,44],
         'D':[-37,-35+rho,44],'E':cy_point(0,1),'F':cy_point(0,-1),'G':[-37,-35-rho,44],
         'I':cy_point(-27,-1),'II':cy_point(-27,1),'III':cy_point(-17,-1),'IV':cy_point(-17,1)}
    for n,p in pts.items():c.point(n,p,known=('V',) if len(n)==1 and n in 'ABCDEFG' else (),method='分段表面线：纬圆、素线或柱面曲线')
    c.line('ABC',_circle([-45,-35,44],rho,start=-math.pi/2,end=-3*math.pi/2,n=48),role='solution',title='水平半圆ABC',names=list('ABC'))
    c.line('AG',[pts['A'],pts['G']],role='solution',title='前半柱面素线AG',names=['G'])
    c.line('CD',[pts['C'],pts['D']],role='solution',title='后半柱面素线CD',names=['D'])
    # Include both construction points and exact silhouette events. An interval
    # may not straddle z=28, where top visibility changes.
    xs=sorted(set([-37+37*i/48 for i in range(49)]+[-27.,-17.]))
    c.line('GF',[cy_point(x,-1) for x in xs],role='solution',title='前半柱面椭圆弧GF',names=['I','III','F'])
    c.line('DE',[cy_point(x,1) for x in xs],role='solution',title='后半柱面椭圆弧DE',names=['II','IV','E'])
    c.line('FE',[_lerp(pts['F'],pts['E'],i/24) for i in range(25)],role='solution',title='端面正垂弦FE',names=['F','E'])
    c.line('hemisphere-latitude',_circle([-45,-35,44],rho,start=-math.pi/2,end=-3*math.pi/2,n=48),method='horizontal_semicircle',title='利用半球水平纬圆定ABC',surface='original')
    c.line('cylinder-side-circle',_circle([-37,-35,28],24,u=(0,1,0),v=(0,0,1)),method='cylinder_accumulation',title='由柱面侧积聚圆定位同一世界点',surface='original')
    arc_mids=[[-45+rho*math.cos(-math.pi/2-math.pi*(i+.5)/48),
                -35+rho*math.sin(-math.pi/2-math.pi*(i+.5)/48),44.] for i in range(48)]
    analytic_midpoints={'ABC':arc_mids,
        'GF':[cy_point((a+b)/2,-1) for a,b in zip(xs,xs[1:])],
        'DE':[cy_point((a+b)/2,1) for a,b in zip(xs,xs[1:])]}
    for ident in ['ABC','AG','CD','GF','DE','FE']:c.mark_visibility(ident,analytic_midpoints.get(ident))
    c.data['initial_line_views']={identifier:['front'] for identifier in ['ABC','AG','CD','GF','DE','FE']}
    c.data['surface_path_order']=list('ABCDEFGA')
    c.data['parameters']=dict(radius=24,center=center,cylinder_x=[-45,0],ellipse_plane=[.8,0,1,14.4])
    return c.finish()


def _example_3(c):
    cq=c.cq;R=20.;center=[-65,-35,26]
    big=cq.Solid.makeCylinder(R,45,center,(1,0,0));small=cq.Solid.makeCylinder(10,15,(-20,-35,26),(1,0,0))
    original=big.fuse(small).clean();c.original=original
    clipped=_cut_above(cq,big,26,1.2,cx=-65)
    lower=_xz_prism(cq,[(-90,-100),(20,-100),(20,26-1.2*(20+65)),(-90,26-1.2*(-90+65))])
    c.shape=clipped.cut(lower).fuse(small).clean()
    def upper(t,sign=1):return [-65+20*math.sin(t)/1.2,-35+20*math.cos(t),26+sign*20*math.sin(t)]
    for n,t in [('A',math.pi),('B',3*math.pi/4),('C',math.pi/2),('D',math.pi/4),('E',0)]:
        c.point(n,upper(t),method='对称半椭圆的轴端和一般点')
    for sign,identifier in [(1,'upper-semiellipse'),(-1,'lower-semiellipse')]:
        c.line(identifier,[upper(math.pi*i/48,sign) for i in range(49)],role='solution',title='上下对称半椭圆',
               names=list('ABCDE') if sign==1 else [],boundary=True)
    c.line('AE',[c.data['points']['A'],c.data['points']['E']],role='solution',title='两截面共同直径AE',names=['A','E'],boundary=True)
    c.line('original-end-circle',_circle(center,R,u=(0,1,0),v=(0,0,1)),method='cylinder_accumulation',title='利用侧圆定位椭圆上的点',surface='original')
    c.residual('two_half_ellipses_top_overlap_mm',max(math.dist(_project(upper(t,1),'H'),_project(upper(t,-1),'H')) for t in _angles(48)[:25]))
    c.data['parameters']=dict(radius=20,small_radius=10,big_x=[-65,-20],small_x=[-20,-5],slope=1.2)
    return c.finish()


def _example_4(c):
    cq=c.cq;R=22.;cy=-35.;cz=28.
    original=cq.Solid.makeCylinder(R,60,(-65,cy,cz),(1,0,0));c.original=original
    shape=original.cut(_box(cq,(-66,-41,-10),(-43,-29,80)))
    c.shape=shape.cut(_box(cq,(-25,-80,38),(5,10,80))).cut(_box(cq,(-25,-80,-10),(5,10,18))).clean()
    h=math.sqrt(R*R-36)
    for x,suffix in [(-65,''),(-43,'0')]:
        for name,y,z in [('A',-41,cz+h),('B',-41,cz-h),('C',-29,cz+h),('D',-29,cz-h)]:
            c.point(name+suffix,[x,y,z],method='槽侧壁素线与端面/槽底的交点')
    w=math.sqrt(R*R-100)
    for n,(y,z) in zip(['T1','T2','T3','T4'],[(-35-w,38),(-35+w,38),(-35-w,18),(-35+w,18)]):
        c.point(n,[-25,y,z],method='凸榫水平切面与柱面、侧阶面三面共点')
    for x,id in [(-43,'slot'),(-25,'tongue')]:
        c.line(id+'-aux-circle',_circle([x,cy,cz],R,u=(0,1,0),v=(0,0,1)),method='side_circle',title='作'+id+'位置的真实侧平截圆',surface='original')
    _final_edges(c,predicate=lambda pts:any(all(abs(p[axis]-value)<1e-5 for p in pts) for axis,value in [(1,-41),(1,-29),(0,-43),(2,38),(2,18),(0,-25)]))
    c.data['parameters']=dict(radius=R,x_extent=[-65,-5],slot_x_end=-43,slot_y=[-41,-29],tongue_x_start=-25,tongue_z=[18,38])
    return c.finish()


def _example_5(c):
    cq=c.cq;R=22.;cy=-35.;cz=28.;slope=35/52
    original=cq.Solid.makeCylinder(R,60,(-65,cy,cz),(1,0,0))
    triangle=[(-47,20),(-23,20),(-35,42)]
    bored=original.cut(_yz_prism(cq,triangle));c.original=bored
    cut=_xz_prism(cq,[(-90,15),(-57,15),(10,15+slope*67),(10,100),(-90,100)])
    c.shape=bored.cut(cut).clean()
    for n,(y,z) in zip('ABC',triangle):c.point(n,[-57+(z-15)/slope,y,z],method='三条孔壁棱与斜切面交点')
    half=math.sqrt(R*R-13*13)
    pts={'I':[-65,cy-half,15],'II':[-65,cy+half,15],'III':[-57,cy-half,15],'IV':[-57,cy+half,15],
         'V':[-5,cy,50],'VI':[-57+13/slope,cy-R,28],'VII':[-57+13/slope,cy+R,28]}
    for n,p in pts.items():c.point(n,p,method='外截交边的端点、转向轮廓点')
    c.line('cylinder-reference-circle',_circle([-5,cy,cz],R,u=(0,1,0),v=(0,0,1)),method='cylinder_accumulation',title='同一柱面上的侧圆定位',surface='original')
    c.line('hole-reference-triangle',[[-5,y,z] for y,z in triangle+[triangle[0]]],method='hole_face_accumulation',title='三孔壁在侧视积聚成三角形',surface='original')
    _final_edges(c,predicate=lambda pts:all(abs(p[2]-15)<1e-5 for p in pts) or all(abs(p[2]-15-slope*(p[0]+57))<1e-5 for p in pts))
    for n,(y,z) in zip('ABC',triangle):
        c.line('remaining-hole-edge-'+n,[c.data['points'][n],[-5,y,z]],role='solution',title='仍存在的隐藏孔壁棱'+n,boundary=True)
    c.data['parameters']=dict(radius=R,center_yz=[cy,cz],triangle_yz=triangle,roof_slope=slope,roof_joint_x=-57)
    return c.finish()


def _example_6(c):
    cq=c.cq;R,H=24.,48.;S=[-35,-35,H]
    cone=cq.Solid.makeCone(R,0,H,(-35,-35,0));c.original=cone
    c.shape=cone.cut(_box(cq,(-90,-90,-10),(20,-47,80))).clean()
    dx=math.sqrt(432)
    def point(x):return [x,-47,48*(1-math.hypot(x+35,12)/24)]
    for n,x in zip('ABCDE',[-35-dx,-35-dx/2,-35,-35+dx/2,-35+dx]):c.point(n,point(x),method='有限锥面与正平面交线')
    c.line('given-horizontal-cutting-trace',[c.data['points']['A'],c.data['points']['E']],
           role='given',title='题给正平截面P的水平积聚线',views=['top'])
    samples=[point(-35-dx+2*dx*i/96) for i in range(97)]
    c.line('hyperbola',samples,role='solution',title='有限双曲线弧ABCDE',names=list('ABCDE'),boundary=True)
    c.line('cone-top-latitude',_circle([-35,-35,24],12),method='latitude_circle',title='求最高点C的纬圆',names=['C'],surface='original')
    for n in 'BD':
        p=c.data['points'][n];t=(H-p[2])/H;foot=_add(S,_mul(_sub(p,S),1/t))
        c.line('generator-'+n,[S,p,foot],method='generatrix',title='素线法求一般点'+n,names=[n],surface='original')
    c.data['parameters']=dict(radius=R,height=H,plane_y=-47)
    return c.finish()


def _example_7(c):
    cq=c.cq;R,H,m=24.,52.,.35
    cone=cq.Solid.makeCone(R,0,H,(-35,-35,0));c.original=cone
    c.shape=_cut_above(cq,cone,26,m)
    def point(t):
        z=(26+m*R*math.cos(t))/(1+m*R/H*math.cos(t));r=R*(1-z/H)
        return [-35+r*math.cos(t),-35+r*math.sin(t),z]
    I,II=point(math.pi),point(0);mid=_lerp(I,II,.5);rmid=R*(1-mid[2]/H)
    yy=math.sqrt(rmid*rmid-(mid[0]+35)**2)
    pts={'I':I,'II':II,'III':[mid[0],-35-yy,mid[2]],'IV':[mid[0],-35+yy,mid[2]],
         'V':point(1.5*math.pi),'VI':point(.5*math.pi),'VII':point(1.2*math.pi),'VIII':point(.8*math.pi)}
    for n,p in pts.items():c.point(n,p,method='椭圆轴端、侧轮廓切点或一般纬圆点')
    samples=[point(t) for t in _angles()]
    c.line('cone-ellipse',samples,role='solution',title='依空间顺序闭合截交椭圆',names=list(pts),boundary=True)
    for index,z in enumerate([mid[2],26,pts['VII'][2]]):
        c.line('latitude-'+str(index),_circle([-35,-35,z],R*(1-z/H)),method='latitude_circle',title='同高辅助纬圆',surface='original')
    _true_shape(c,['I','III','II','IV'])
    c.data['parameters']=dict(radius=R,height=H,plane_height=26,plane_slope=m)
    return c.finish()


def _example_8(c):
    cq=c.cq;S=[-65.,-35.,30.];k=.4;mp=16/60;qx=-25.
    cone=cq.Solid.makeCone(0,24,60,S,(1,0,0));c.original=cone
    aboveP=_xz_prism(cq,[(-90,30+mp*(-90+65)),(20,30+mp*(20+65)),(20,100),(-90,100)])
    leftAboveR=_xz_prism(cq,[(-90,30+k*(-90+25)),(qx,30),(qx,100),(-90,100)])
    c.shape=cone.cut(aboveP).cut(leftAboveR).clean()
    c.point('S',S,'given',known=('V','H'))
    base_y=math.sqrt(24**2-16**2);qz=30+mp*40;qy=math.sqrt(16**2-(qz-30)**2)
    pts={'I':[-5,-35-base_y,46],'II':[-5,-35+base_y,46],
         'III':[qx,-35-qy,qz],'IV':[qx,-35+qy,qz],
         'V':[qx,-51,30],'VI':[qx,-19,30],'VII':[-45,-35,22],
         'VIII':[-40,-43,24],'IX':[-40,-27,24]}
    for n,p in pts.items():c.point(n,p,method='P/Q/R与圆锥面的有限交点')
    for pair in [('I','III'),('II','IV'),('I','II'),('III','IV'),('V','VI')]:
        c.line('-'.join(pair),[pts[n] for n in pair],role='solution',title='有效截平面交棱 '+'—'.join(pair),names=list(pair),boundary=True)
    angle=math.asin((qz-30)/16)
    for sign,ident in [(-1,'front-Q-arc'),(1,'back-Q-arc')]:
        samples=[[qx,-35+sign*16*math.cos(angle*i/48),30+16*math.sin(angle*i/48)] for i in range(49)]
        c.line(ident,samples,role='solution',title='Q截面的有限侧平圆弧',boundary=True)
    parabola=[[-45+y*y/12.8,-35+y,22+y*y/32] for y in [-16+32*i/96 for i in range(97)]]
    c.line('R-parabola',parabola,role='solution',title='R平行素线所得有限抛物线',names=['VII','VIII','IX'],boundary=True)
    for n in ['I','II']:
        c.line('P-generator-'+n,[S,pts[n]],method='generatrix',title='P延长面经过锥顶的素线',surface='original')
    c.line('Q-full-circle',_circle([qx,-35,30],16,u=(0,1,0),v=(0,0,1)),method='side_circle',title='用真实侧平圆定位Q段',surface='original')
    c.data['parameters']=dict(apex=S,axis=[1,0,0],radius=24,length=60,P_slope=mp,Q_x=qx,R_slope=k)
    return c.finish()


def _example_9(c):
    cq=c.cq;center=[-35,-35,28];R=25.;slope=.6;h=5.
    sphere=cq.Solid.makeSphere(R,center,angleDegrees1=-90,angleDegrees2=90);c.original=sphere
    c.shape=_cut_above(cq,sphere,33,slope)
    n=_unit([-slope,0,1]);delta=h/math.sqrt(1+slope*slope);q=_add(center,_mul(n,delta));rho=math.sqrt(R*R-delta*delta)
    u=_unit([1,0,slope]);v=[0,1,0]
    xx=-35-h/slope;dy=math.sqrt(R*R-(xx+35)**2)
    pts={'A':_sub(q,_mul(u,rho)),'B':_add(q,_mul(u,rho)),
         'C':_sub(q,_mul(v,rho)),'D':_add(q,_mul(v,rho)),
         'E':[xx,-35-dy,28],'F':[xx,-35+dy,28]}
    for name,p in pts.items():c.point(name,p,method='截圆直径端或球赤道切点')
    c.line('sphere-section-circle',_circle(q,rho,u,v,start=math.pi,end=3*math.pi),role='solution',title='圆的正投影形成切口椭圆',names=list(pts),boundary=True)
    c.line('sphere-equator',_circle(center,R),method='silhouette_event_circle',title='与上下分界大圆求E/F切点',names=['E','F'],surface='original')
    c.line('diameter-CD-latitude',_circle([-35,-35,q[2]],math.sqrt(R*R-(q[2]-28)**2)),method='latitude_circle',title='由同高纬圆定位长轴CD',names=['C','D'],surface='original')
    c.data['parameters']=dict(center=center,radius=R,plane_slope=slope,plane_height=33,section_center=q,section_radius=rho)
    return c.finish()


def _example_10(c):
    cq=c.cq;center=[-35,-35,28];R=25.
    sphere=cq.Solid.makeSphere(R,center,angleDegrees1=-90,angleDegrees2=90);c.original=sphere
    flats=sphere.intersect(_box(cq,(-55,-90,-10),(-15,20,80)))
    hole=cq.Solid.makeCylinder(7,100,(-85,-35,28),(1,0,0))
    c.shape=flats.cut(hole).cut(_box(cq,(-40,-90,45),(-30,20,80))).clean()
    c.line('given-bore-side-circle',_circle([-55,-35,28],7,u=(0,1,0),v=(0,0,1)),
           role='given',title='题给圆形通孔的侧视积聚圆',views=['left'])
    for side,x in [('L',-55),('R',-15)]:
        for i,t in enumerate([0,math.pi/2,math.pi,1.5*math.pi],1):
            c.point(side+str(i),[x,-35+7*math.cos(t),28+7*math.sin(t)],method='侧平端面与圆孔的真实孔口')
    w=math.sqrt(311)
    for n,(x,y) in zip(['G1','G2','G3','G4'],[(-40,-35-w),(-40,-35+w),(-30,-35-w),(-30,-35+w)]):
        c.point(n,[x,y,45],method='球面、槽侧壁与槽底的三面共点')
    c.line('groove-side-circle',_circle([-40,-35,28],math.sqrt(600),u=(0,1,0),v=(0,0,1)),method='side_sphere_circle',title='槽侧平面截球圆的真形',surface='original')
    c.line('groove-floor-circle',_circle([-35,-35,45],math.sqrt(336)),method='horizontal_sphere_circle',title='水平槽底截球圆的真形',surface='original')
    _final_edges(c)
    c.data['parameters']=dict(center=center,radius=R,side_flats_x=[-55,-15],bore_radius=7,slot_x=[-40,-30],slot_floor_z=45)
    return c.finish()


def _example_11(c):
    cq=c.cq;R,q,zc=30.,20.,28.
    profile=(cq.Workplane('XZ',origin=(-35,-35,0)).moveTo(0,0).lineTo(R,0).lineTo(R,8)
        .threePointArc((R-q/math.sqrt(2),zc-q/math.sqrt(2)),(10,zc)).lineTo(10,50).lineTo(0,50).close())
    original=profile.revolve(360,(0,0),(0,1)).val();c.original=original
    c.shape=original.intersect(_box(cq,(-80,-53,-10),(10,-17,80))).clean()
    def curve(x,y):
        radial=math.hypot(x+35,y+35)
        return [x,y,zc-math.sqrt(q*q-(R-radial)**2)]
    pts={'A':[-59,-53,0],'B':[-59,-53,8],'C':curve(-47,-53),'D':[-35,-53,12],
         'E':curve(-23,-53),'F':[-11,-53,8],'G':[-11,-53,0]}
    for n,p in pts.items():c.point(n,p,method='正平截面与底面、下柱面或环面的交点')
    for y,identifier in [(-53,'front-torus-curve'),(-17,'back-torus-curve')]:
        samples=[curve(-59+48*i/96,y) for i in range(97)]
        c.line(identifier,samples,role='solution',title='分段回转体中的真实环面截线',boundary=True)
        c.line(identifier+'-closing',[samples[0],[-59,y,0],[-11,y,0],samples[-1]],role='solution',title='与下柱、底面的直线边闭合',boundary=True)
    c.line('torus-highest-latitude',_circle([-35,-35,12],18),method='torus_latitude',title='最高点D的水平纬圆',names=['D'],surface='original')
    zc1=pts['C'][2];r1=math.hypot(pts['C'][0]+35,18)
    c.line('torus-general-latitude',_circle([-35,-35,zc1],r1),method='torus_latitude',title='一般点C/E的同高纬圆',names=['C','E'],surface='original')
    c.line('torus-cylinder-join-circle',_circle([-35,-35,8],30),method='join_circle',title='原环面与下柱面的交圆定位B/F',names=['B','F'],surface='original')
    c.line('lower-cylinder-base-circle',_circle([-35,-35,0],30),method='base_circle',title='原底圆与切平面定位A/G',names=['A','G'],surface='original')
    c.data['parameters']=dict(lower_radius=R,lower_z=[0,8],upper_radius=10,upper_z=[28,50],torus_major_radius=R,torus_minor_radius=q,torus_center_z=zc,flats_y=[-53,-17])
    c.check('real_torus_surface_count',sum(f.geomType()=='TORUS' for f in c.shape.Faces()),'>=1',any(f.geomType()=='TORUS' for f in c.shape.Faces()))
    return c.finish()


def _example_12(c):
    cq=c.cq;center=[-30,-35,0];R=28.
    sphere=cq.Solid.makeSphere(R,center,angleDegrees1=0,angleDegrees2=90)
    prism=_box(cq,(-65,-45,8),(-30,-25,18))
    c.original=cq.Compound.makeCompound([sphere,prism]);c.shape=sphere.fuse(prism).clean()
    def point(y,z):return [-30-math.sqrt(R*R-(y+35)**2-z*z),y,z]
    pts={n:point(y,z) for n,y,z in [('A',-45,18),('B',-35,18),('C',-25,18),('D',-45,8),('E',-35,8),('F',-25,8)]}
    for n,p in pts.items():c.point(n,p,method='球面与棱柱一对真实平面的交点')
    components=[]
    for z,identifier in [(18,'upper-horizontal-arc'),(8,'lower-horizontal-arc')]:
        c.line(identifier,[point(-45+20*i/48,z) for i in range(49)],role='solution',title='水平棱面与球的圆弧',boundary=True)
        components.append(dict(id=identifier,line_ids=[identifier],closed=False))
        c.line(identifier+'-aux-circle',_circle([-30,-35,z],math.sqrt(R*R-z*z)),method='horizontal_sphere_circle',
               title='以球心水平投影为圆心作真实截圆',names=list('ABC') if z==18 else list('DEF'),surface='original')
    for y,identifier in [(-45,'front-vertical-arc'),(-25,'back-vertical-arc')]:
        c.line(identifier,[point(y,8+10*i/48) for i in range(49)],role='solution',title='正平棱面与球的圆弧',boundary=True)
        components.append(dict(id=identifier,line_ids=[identifier],closed=False))
    for y,identifier,names in [(-45,'front',['A','D']),(-25,'rear',['C','F'])]:
        c.line(identifier+'-plane-aux-semicircle',_circle([-30,y,0],math.sqrt(R*R-100),u=(1,0,0),v=(0,0,1),end=math.pi,n=48),
            method='frontal_sphere_semicircle',title='正平面内的球截半圆',names=names,surface='original')
    c.data['intersection_components']=components
    c.data['parameters']=dict(hemisphere_center=center,radius=R,prism_min=[-65,-45,8],prism_max=[-30,-25,18])
    return c.finish()


def _example_13(c):
    cq=c.cq;center=[-30,-35,0];R=30.;r=12.
    sphere=cq.Solid.makeSphere(R,center,angleDegrees1=0,angleDegrees2=90);c.original=sphere
    hole=cq.Solid.makeCylinder(r,42,(-44,-35,-2))
    c.shape=sphere.cut(hole).clean()
    def point(t):
        x=-44+r*math.cos(t);y=-35+r*math.sin(t)
        return [x,y,math.sqrt(R*R-(x+30)**2-(y+35)**2)]
    for i,n in enumerate('ABCDEFGH'):
        c.point(n,point(math.pi+i*math.pi/4),method='孔壁积聚圆与球面辅助圆的共同点')
    c.line('upper-hole-rim',[point(t) for t in _angles()],role='solution',title='非平面的上孔口闭曲线',names=list('ABCDEFGH'),boundary=True)
    c.line('bottom-hole-rim',_circle([-44,-35,0],r),role='solution',title='底面上的平面圆孔口',boundary=True)
    for i,y in enumerate([-47,-35-12/math.sqrt(2)]):
        radius=math.sqrt(R*R-(y+35)**2)
        c.line('sphere-aux-semicircle-'+str(i),_circle([-30,y,0],radius,u=(1,0,0),v=(0,0,1),end=math.pi,n=48),
            method='frontal_sphere_semicircle',title='在相同深度平面中截半球求高度',surface='original')
    c.line('hole-accumulation-circle',_circle([-44,-35,0],r),method='cylinder_accumulation',title='孔壁H积聚圆的四特殊点和四一般点',surface='original')
    c.data['intersection_components']=[dict(id='upper-rim',line_ids=['upper-hole-rim'],closed=True),dict(id='bottom-rim',line_ids=['bottom-hole-rim'],closed=True)]
    c.data['parameters']=dict(hemisphere_center=center,radius=R,hole_center_xy=[-44,-35],hole_radius=r)
    return c.finish()


def _example_14(c):
    cq=c.cq;R,H,r,h=25.,50.,12.,15.;center=[-30,-35,0];S=[-30,-35,50]
    cone=cq.Solid.makeCone(R,0,H,center);cyl=cq.Solid.makeCylinder(r,35,(-65,-35,h),(1,0,0))
    c.original=cq.Compound.makeCompound([cone,cyl]);c.shape=cone.fuse(cyl).clean()
    def from_yz(y,z):
        radius=R*(1-z/H)
        return [-30-math.sqrt(radius*radius-(y+35)**2),y,z]
    def point(t):return from_yz(-35+r*math.cos(t),h+r*math.sin(t))
    ze=h+r*r/(H-h);ye=r*math.sqrt(1-r*r/(H-h)**2)
    zmax=(R*R/H+h)/(1+(R/H)**2);ymax=math.sqrt(r*r-(zmax-h)**2)
    pts={'A':point(1.5*math.pi),'B':point(.5*math.pi),'C':point(math.pi),'D':point(0),
         'E':from_yz(-35-ye,ze),'F':from_yz(-35+ye,ze),
         'G':from_yz(-35-math.sqrt(119),10),'H':from_yz(-35+math.sqrt(119),10),
         'Xmax_front':from_yz(-35-ymax,zmax),'Xmax_back':from_yz(-35+ymax,zmax)}
    for n,p in pts.items():
        method='过锥顶的柱面切平面界限点' if n in 'EF' else ('数值补充：真实最右极值' if n.startswith('Xmax') else '水平辅助面或公共对称面共同点')
        c.point(n,p,method=method)
    c.line('cone-cylinder-intersection',[point(t) for t in _angles()],role='solution',title='按柱侧圆顺序连接单闭环',names=list(pts),boundary=True)
    for z,label in [(15,'P'),(10,'R')]:
        dy=math.sqrt(r*r-(z-h)**2);rc=R*(1-z/H)
        c.line(label+'-cone-latitude',_circle([-30,-35,z],rc),method='horizontal_cone_circle',title=label+'面同时截锥为纬圆',surface='original')
        for sign in (-1,1):
            c.line(label+'-cylinder-generator-'+str(sign),[[-65,-35+sign*dy,z],[-30,-35+sign*dy,z]],method='horizontal_cylinder_generator',title=label+'面同时截柱为素线',surface='original')
    for n in 'EF':
        p=pts[n];t=(H-p[2])/H;foot=_add(S,_mul(_sub(p,S),1/t))
        c.line('tangent-cone-generator-'+n,[S,p,foot],method='apex_tangent_plane',title='过锥顶的共同辅助面截锥为素线',names=[n],surface='original')
        c.line('tangent-cylinder-generator-'+n,[[-65,p[1],p[2]],[-30,p[1],p[2]]],method='apex_tangent_plane',title='同一辅助面切柱的素线',surface='original')
        normal=[0,p[1]+35,p[2]-h]
        c.residual('apex_on_cylinder_tangent_plane_'+n,abs(_dot(normal,_sub(S,p)))/_norm(normal))
    c.residual('all_common_points_cone_mm',max(abs(math.hypot(p[0]+30,p[1]+35)-R*(1-p[2]/H)) for p in pts.values()))
    c.residual('all_common_points_cylinder_mm',max(abs(math.hypot(p[1]+35,p[2]-h)-r) for p in pts.values()))
    c.data['intersection_components']=[dict(id='single-curve',line_ids=['cone-cylinder-intersection'],closed=True)]
    c.data['parameters']=dict(cone_radius=25,cone_height=50,cylinder_radius=12,cylinder_length=35,axis_height=15,cone_center=center,cylinder_x=[-65,-30])
    return c.finish()


def _example_15(c):
    cq=c.cq;center=[-30,-35,28];R=25.;axis=[-42,-35];r0,r1,z0,z1=11.,7.,28.,65.
    sphere=cq.Solid.makeSphere(R,center,angleDegrees1=-90,angleDegrees2=90)
    frustum=cq.Solid.makeCone(r0,r1,z1-z0,(*axis,z0)).rotate((*axis,z0),(*axis,z1),90)
    c.original=cq.Compound.makeCompound([sphere,frustum]);c.shape=sphere.fuse(frustum).clean()
    b=(r1-r0)/(z1-z0);a=r0-b*z0;dx=axis[0]-center[0]
    def point(t):
        dot=dx*math.cos(t);aa=1+b*b;bb=2*b*(a+dot)-2*center[2]
        cc=a*a+2*a*dot+dx*dx+center[2]**2-R*R
        z=(-bb+math.sqrt(bb*bb-4*aa*cc))/(2*aa);r=a+b*z
        return [axis[0]+r*math.cos(t),axis[1]+r*math.sin(t),z]
    pts={'A':point(math.pi),'B':point(0),'C':point(1.5*math.pi),'D':point(.5*math.pi)}
    zg=(pts['A'][2]+pts['C'][2])/2;rg=a+b*zg;rs=math.sqrt(R*R-(zg-center[2])**2);distance=12.
    along=(rg*rg-rs*rs+distance*distance)/(2*distance);perp=math.sqrt(rg*rg-along*along)
    pts['E']=[axis[0]+along,axis[1]-perp,zg];pts['F']=[axis[0]+along,axis[1]+perp,zg]
    for n,p in pts.items():c.point(n,p,method='公共对称/侧平面特殊点' if n in 'ABCD' else '同一水平面内两截圆的真实交点')
    c.line('frustum-sphere-intersection',[point(t) for t in _angles()],role='solution',title='偏轴圆台与球的单闭环',names=list(pts),boundary=True)
    c.line('sphere-horizontal-circle',_circle([*center[:2],zg],rs),method='horizontal_sphere_circle',title='同一水平辅助面截球为圆',surface='original')
    c.line('frustum-horizontal-circle',_circle([*axis,zg],rg),method='horizontal_frustum_circle',title='同一水平辅助面截台为圆',names=['E','F'],surface='original')
    c.line('sphere-side-circle',_circle([axis[0],center[1],center[2]],math.sqrt(R*R-dx*dx),u=(0,1,0),v=(0,0,1)),method='side_sphere_circle',title='过台轴的侧平面截球为圆，求C/D',names=['C','D'],surface='original')
    for sign,n in [(-1,'A'),(1,'B')]:
        c.line('frustum-symmetry-generator-'+n,[[axis[0]+sign*r0,axis[1],z0],[axis[0]+sign*r1,axis[1],z1]],method='frustum_generatrix',title='公共正平对称面中的台素线',names=[n],surface='original')
    c.residual('two_surface_residual_mm',max(max(abs(math.dist(p,center)-R),abs(math.hypot(p[0]-axis[0],p[1]-axis[1])-(a+b*p[2]))) for p in pts.values()))
    c.data['intersection_components']=[dict(id='offset-single-loop',line_ids=['frustum-sphere-intersection'],closed=True)]
    c.data['parameters']=dict(sphere_center=center,sphere_radius=R,axis_xy=axis,frustum_z=[z0,z1],frustum_radii=[r0,r1])
    return c.finish()


def _example_16(c):
    cq=c.cq;origin=[-60,-35,60];axis=[.8,0,-.6];radial=[.6,0,.8]
    main=cq.Solid.makeCylinder(18,66,(-68,-35,22),(1,0,0));small=cq.Solid.makeCylinder(10,50,origin,axis)
    c.original=cq.Compound.makeCompound([main,small]);c.shape=main.fuse(small).clean()
    def point(t):
        y=-35+10*math.sin(t);z=22+math.sqrt(324-100*math.sin(t)**2)
        distance=(60+8*math.cos(t)-z)/.6
        return [-60+.8*distance+6*math.cos(t),y,z]
    a=math.asin(.6)
    angles={'A':math.pi,'B':0,'C':1.5*math.pi,'D':.5*math.pi,'E':math.pi+a,'F':TAU-a,'G':math.pi-a,'H':a}
    for n,t in angles.items():c.point(n,point(t),method='正平辅助面中两组素线的真实交点')
    c.line('oblique-cylinder-intersection',[point(t) for t in _angles()],role='solution',title='A-E-C-F-B-H-D-G单闭环',names=list(angles),boundary=True)
    for dy,label in [(-10,'Q'),(10,'R'),(-6,'S'),(6,'T')]:
        z=22+math.sqrt(324-dy*dy)
        c.line(label+'-main-generator',[[-68,-35+dy,z],[-2,-35+dy,z]],method='frontal_main_generator',title=label+'正平面截大柱上表面为素线',surface='original')
        offsets=[0.] if abs(dy)==10 else [-math.sqrt(100-dy*dy),math.sqrt(100-dy*dy)]
        for index,offset in enumerate(offsets):
            start=_add(_add(origin,_mul(radial,offset)),[0,dy,0]);end=_add(start,_mul(axis,50))
            c.line(label+'-small-generator-'+str(index),[start,end],method='frontal_oblique_generator',title='同一'+label+'面截斜柱为轴向素线',surface='original')
    c.residual('orthogonal_axis_radial_basis',abs(_dot(axis,radial)),1e-12)
    c.data['intersection_components']=[dict(id='single-oblique-loop',line_ids=['oblique-cylinder-intersection'],closed=True)]
    c.data['parameters']=dict(main_radius=18,main_center_yz=[-35,22],small_origin=origin,small_axis=axis,small_length=50,small_radius=10)
    return c.finish()


def _example_17(c):
    cq=c.cq;center=[-30,-35,30];R,r=25.,18.
    main=cq.Solid.makeCylinder(R,30,(-30,-35,0))
    hemi=cq.Solid.makeSphere(R,center,angleDegrees1=0,angleDegrees2=90)
    small=cq.Solid.makeCylinder(r,35,(-65,-35,30),(1,0,0))
    c.original=cq.Compound.makeCompound([main,hemi,small]);c.shape=main.fuse(hemi).fuse(small).clean()
    xjoin=-30-math.sqrt(R*R-r*r)
    def lower(y):return [-30-math.sqrt(R*R-(y+35)**2),y,30-math.sqrt(r*r-(y+35)**2)]
    pts={'A':lower(-35),'B':lower(-44),'C':lower(-26),'D':lower(-48.5),'E':lower(-21.5),
         'F':[xjoin,-53,30],'G':[xjoin,-17,30],'T':[xjoin,-35,48]}
    for n,p in pts.items():c.point(n,p,method='三面共点' if n in 'FG' else ('同轴球柱交圆' if n=='T' else '大柱/小柱共同点'))
    upper=_circle([xjoin,-35,30],r,u=(0,1,0),v=(0,0,1),end=math.pi,n=48)
    c.line('upper-sphere-circle',upper,role='solution',title='上段：同轴球柱相贯半圆',names=['F','G','T'],boundary=True)
    c.line('lower-cylinder-curve',[lower(-53+36*i/96) for i in range(97)],role='solution',title='下段：两柱空间曲线',names=list('ABCDE'),boundary=True)
    c.line('small-side-circle',_circle([xjoin,-35,30],r,u=(0,1,0),v=(0,0,1)),method='side_cylinder_circle',title='小柱侧积聚圆区分上下两段',surface='original')
    c.line('main-equatorial-circle',_circle(center,R),method='triple_point_equator',title='三面共点位于球/大柱接合圆，但该相切圆不另画棱',surface='original')
    triple=[pts['F'],pts['G']]
    c.residual('triple_points_sphere_mm',max(abs(math.dist(p,center)-R) for p in triple))
    c.residual('triple_points_main_cylinder_mm',max(abs(math.hypot(p[0]+30,p[1]+35)-R) for p in triple))
    c.residual('triple_points_small_cylinder_mm',max(abs(math.hypot(p[1]+35,p[2]-30)-r) for p in triple))
    c.data['intersection_components']=[dict(id='upper',line_ids=['upper-sphere-circle'],closed=False),dict(id='lower',line_ids=['lower-cylinder-curve'],closed=False)]
    c.data['junction_points']=['F','G'];c.data['intersection_closed']=True
    c.data['parameters']=dict(center=center,big_radius=R,small_radius=r,small_x=[-65,-30],upper_plane_x=xjoin)
    return c.finish()


def build_textbook_ch4_case(key):
    """Return fresh metadata, a validated BRep, partial givens and constructions."""
    if key not in _SPECS:
        raise ValueError('Unknown chapter-four textbook case: '+repr(key))
    import cadquery as cq
    c=_Case(cq,key)
    if '-ex-' in key:
        number=int(key.rsplit('-',1)[1])
        builder=globals().get('_example_'+str(number))
        if builder is None:raise RuntimeError('Chapter-four builder is still being implemented: '+key)
        return builder(c)
    fig=int(key.rsplit('-',1)[1])
    if fig in (3,4,9,11,12,13):return _basic_points(c,fig)
    if fig in (16,17,18):return _polyhedral_sections(c,fig)
    if fig in (19,20):return _hex_tasks(c,fig)
    return _orthogonal_entry(c)
