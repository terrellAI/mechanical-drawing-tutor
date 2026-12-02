"""Behavioral contracts for zero-thickness teaching geometry and export safety."""
import copy
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from interactive_lesson import validate_lesson, validate_model3d, write_lesson
from test_interactive_lesson import lesson_fixture


def primitive_model_fixture():
    return {
        "version": 2, "kind": "primitives", "label": "点线面的真实教学坐标",
        "unit": "mm", "source_mode": "proportional", "bounds": [0, 0, 0, 20, 10, 10],
        "points": [
            {"id": "A", "at": [0, 0, 0], "label": "A", "role": "object", "size_px": 7},
            {"id": "a", "at": [20, 0, 0], "label": "a′", "role": "projection", "action_id": "aux-mark"},
        ],
        "lines": [
            {"id": "AB", "points": [[0, 0, 0], [20, 10, 10]], "role": "object"},
            {"id": "ray", "points": [[0, 0, 0], [20, 0, 0], [20, 10, 0]],
             "role": "construction", "color": "#123456", "action_id": "height-stroke"},
        ],
        "faces": [{"id": "H", "points": [[0, 0, 0], [20, 0, 0], [20, 10, 0], [0, 10, 0]],
                   "role": "construction", "color": "#abcdef", "opacity": .2}],
    }


def primitive_lesson_fixture():
    lesson = lesson_fixture()
    lesson["model3d"] = primitive_model_fixture()
    return lesson


def solid_overlay_lesson_fixture():
    lesson = lesson_fixture()
    helper = primitive_model_fixture()
    helper["faces"] = []
    helper["points"] = [{"id": "surface-A", "at": [10, 5, 5], "role": "projection", "action_id": "aux-mark"}]
    helper["lines"] = [{"id": "surface-ray", "points": [[0, 0, 0], [20, 0, 0]], "role": "construction", "action_id": "height-stroke"}]
    lesson["model3d"] = {
        "version": 1, "unit": "mm", "source_mode": "proportional", "bounds": [0, 0, 0, 20, 10, 10],
        "positions": [0, 0, 0, 20, 0, 0, 0, 10, 10],
        "normals": [0, 0, 1, 0, 0, 1, 0, 0, 1],
        "edge_positions": [0, 0, 0, 20, 0, 0], "triangle_count": 1, "edge_segment_count": 1,
        "teaching_primitives": helper,
    }
    return lesson


