"""Export and installation must preserve and enforce construction contracts."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import builtin_projection
import course_packaging
from test_builtin_projection import (
    TEACHING, embedded_document, fixture_payload, write_bundle,
    write_fixture_manifest,
)


TEMPLATE = '<!doctype html><script id="course-data" type="application/json">__COURSE_DATA__</script>'


def course_with_lesson(lesson, *, required=True):
    course = dict(edition='teaching', title='约束课程', cases=[
        dict(id='translated-segment', title='移动后的投影线段',
             document=embedded_document('lesson-data', lesson))])
    if required:
        course['packaging'] = dict(construction_contract_version=1)
    return course


def geometric_lesson():
    return dict(version=1, mode='full',
                views=dict(front=dict(label='V', bounds=[0, 0, 120, 80]),
                           top=dict(label='H', bounds=[0, 80, 120, 80])),
                scene=dict(elements=[dict(id='known-edge', type='polyline', layer='given',
                                          view='front', stage=0, points=[[20, 20], [80, 20]])]),
                timeline=dict(version=1, actions=[]),
                projection_contract=dict(version=1, kind='geometric',
                                         reason='Two-view auxiliary-plane construction',
                                         points=[], strokes=[]))


class ProjectionContractPackagingTests(unittest.TestCase):
    def test_null_contract_version_is_not_a_request_for_legacy_packaging(self):
        course = course_with_lesson(dict(version=1))
        course['packaging']['construction_contract_version'] = None
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'construction_contract_version'):
                course_packaging.write_course_bundle(
                    course, Path(directory)/'course.html', template=TEMPLATE)

    def test_registered_course_refuses_missing_contract_before_output_creation(self):
        course = course_with_lesson(dict(version=1, scene=dict(elements=[])))
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)/'new'/'course.html'
            with self.assertRaisesRegex(ValueError, 'projection_contract|construction contract'):
                course_packaging.write_course_bundle(course, output, template=TEMPLATE)
            self.assertFalse(output.parent.exists())

    def test_legacy_course_does_not_hide_an_invalid_contract_it_contains(self):
        lesson = dict(version=1, projection_contract=dict(version=999))
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'projection_contract|construction contract'):
                course_packaging.write_course_bundle(
                    course_with_lesson(lesson, required=False),
                    Path(directory)/'course.html', template=TEMPLATE)

    def test_installation_rejects_removed_certificate_despite_matching_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_bundle(root)
            course = fixture_payload(root/TEACHING)
            course['packaging']['construction_contract_version'] = 1
            (root/TEACHING).write_text(embedded_document('course-data', course), encoding='utf-8')
            write_fixture_manifest(root)
            report = builtin_projection.verify_builtin_assets(root)
            self.assertFalse(report['ready'])
            self.assertIn(TEACHING, report['invalid'])
            self.assertRegex(' '.join(report['errors'][TEACHING]),
                             'projection_contract|construction contract')

    def test_current_installation_cannot_silently_revert_to_legacy_course(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_bundle(root)
            with patch.object(builtin_projection, 'DEFAULT_ASSET_ROOT', root):
                report = builtin_projection.verify_builtin_assets()
            self.assertFalse(report['ready'])
            self.assertRegex(' '.join(report['errors'][TEACHING]),
                             'construction_contract_version')

    def test_contract_manifest_requires_course_marker_even_in_external_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_bundle(root)
            manifest = json.loads((root/'manifest.json').read_text())
            manifest.update(schema_version=3, construction_contract_version=1)
            (root/'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
            report = builtin_projection.verify_builtin_assets(root)
            self.assertFalse(report['ready'])
            self.assertIn(TEACHING, report['invalid'])
            self.assertRegex(' '.join(report['errors'][TEACHING]),
                             'construction_contract_version')

    def test_repacking_preserves_required_contract_and_original_lesson_bytes(self):
        course = course_with_lesson(geometric_lesson())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            entry = root/'first'/'course.html'
            course_packaging.write_course_bundle(course, entry, template=TEMPLATE)
            self.assertEqual(course_packaging.read_course_payload(entry)['packaging']
                             ['construction_contract_version'], 1)
            restored = course_packaging.read_course_bundle(entry)
            self.assertEqual(restored, course)
            second = root/'repacked'/'course.html'
            course_packaging.write_course_bundle(restored, second, template=TEMPLATE)
            self.assertEqual(course_packaging.read_course_bundle(second), course)

    def test_valid_two_view_certificate_cannot_cover_tampered_three_view_lesson(self):
        lesson = geometric_lesson()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            course_packaging.write_course_bundle(course_with_lesson(lesson),
                                                root/'valid.html', template=TEMPLATE)
            tampered = deepcopy(lesson)
            tampered['views']['left'] = dict(label='W', bounds=[120, 0, 120, 80])
            with self.assertRaises(ValueError):
                course_packaging.write_course_bundle(course_with_lesson(tampered),
                                                    root/'tampered.html', template=TEMPLATE)
            self.assertFalse((root/'tampered.html').exists())

    def test_installation_validates_certificate_content_after_hashes_are_recomputed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_bundle(root)
            course = fixture_payload(root/TEACHING)
            lesson = geometric_lesson()
            lesson['model3d'] = dict(version=2, kind='primitives',
                                    points=[dict(id='P', at=[0, 0, 0])], lines=[], faces=[])
            course['cases'][0]['document'] = embedded_document('lesson-data', lesson)
            (root/TEACHING).write_text(embedded_document('course-data', course), encoding='utf-8')
            write_fixture_manifest(root)
            self.assertTrue(builtin_projection.verify_builtin_assets(root)['ready'])
            lesson['views']['left'] = dict(label='W', bounds=[120, 0, 120, 80])
            course['cases'][0]['document'] = embedded_document('lesson-data', lesson)
            (root/TEACHING).write_text(embedded_document('course-data', course), encoding='utf-8')
            write_fixture_manifest(root)
            report = builtin_projection.verify_builtin_assets(root)
            self.assertFalse(report['ready'])
            self.assertIn(TEACHING, report['invalid'])
            self.assertNotIn('SHA-256', ' '.join(report['errors'][TEACHING]))


if __name__ == '__main__':
    unittest.main()
