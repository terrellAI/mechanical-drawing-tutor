"""Complete solved-example corpus from chapters 3–4, with source traceability.

40 numbered worked examples + 28 explicitly classified supplementary method
families. Coordinate choices not printed in the textbook are labelled as
independent test parameters. The original 20-complex-model lab stays separate.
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

EXPECTED_NUMBERED = {f'3-{n}' for n in range(1,24)} | {f'4-{n}' for n in range(1,18)}
EXPECTED_COUNT = 68


def _spec(case):
    number = case.get('example_number')
    if number:
        chapter = int(number.split('-')[0])
        group = f'第{chapter}章 · 完整解答例题'
        label = '例 ' + number
    else:
        chapter = 4 if case['id'].startswith('ch4') else 3
        category = case.get('category','method_construction')
        group = f'第{chapter}章 · ' + ('直接度量构型' if category in ('direct_metric','direct_metric_illustration') else '补充构造与方法')
        label = '图 ' + '、'.join(case['source_figures'])
    title = case['title']
    if number and not title.startswith('例'):title='例 '+number+' · '+title
    known=case.get('known',[])
    steps=case.get('solution_steps',[])
    return dict(id=case['id'],title=title,section=group,source_group=group,
                source_pages=list(case['source_pages']),source_figures=list(case['source_figures']),
                example_number=number,category=case.get('category','solved_example' if number else 'method_construction'),
                goal=case['goal'],known=deepcopy(known),solution_steps=deepcopy(steps),
                answer_summary=case.get('answer_summary',''),
                explanation=['已知：'+'；'.join(known)] + list(steps),
                pitfall=case.get('pitfall','保留题设的方向、有限区域和分支条件；只满足某一个投影关系并不足以完成本题。'),
                source_label=label+' · 图 '+'、'.join(case['source_figures']),
                source_basis=case.get('parameter_note','未标注的模型参数为满足教材结构关系的独立测试参数。'),
                complexity_features=deepcopy(known),
                test_focus=case.get('test_focus',[case['goal']]),
                kind='solid' if chapter==4 else 'primitive',family='textbook_solved',
                usage_examples=[
                    dict(label='直接打开内置例题',prompt=f'打开内置教材完整例题 HTML，定位{label}。使用已安装文件。'),
                    dict(label='逐步讲解',prompt=f'用{label}解释每一步为什么成立，保留教材题设、所有解支与同源三维；换面题展示每次换面的三维结果。'),
                    dict(label='检查我的作图',prompt=f'按{label}的完整解答与几何核验检查我的作图，指出第一处不满足投影关系的位置。')])


def textbook_specs():
    from projection_textbook_ch3_basic import basic_cases
    from projection_textbook_ch3_transform import transform_cases
    from projection_textbook_ch4 import list_textbook_ch4_specs
    cases=basic_cases()+transform_cases()+list_textbook_ch4_specs()
    specifications=[_spec(case) for case in cases]
    numbers=[s['example_number'] for s in specifications if s['example_number']]
    if len(specifications)!=EXPECTED_COUNT or set(numbers)!=EXPECTED_NUMBERED or len(numbers)!=len(EXPECTED_NUMBERED):
        raise ValueError('Textbook corpus must contain all 40 numbered examples and 28 distinct supplementary families')
    if len({s['id'] for s in specifications})!=len(specifications):
        raise ValueError('Duplicate textbook case IDs')
    return specifications


def build_textbook_case(identifier):
    if identifier.startswith('ch4'):
        from projection_textbook_ch4 import build_textbook_ch4_case
        return build_textbook_ch4_case(identifier)
    from projection_textbook_ch3_basic import CASE_IDS as BASIC_IDS, build_basic_case
    if identifier in BASIC_IDS:return build_basic_case(identifier)
    from projection_textbook_ch3_transform import build_transform_case
    return build_transform_case(identifier)


def build_textbook_lesson(spec):
    from projection_textbook_render import build_primitive_textbook_lesson
    case=build_textbook_case(spec['id'])
    if 'shape' in case and case.get('plane_changes'):
        from projection_textbook_render import build_solid_plane_change_lesson
        return build_solid_plane_change_lesson(case)
    if case.get('plane_changes'):
        from projection_textbook_lesson import build_plane_change_lesson
        lesson,checks=build_plane_change_lesson(spec,case['points'],case['plane_changes'],case['segments'],
                faces=[f['point_names'] for f in case.get('faces',[]) if f.get('point_names')],
                checks=case['checks'],notes=case['solution_steps'],given_points=case['given_points'],fixture=case)
    elif 'shape' in case:
        from projection_textbook_render import build_solid_textbook_lesson
        lesson,checks=build_solid_textbook_lesson(case)
    else:lesson,checks=build_primitive_textbook_lesson(case)
    return lesson,checks
