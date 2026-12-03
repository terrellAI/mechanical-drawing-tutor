"""Public-output tests for the chapter 3–4 teaching generator."""
import importlib
import importlib.util
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


class ProjectionTeachingTests(unittest.TestCase):
    def api(self):
        self.assertIsNotNone(importlib.util.find_spec('projection_teaching'),
                             'The chapter 3–4 teaching generator is not implemented')
        return importlib.import_module('projection_teaching')

    def test_curriculum_covers_every_chapter_section(self):
        api = self.api()
        specs = api.curriculum_specs()
        sections = {s['section'] for s in specs}
        self.assertTrue({f'3-{i}' for i in range(1, 7)} <= sections)
        self.assertTrue({f'4-{i}' for i in range(1, 6)} <= sections)
        self.assertEqual(len(specs), len({s['id'] for s in specs}))
        self.assertTrue(all(s['source_pages'] and s['explanation'] for s in specs))

    def test_regression_selector_has_twenty_distinct_geometries(self):
        specs = self.api().regression_specs()
        self.assertEqual(len(specs), 20)
        self.assertEqual(len({s['id'] for s in specs}), 20)
        self.assertTrue(all(s['kind'] == 'solid' for s in specs),
                        'The regression page must test complex models, not basic projection principles')
        self.assertEqual({'textbook_complex', 'skill_complex'}, {s['family'] for s in specs})
        self.assertTrue(all(len(s['complexity_features']) >= 2 for s in specs))
        self.assertTrue(all(s['source_label'] and s['test_focus'] for s in specs))

    def test_point_and_collapsing_line_export_with_real_3d(self):
        api = self.api()
        from interactive_lesson import validate_lesson, write_lesson
        candidates = [s for s in api.curriculum_specs() if s['id'] in ('point-three-views', 'perpendicular-lines')]
        self.assertEqual(len(candidates), 2)
        with tempfile.TemporaryDirectory() as tmp:
            for spec in candidates:
                lesson, checks = api.build_teaching_lesson(spec)
                validate_lesson(lesson)
                self.assertEqual(lesson['model3d']['version'], 2)
                self.assertTrue(lesson['model3d']['points'] or lesson['model3d']['lines'])
                self.assertEqual(set(lesson['views']) & {'front', 'top', 'left', 'iso'}, {'front', 'top', 'left', 'iso'})
                self.assertTrue(all(c['passed'] for c in checks))
                out = Path(tmp)/(spec['id']+'.html')
                write_lesson(lesson, out)
                self.assertIn('model3d', out.read_text())

    def test_bundle_selects_documents_without_network_dependencies(self):
        api = self.api()
        specs = api.curriculum_specs()[:2]
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)/'teaching.html'
            api.write_course(specs, target, edition='teaching')
            text = target.read_text()
            self.assertIn('id="case-select"', text)
            self.assertIn('srcdoc', text)
            self.assertNotIn('<script src=', text)
            self.assertNotIn('https://cdn.', text)
            data = api.read_course_payload(target)
            self.assertEqual(len(data['cases']), 2)
            self.assertTrue(all(c['document'] and c['checks'] for c in data['cases']))

    def assert_completed_endpoint_constructions(self, lesson):
        elements = {item['id']: item for item in lesson['scene']['elements']}
        completed = {item['id'] for item in elements.values() if item.get('stage', 0) == 0}
        checked = 0
        for action in lesson['timeline']['actions']:
            for identifier in action['targets']:
                item = elements[identifier]
                if (action['kind'] == 'draw' and item.get('view') == 'left'
                        and item['layer'] == 'solution' and item.get('line_type') != 'center'):
                    checked += 1
                    anchors = [elements[source]['at'] for source in action['sources']
                               if source in completed and elements[source]['type'] == 'point'
                               and elements[source].get('view') == 'left']
                    for endpoint in (item['points'][0], item['points'][-1]):
                        self.assertTrue(any(math.dist(endpoint, point) < 1e-5 for point in anchors),
                                        f"{identifier} has an endpoint without a completed construction: {endpoint}")
            completed.update(action['targets'])
        self.assertGreater(checked, 0)

    def test_unnamed_polygon_vertices_are_constructed_before_answer_edges(self):
        api = self.api()
        for offset, factor in (([0, 0, 0], 1), ([13, -19, 7], 1.7)):
            # A finite inclined face has more vertices than any old teaching
            # anchor cap. Only one is named; its given projections still show
            # the complete boundary, so every unnamed endpoint needs locating.
            vertices = [[offset[0]+factor*12*math.cos(2*math.pi*i/17),
                         offset[1]+factor*12*math.sin(2*math.pi*i/17),
                         offset[2]+factor*(20+4*math.cos(2*math.pi*i/17))]
                        for i in range(17)]
            geometry = dict(points={'A': vertices[0]}, lines=[],
                            faces=[dict(id='finite-face', points=vertices)],
                            checks=[], parameters={}, auxiliary={})
            spec = dict(id=f'synthetic-unnamed-{factor}', title='有限面片', kind='primitive',
                        recipe='synthetic', goal='由已知两视图补全左视图', section='3-4')
            with patch('projection_primitive_cases.build_primitive_case', return_value=geometry):
                lesson, _ = api.build_teaching_lesson(spec)
            self.assert_completed_endpoint_constructions(lesson)

    def test_solid_required_endpoints_are_not_dropped_by_landmark_limit(self):
        try:
            import cadquery as cq
        except ImportError:
            self.skipTest('optional CadQuery/OCP is not installed')
        api = self.api()
        shape = cq.Workplane('XY').polygon(17, 40).extrude(25).val().translate((5, -8, 4))
        vertices = [list(vertex.toTuple()) for vertex in shape.Vertices()]
        geometry = dict(shape=shape, points={f'P{i}': point for i, point in enumerate(vertices)},
                        centerlines=[], checks=[], parameters={}, notes=[], source_mode='dimensioned')
        spec = dict(id='synthetic-many-vertices', title='多棱柱', kind='solid', recipe='synthetic',
                    goal='由已知两视图补全左视图', section='4-1')
        with patch('projection_solid_cases.build_solid_case', return_value=geometry):
            lesson, _ = api.build_teaching_lesson(spec)
        self.assert_completed_endpoint_constructions(lesson)

    def test_primitive_visibility_splits_keep_source_coordinates(self):
        # The square at y=-1 occludes only the middle of this sloping line
        # from the front; the resulting visibility endpoints are not named.
        geometry = dict(points={'A': [-20, -20, 5], 'B': [20, 20, 25]},
                        lines=[dict(id='segment', points=[[-20, -20, 5], [20, 20, 25]])],
                        faces=[dict(id='screen', points=[[-5, -1, 0], [5, -1, 0],
                                                         [5, -1, 30], [-5, -1, 30]])])
        projections = self.api()._primitive_projections(geometry, include_sources=True)
        for view in ('front', 'top', 'left', 'iso'):
            for kind in ('visible', 'hidden'):
                paths = projections[view][kind]
                records = projections[view]['source_paths'][kind]
                self.assertEqual(len(paths), len(records))
                for path, record in zip(paths, records):
                    self.assertEqual(len(path), len(record['points']))
                    for xy, (x, y, z) in zip(path, record['points']):
                        expected = {'front': (x, z), 'top': (x, y), 'left': (-y, z),
                                    'iso': ((x+y)/math.sqrt(2), (-x+y+2*z)/math.sqrt(6))}[view]
                        self.assertLess(math.dist(xy, expected), 1e-8)
        split_points = [point for record in projections['front']['source_paths']['hidden']
                        for point in record['points'] if abs(point[0]-point[1]) < 1e-8]
        self.assertTrue(any(math.dist(point, [-1, -1, 14.5]) < 1e-8 for point in split_points))

    def test_single_point_transfer_draws_each_guide_only_once(self):
        geometry = dict(points={'P': [17, -23, 41]}, lines=[], faces=[],
                        checks=[], parameters={}, auxiliary={})
        spec = dict(id='synthetic-single-transfer', title='点的三投影', kind='primitive',
                    recipe='synthetic', goal='由两投影确定第三投影', section='3-2')
        with patch('projection_primitive_cases.build_primitive_case', return_value=geometry):
            lesson, _ = self.api().build_teaching_lesson(spec)
        elements = {item['id']: item for item in lesson['scene']['elements']}
        drawn = set()
        for action in lesson['timeline']['actions']:
            if action['kind'] != 'draw':
                continue
            for target in action['targets']:
                item = elements[target]
                if item['type'] != 'polyline' or item.get('view') != 'guide':
                    continue
                path = tuple(tuple(round(value, 7) for value in point) for point in item['points'])
                key = min(path, tuple(reversed(path)))
                self.assertNotIn(key, drawn, 'A single construction repeats the same guide')
                drawn.add(key)
        self.assertGreaterEqual(len(drawn), 3)


if __name__ == '__main__':
    unittest.main()
