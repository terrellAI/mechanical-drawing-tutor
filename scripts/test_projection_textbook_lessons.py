"""Regression checks on exported construction geometry, not just 3D metrics."""
import math
import unittest

from projection_curriculum import curriculum_specs
from projection_teaching import build_teaching_lesson


class TextbookConstructionLessonTests(unittest.TestCase):
    def test_each_plane_change_has_a_real_3d_stage_and_hinged_new_plane(self):
        lesson = self.lesson22()
        model = lesson['model3d']
        stages = model['projection_stages']
        self.assertEqual(stages[0]['planes'], ['H', 'V'])
        self.assertEqual(stages[1]['planes'], ['H', 'V1'])
        self.assertEqual(stages[1]['end_action_id'], 'pc1-connect-0')
        new_plane = next(p for p in model['faces'] if p['id'] == 'plane-V1')
        self.assertEqual(new_plane['plane_name'], 'V1')
        self.assertEqual(new_plane['motion']['kind'], 'erect_plane')
        self.assertEqual(new_plane['motion']['origin'], [-44.4, -44.2, 0.0])
        for point in model['points']:
            if point['id'].startswith('object-'):
                self.assertNotIn('motion', point)
        for name in ('A', 'B'):
            result = next(p for p in model['points'] if p['id'] == 'pc1-' + name + '-new-3d')
            self.assertTrue(result['is_result'])
            self.assertEqual(result['plane_name'], 'V1')

    def lesson22(self):
        spec = next(s for s in curriculum_specs() if s['id'] == 'change-plane-line')
        return build_teaching_lesson(spec)[0]

    def test_line_change_draws_an_unfolded_new_projection(self):
        lesson = self.lesson22()
        metadata = lesson['teaching_metadata']
        self.assertEqual(metadata.get('construction_type'), 'plane_change')
        self.assertEqual(metadata['source_pages'], [101, 102])
        self.assertIn('V1', lesson['views'])
        elements = {e['id']: e for e in lesson['scene']['elements']}
        self.assertNotIn('miter-45', elements)
        bindings = metadata['plane_changes'][0]['scene_bindings']
        axis = elements[bindings['axis']]['points']
        direction = [axis[-1][i] - axis[0][i] for i in range(2)]
        norm = math.hypot(*direction)
        normal = [-direction[1] / norm, direction[0] / norm]
        new_points = []
        scale = metadata['page_scale']
        for name, height in [('A', 5), ('B', 53)]:
            item = bindings['points'][name]
            old = elements[item['retained']]['at']
            new = elements[item['new']]['at']
            offset = [new[i] - axis[0][i] for i in range(2)]
            old_offset = [old[i] - axis[0][i] for i in range(2)]
            self.assertAlmostEqual(abs(sum(offset[i] * normal[i] for i in range(2))) / scale, height)
            self.assertLess(sum(offset[i] * normal[i] for i in range(2)) *
                            sum(old_offset[i] * normal[i] for i in range(2)), 0)
            connector = [new[i] - old[i] for i in range(2)]
            self.assertAlmostEqual(sum(connector[i] * direction[i] for i in range(2)), 0, places=7)
            new_points.append(new)
        self.assertAlmostEqual(math.dist(*new_points) / scale, 52)

    def test_new_points_wait_for_their_construction_and_survive_helpers_off(self):
        lesson = self.lesson22()
        metadata = lesson['teaching_metadata']
        self.assertEqual(metadata.get('construction_type'), 'plane_change')
        bindings = metadata['plane_changes'][0]['scene_bindings']
        actions = lesson['timeline']['actions']
        action_order = {a['id']: i for i, a in enumerate(actions)}
        elements = {e['id']: e for e in lesson['scene']['elements']}
        model_points = {p['id']: p for p in lesson['model3d']['points']}
        for name in ('A', 'B'):
            item = bindings['points'][name]
            self.assertLess(action_order[item['projector_action']], action_order[item['transfer_action']])
            self.assertLess(action_order[item['transfer_action']], action_order[item['mark_action']])
            self.assertEqual(elements[item['new']]['layer'], 'solution')
            self.assertEqual(model_points[item['model_new']]['action_id'], item['mark_action'])
        self.assertFalse(any('转向后传到左视' in a['title'] for a in actions))


if __name__ == '__main__':
    unittest.main()
