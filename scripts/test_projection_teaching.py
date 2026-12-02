"""Public-output tests for the chapter 3–4 teaching generator."""
import importlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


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


if __name__ == '__main__':
    unittest.main()