class ProjectionPrimitiveTests(unittest.TestCase):
    def assert_valid(self, model):
        try:
            validate_model3d(model)
        except ValueError as exc:
            self.fail(f"Valid exact teaching geometry was rejected: {exc}")

    def test_single_point_keeps_its_zero_extent_and_exact_coordinates(self):
        model = primitive_model_fixture()
        model.update(bounds=[3, 4, 5, 3, 4, 5], points=[{"id": "A", "at": [3, 4, 5], "role": "object"}], lines=[], faces=[])
        before = copy.deepcopy(model)
        self.assert_valid(model)
        self.assertEqual(before, model, "Validation must not introduce marker spheres or fake thickness")

    def test_axis_line_and_planar_polygon_accept_zero_axis_spans(self):
        line = primitive_model_fixture()
        line.update(bounds=[0, 0, 0, 20, 0, 0], points=[], lines=[{"id": "AB", "points": [[0, 0, 0], [20, 0, 0]], "role": "object"}], faces=[])
        self.assert_valid(line)
        plane = primitive_model_fixture()
        plane.update(bounds=[0, 0, 0, 20, 10, 0], points=[], lines=[])
        self.assert_valid(plane)

    def test_malformed_geometry_is_rejected_before_file_write(self):
        changes = [
            lambda m: m["points"][0].update(at=[float("nan"), 0, 0]),
            lambda m: m["points"][0].update(at=[21, 0, 0]),
            lambda m: m["points"][0].update(at=[True, 0, 0]),
            lambda m: m["points"][0].update(role="secret"),
            lambda m: m["lines"][0].update(id="A"),
            lambda m: m["lines"][0].update(points=[[1, 2, 3], [1, 2, 3]]),
            lambda m: m["faces"][0].update(points=[[0, 0, 0], [10, 0, 0], [20, 0, 0]]),
            lambda m: m["faces"][0].update(points=[[0, 0, 0], [20, 0, 0], [20, 10, 1], [0, 10, 0]]),
            lambda m: m["faces"][0].update(points=[[0, 0, 0], [20, 0, 0], [10, 3, 0], [20, 10, 0], [0, 10, 0]]),
            lambda m: m["faces"][0].update(points=[[0, 0, 0], [20, 10, 0], [20, 0, 0], [0, 10, 0]]),
            lambda m: m["faces"][0].update(opacity=2),
            lambda m: m.update(bounds=[0, 0, 0, -1, 10, 10]),
            lambda m: m.update(points=[], lines=[], faces=[]),
            lambda m: m.update(step_attachment={"verification_status": "passed"}),
        ]
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "invalid.html"
            for change in changes:
                model = primitive_model_fixture()
                change(model)
                lesson = lesson_fixture()
                lesson["model3d"] = model
                with self.subTest(change=change), self.assertRaises(ValueError):
                    write_lesson(lesson, target)
                self.assertFalse(target.exists())

    def test_export_preserves_exact_geometry_and_only_public_fields(self):
        lesson = primitive_lesson_fixture()
        lesson["model3d"]["private_note"] = "PRIVATE_PRIMITIVE_NOTE"
        lesson["model3d"]["points"][0]["private_note"] = "PRIVATE_POINT_NOTE"
        before = copy.deepcopy(lesson)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "primitives.html"
            try:
                write_lesson(lesson, target)
            except ValueError as exc:
                self.fail(f"Primitives lesson should export with the existing player: {exc}")
            raw = target.read_text()
            payload = json.loads(re.search(r'id="lesson-data">(.*?)</script>', raw, re.S)[1])
        self.assertEqual(before, lesson)
        model = payload["model3d"]
        self.assertEqual([0, 0, 0], model["points"][0]["at"])
        self.assertEqual([0, 0, 0, 20, 10, 10], model["bounds"])
        self.assertEqual("height-stroke", model["lines"][1]["action_id"])
        self.assertNotIn("PRIVATE_PRIMITIVE_NOTE", raw)
        self.assertNotIn("PRIVATE_POINT_NOTE", raw)
        self.assertNotIn("positions", model)
        self.assertNotIn("step_attachment", model)
        self.assertNotIn("__CAD_VIEWER_JS__", raw)

    def test_binding_requires_an_existing_timeline_action(self):
        lesson = primitive_lesson_fixture()
        lesson["model3d"]["lines"][1]["action_id"] = "missing-action"
        with self.assertRaisesRegex(ValueError, "action"):
            validate_lesson(lesson)

    def test_restricted_exports_remove_3d_helpers_and_action_references(self):
        with tempfile.TemporaryDirectory() as directory:
            for mode in ("full", "answer", "construction", "exercise"):
                target = Path(directory) / f"{mode}.html"
                try:
                    write_lesson(primitive_lesson_fixture(), target, mode)
                except ValueError as exc:
                    self.fail(f"Mode {mode} should export a primitives lesson: {exc}")
                raw = target.read_text()
                payload = json.loads(re.search(r'id="lesson-data">(.*?)</script>', raw, re.S)[1])
                if mode in ("construction", "exercise"):
                    self.assertNotIn("model3d", payload)
                    self.assertNotIn("const CADMath", raw)
                elif mode == "answer":
                    primitives = sum((payload["model3d"][key] for key in ("points", "lines", "faces")), [])
                    self.assertEqual({"A", "AB"}, {item["id"] for item in primitives})
                    self.assertTrue(all(item["role"] == "object" for item in primitives))

    def test_solid_overlay_full_mode_keeps_exact_mesh_and_answer_removes_helpers(self):
        lesson = solid_overlay_lesson_fixture()
        before = copy.deepcopy(lesson)
        with tempfile.TemporaryDirectory() as directory:
            for mode in ("full", "answer", "construction", "exercise"):
                target = Path(directory) / f"{mode}.html"
                write_lesson(lesson, target, mode)
                raw = target.read_text()
                payload = json.loads(re.search(r'id="lesson-data">(.*?)</script>', raw, re.S)[1])
                if mode == "full":
                    self.assertIn("teaching_primitives", payload["model3d"], "Full solid lessons must carry their teaching overlay")
                    self.assertEqual("height-stroke", payload["model3d"]["teaching_primitives"]["lines"][0]["action_id"])
                else:
                    self.assertNotIn("teaching_primitives", payload.get("model3d", {}))
                    self.assertNotIn('"surface-ray"', raw)
                if mode in ("full", "answer"):
                    self.assertEqual(before["model3d"]["positions"], payload["model3d"]["positions"])
                    self.assertEqual(before["model3d"]["bounds"], payload["model3d"]["bounds"])
        self.assertEqual(before, lesson)

    def test_solid_overlay_rejects_nonplanar_faces_and_malformed_geometry(self):
        changes = [
            lambda h: h.update(faces=[dict(id='bad-face',role='construction',
                                           points=[[0,0,0],[20,0,0],[20,10,1],[0,10,0]])]),
            lambda h: h["points"][0].update(at=[float("nan"), 0, 0]),
            lambda h: h["lines"][0].update(points=[[0, 0, 0], [0, 0, 0]]),
        ]
        for change in changes:
            lesson = solid_overlay_lesson_fixture()
            change(lesson["model3d"]["teaching_primitives"])
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_lesson(lesson)

    def test_solid_overlay_action_references_are_validated(self):
        lesson = solid_overlay_lesson_fixture()
        lesson["model3d"]["teaching_primitives"]["lines"][0]["action_id"] = "missing-surface-action"
        with self.assertRaisesRegex(ValueError, "action"):
            validate_lesson(lesson)


if __name__ == "__main__":
    unittest.main()
