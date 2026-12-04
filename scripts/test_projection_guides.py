"""Geometry regressions for projection guide placement, persistence and paired feet."""
from copy import deepcopy
import unittest

from projection_constraints import _anchored, validate_projection_contract
from projection_guides import reserve_cad_space, validate_auxiliary_guides
from projection_textbook_cases import build_textbook_lesson


class ProjectionGuideTests(unittest.TestCase):
    def test_single_coordinate_does_not_fix_a_point(self):
        line=dict(type='polyline',points=[[1,2],[4,2],[8,2],[8,9]])
        self.assertFalse(_anchored([4,2],line))
        self.assertTrue(_anchored([8,2],line))
        self.assertTrue(_anchored([1,2],line))
        self.assertFalse(_anchored([2,0],dict(type='circle',center=[0,0],radius=2)))

    def test_geometry_drives_panel_placement(self):
        guide=dict(id='g',type='polyline',points=[[2,2],[25,25]],layer='transfer',view='guide')
        cad_line=dict(id='p',type='polyline',points=[[12,12],[16,16]],view='iso',layer='solution')
        lesson=dict(views={'iso':{'bounds':[10,10,10,10]}},model3d={'kind':'primitives'},
                    scene={'width':50,'height':50,'elements':[guide,cad_line]})
        initial=deepcopy(guide)
        with self.assertRaisesRegex(ValueError,'CAD covers'):
            validate_auxiliary_guides(lesson)
        reserve_cad_space(lesson)
        self.assertEqual(guide,initial)
        self.assertEqual(cad_line['points'][0][0]-lesson['views']['iso']['bounds'][0],2)
        validate_auxiliary_guides(lesson)
        after=deepcopy(lesson)
        reserve_cad_space(lesson)
        self.assertEqual(after,lesson)
        guide['hide_after_action_id']='next'
        with self.assertRaisesRegex(ValueError,'stay visible'):
            validate_auxiliary_guides(lesson)

    def test_feet_require_finite_ordered_projectors(self):
        for case,count in [('ch3_ex_12',1),('ch3_fig_3_63b',1),('ch3_fig_3_63c',2),('ch3_fig_3_63d',1)]:
            with self.subTest(case=case):
                lesson,_=build_textbook_lesson({'id':case})
                records=lesson['projection_contract']['paired_transfers']
                self.assertEqual(len(records),count)
                validate_projection_contract(lesson,require=True)
                guides={row['guide'] for row in records}
                next(e for e in lesson['scene']['elements'] if e['id'] in guides)['points'][-1][0]+=3
                with self.assertRaises(ValueError):
                    validate_projection_contract(lesson,require=True)

    def test_direct_measurement_requires_no_invented_transfer(self):
        for suffix in 'aefg':
            lesson,_=build_textbook_lesson({'id':'ch3_fig_3_63'+suffix})
            self.assertFalse(lesson['projection_contract'].get('paired_transfers'))
