"""Changing certificate metadata must not hide an unsupported answer."""
import unittest

from projection_constraints import constrain_projection_lesson, validate_projection_contract
from test_projection_constraints import specimen


class ProjectionConstraintAdversarialTests(unittest.TestCase):
    def completed_segment(self):
        lesson, origins = specimen()
        constrain_projection_lesson(lesson, origins, 1, given_views=['front', 'top'])
        return lesson

    def test_alias_cannot_exclude_the_actual_answer_view_from_coverage(self):
        lesson = self.completed_segment()
        lesson['projection_contract']['views']['left'] = 'guide'
        lesson['projection_contract']['points'] = []
        lesson['projection_contract']['strokes'] = []
        lesson['timeline']['actions'] = [a for a in lesson['timeline']['actions'] if a['id'] == 'answer']
        lesson['timeline']['actions'][0]['sources'] = []
        lesson['scene']['elements'] = [e for e in lesson['scene']['elements']
                                       if e['id'] in ('front-edge', 'top-edge', 'left-edge')]
        with self.assertRaises(ValueError):
            validate_projection_contract(lesson, require=True)

    def test_stage_zero_answer_still_requires_an_owned_construction(self):
        lesson = self.completed_segment()
        lesson['projection_contract']['strokes'] = []
        lesson['timeline']['actions'] = [a for a in lesson['timeline']['actions'] if a['id'] != 'answer']
        next(e for e in lesson['scene']['elements'] if e['id'] == 'left-edge')['stage'] = 0
        with self.assertRaises(ValueError):
            validate_projection_contract(lesson, require=True)

    def test_unsupported_computed_line_cannot_become_an_on_path_known_source(self):
        lesson = self.completed_segment()
        source = next(e for e in lesson['scene']['elements'] if e['id'] == 'front-edge')
        source.update(layer='construction', stage=1)
        lesson['timeline']['actions'].insert(0, dict(
            id='unsupported-computed-line', stage=1, kind='draw', targets=['front-edge'], sources=[],
            title='Computed source', description='', duration_ms=500, hold_ms=100,
            disclosure='construction'))
        with self.assertRaises(ValueError):
            validate_projection_contract(lesson, require=True)

    def test_coordinate_ranges_alone_do_not_establish_corresponding_points(self):
        lesson, origins = specimen()
        target = next(e for e in lesson['scene']['elements'] if e['id'] == 'left-edge')
        # Both height/depth levels cross the supplied finite outlines, but the
        # first pair crosses them at different x, hence denotes different points.
        target['points'] = [[665, 130], [675, 160]]
        with self.assertRaises(ValueError):
            constrain_projection_lesson(lesson, origins, 1, given_views=['front', 'top'])

    def test_miter_cannot_retire_before_the_depth_transfer_uses_it(self):
        lesson = self.completed_segment()
        route = next(r for r in lesson['projection_contract']['points'] if r['method'] == 'transfer')
        incoming = next(a for a in lesson['timeline']['actions'] if route['legs'][1] in a['targets'])
        baseline = next(e for e in lesson['scene']['elements'] if e['id'] == route['miter'])
        baseline['hide_after_action_id'] = incoming['id']
        with self.assertRaises(ValueError):
            validate_projection_contract(lesson, require=True)

    def test_transparent_turn_does_not_count_as_a_visible_mark(self):
        lesson = self.completed_segment()
        route = next(r for r in lesson['projection_contract']['points'] if r['method'] == 'transfer')
        next(e for e in lesson['scene']['elements'] if e['id'] == route['turn'])['opacity'] = 0
        with self.assertRaises(ValueError):
            validate_projection_contract(lesson, require=True)

    def test_plane_letter_aliases_cannot_bypass_ordinary_three_view_coverage(self):
        lesson = self.completed_segment()
        aliases = dict(front='V', top='H', left='W')
        lesson['views'] = {aliases.get(key, key): value for key, value in lesson['views'].items()}
        for element in lesson['scene']['elements']:
            element['view'] = aliases.get(element['view'], element['view'])
        lesson['projection_contract'] = dict(version=1, kind='geometric',
                                             reason='Normal projection plane names', points=[], strokes=[])
        with self.assertRaises(ValueError):
            validate_projection_contract(lesson, require=True)


if __name__ == '__main__':
    unittest.main()
