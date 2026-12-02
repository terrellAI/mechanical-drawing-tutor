"""Independent source/export regressions for the actual teaching sequence.

These tests distinguish a correct final number from a correct construction:
partial givens, forward-only known points, new-view answers before inverse
transfer, real spatial rays, and reviewable per-generation results.
"""

import copy
import math
import unittest

from interactive_lesson import _prepare_lesson, validate_lesson
from projection_plane_change import PlaneFrame, ProjectionSystem
from projection_textbook_cases import _spec, build_textbook_lesson
from projection_textbook_ch3_transform import build_transform_case, transform_cases
from test_interactive_lesson import lesson_fixture


def sub(a, b):
    return [x - y for x, y in zip(a, b)]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]


def rotated(point, motion, angle):
    d, axis = sub(point, motion["origin"]), motion["axis"]
    perpendicular, station = cross(axis, d), dot(axis, d)
    return [o + x*math.cos(angle) + y*math.sin(angle) + a*station*(1-math.cos(angle))
            for o, x, y, a in zip(motion["origin"], d, perpendicular, axis)]


def solid_plane_change_fixture():
    """Viewer-contract triangle mesh plus the real textbook change sequence.

    No STEP validity is claimed by this small renderer fixture. Integration
    tests exercise real BRep meshes separately; these arrays must stay exact.
    """
    case = build_transform_case("ch3_fig_3_52")
    lesson = build_textbook_lesson(_spec(case))[0]
    teaching = lesson["model3d"]
    lesson["model3d"] = {
        "version": 1, "unit": "mm", "source_mode": "dimensioned",
        "bounds": [-60, -50, 0, 0, 0, 60],
        "positions": [-60, -50, 0, 0, -50, 0, 0, 0, 60],
        "normals": [0, 0, 1, 0, 0, 1, 0, 0, 1],
        "edge_positions": [-60, -50, 0, 0, -50, 0],
        "triangle_count": 1, "edge_segment_count": 1,
        "teaching_primitives": teaching,
    }
    return lesson


def lifecycle_fixture():
    lesson = lesson_fixture()
    lesson["scene"]["elements"][0]["hide_after_action_id"] = "result-stroke"
    lesson["timeline"]["actions"][4]["sources"].append("front-edge")
    return lesson


class TextbookProcessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {c["id"]: c for c in transform_cases() if c["plane_changes"]}
        cls.lessons = {key: build_textbook_lesson(_spec(case))[0] for key, case in cls.cases.items()}

    def assertVector(self, actual, expected):
        self.assertEqual(len(actual), len(expected))
        for a, b in zip(actual, expected):
            self.assertAlmostEqual(a, b, places=7)

    def test_partial_front_given_has_known_segment_but_no_complete_initial_b(self):
        lesson = self.lessons["ch3_ex_15"]
        scene = {e["id"]: e for e in lesson["scene"]["elements"]}
        a, b = scene["initial-V-A"]["at"], scene["initial-V-B"]["at"]
        self.assertTrue(any(e["type"] == "polyline" and e["view"] == "V" and e["layer"] == "given"
                            and e["points"] in ([a, b], [b, a]) for e in scene.values()),
                        "a'b' is a given segment even though B has no known depth")
        self.assertNotIn("initial-H-B", scene)
        for primitive in lesson["model3d"]["points"]:
            if primitive.get("label") == "B":
                self.assertIn("action_id", primitive, "Complete spatial B must not be an initial given")

    def test_unknown_answers_never_enter_forward_projection_bindings(self):
        for number in (15, 17, 18, 20):
            key = f"ch3_ex_{number}"
            case, lesson = self.cases[key], self.lessons[key]
            answers = set(case["result_points"])
            for change in lesson["teaching_metadata"]["plane_changes"]:
                self.assertFalse(answers & set(change["scene_bindings"]["points"]), key)
            actions = lesson["timeline"]["actions"]
            order = {action["id"]: index for index, action in enumerate(actions)}
            new_marks = [order[p["action_id"]] for p in lesson["model3d"]["points"]
                         if p["id"].startswith("paper-") and p.get("is_result")]
            self.assertTrue(new_marks)
            old_world_answers = [p for p in lesson["model3d"]["points"] if p.get("label") in answers]
            for primitive in old_world_answers:
                self.assertGreater(order[primitive["action_id"]], min(new_marks), primitive)

    def test_all_unfolded_scene_points_use_one_affine_chart_not_old_view_projection(self):
        checked = 0
        for key, lesson in self.lessons.items():
            metadata = lesson["teaching_metadata"]
            scale, origin = metadata["page_scale"], metadata["page_origin"]
            scene = {e["id"]: e for e in lesson["scene"]["elements"]}
            for item in metadata["plane_changes"]:
                change = item["transformation"]
                for name, bindings in item["scene_bindings"]["points"].items():
                    for scene_key, data_key in (("new", "new_2d"), ("retained", "retained_2d"),
                                                ("replaced", "replaced_2d"), ("foot", "new_axis_foot_2d")):
                        with self.subTest(case=key, point=name, field=data_key):
                            expected = [origin[i] + scale*change["points"][name][data_key][i] for i in range(2)]
                            self.assertVector(scene[bindings[scene_key]]["at"], expected)
                    checked += 1
        self.assertGreater(checked, 50)
        lesson = self.lessons["ch3_fig_3_52"]
        line = next(e for e in lesson["scene"]["elements"] if e["id"] == "pc1-result-edge-0")
        self.assertAlmostEqual(math.dist(*line["points"]) / lesson["teaching_metadata"]["page_scale"], 52)

    def test_new_faces_erect_about_actual_axes_and_do_not_move_world_objects(self):
        for key, lesson in self.lessons.items():
            case = self.cases[key]
            primitives = {p["id"]: p for kind in ("points", "lines", "faces") for p in lesson["model3d"][kind]}
            for name in case["given_points"]:
                primitive = primitives["object-" + name]
                self.assertVector(primitive["at"], case["points"][name])
                self.assertNotIn("motion", primitive)
            for index, record in enumerate(case["plane_changes"], 1):
                new = PlaneFrame.from_dict(record["system"]["planes"][record["new_name"]])
                retained = PlaneFrame.from_dict(record["system"]["planes"][record["retained_name"]])
                face = primitives["plane-" + record["new_name"]]
                motion = face["motion"]
                self.assertVector(motion["origin"], record["new_axis"]["point_3d"])
                self.assertVector(motion["axis"], record["new_axis"]["direction_3d"])
                self.assertAlmostEqual(abs(motion["start_angle"]), math.pi/2)
                self.assertEqual(face["action_id"], lesson["model3d"]["projection_stages"][index]["start_action_id"])
                for vertex in face["points"]:
                    self.assertAlmostEqual(new.signed_distance(vertex), 0)
                    self.assertAlmostEqual(retained.signed_distance(rotated(vertex, motion, motion["start_angle"])), 0)
                for coordinate in (new.u, new.v):
                    bounds = sorted(dot(sub(vertex, new.origin), coordinate) for vertex in face["points"])
                    for point in record["points"].values():
                        position = dot(sub(point["new_axis_foot_3d"], new.origin), coordinate)
                        self.assertGreaterEqual(position, bounds[0] - 1e-8)
                        self.assertLessEqual(position, bounds[-1] + 1e-8)

    def test_rejected_candidates_are_helpers_and_never_survive_answer_export(self):
        for number, rejected_name in ((17, "C_other"), (20, "D_outside")):
            lesson = self.lessons[f"ch3_ex_{number}"]
            case = self.cases[f"ch3_ex_{number}"]
            paper_id = "paper-" + next(item["id"] for item in case["paper_constructions"]
                                      if item.get("point_name") == rejected_name)
            scene = {e["id"]: e for e in lesson["scene"]["elements"]}
            self.assertEqual(scene[paper_id]["layer"], "construction")
            self.assertEqual(scene[paper_id + "-label"]["layer"], "construction")
            primitive = next(p for p in lesson["model3d"]["points"] if p["id"] == paper_id + "-3d")
            self.assertEqual(primitive["role"], "construction")
            self.assertFalse(primitive.get("is_result", False))
            answer = _prepare_lesson(lesson, "answer")
            self.assertFalse(any(e["id"].startswith(paper_id) for e in answer["scene"]["elements"]))
            self.assertFalse(any(p["id"] == paper_id + "-3d" for p in answer["model3d"]["points"]))

    def test_review_buttons_end_after_new_answer_marks_but_before_inverse_transfer(self):
        for number in (15, 17, 18, 20):
            key = f"ch3_ex_{number}"
            case, lesson = self.cases[key], self.lessons[key]
            order = {action["id"]: i for i, action in enumerate(lesson["timeline"]["actions"])}
            for stage_index, stage in enumerate(lesson["model3d"]["projection_stages"]):
                if not stage_index:
                    continue
                end = order[stage["end_action_id"]]
                for item in case["paper_constructions"]:
                    if item["generation"] != stage_index:
                        continue
                    action = "paper-" + item["id"] + "-mark" if item["kind"] == "point" else "draw-paper-" + item["id"]
                    self.assertGreaterEqual(end, order[action], (key, item["id"]))
                for event in lesson["model3d"]["projection_events"]:
                    if event["action_id"].startswith("draw-inverse-"):
                        self.assertLess(end, order[event["action_id"]], key)

    def test_inverse_events_restore_prior_generations_and_serialization_preserves_them(self):
        for number in (15, 17, 18, 20):
            key = f"ch3_ex_{number}"
            case, lesson = self.cases[key], self.lessons[key]
            model = lesson["model3d"]
            order = {action["id"]: i for i, action in enumerate(lesson["timeline"]["actions"])}
            events = model["projection_events"]
            self.assertEqual([order[event["action_id"]] for event in events],
                             sorted(order[event["action_id"]] for event in events))
            self.assertEqual(events[-1]["stage_index"], 0, key)
            for event in case["construction_sequence"]:
                if event["kind"] != "inverse_change":
                    continue
                index = event["inverse_index"]
                inverse = case["inverse_transforms"][index]
                actual = {e["action_id"]: e["stage_index"] for e in events}
                self.assertEqual(actual[f"draw-inverse-{index}-new_to_retained"], inverse["from_generation"])
                self.assertEqual(actual[f"draw-inverse-{index}-retained_to_previous"], inverse["to_generation"])
            exported = _prepare_lesson(lesson, "full")
            self.assertEqual(exported["model3d"]["projection_events"], events)
            self.assertEqual(exported["model3d"]["projection_stages"], model["projection_stages"])

    def test_inverse_3d_uses_real_spatial_rays_and_scopes_helpers_to_current_generation(self):
        paths = {
            "new_to_retained": ("new_projection_3d", "point_3d", "retained_projection_3d"),
            "new_axis_distance": ("new_axis_foot_3d", "new_projection_3d"),
            "retained_to_previous": ("retained_projection_3d", "point_3d", "previous_projection_3d"),
            "old_axis_distance": ("old_axis_foot_3d", "previous_projection_3d"),
        }
        for number in (15, 17, 18, 20):
            key = f"ch3_ex_{number}"
            case, lesson = self.cases[key], self.lessons[key]
            lines = {line["id"]: line for line in lesson["model3d"]["lines"]}
            self.assertNotIn("paper-b-front-projector-3d", lines, "A cross-chart paper path is not one physical-plane line")
            for event in case["construction_sequence"]:
                if event["kind"] != "inverse_change":
                    continue
                index = event["inverse_index"]
                inverse = case["inverse_transforms"][index]
                for path_name, real_names in paths.items():
                    identifier = f"inverse-{index}-{path_name}-3d"
                    expected = [inverse["spatial_points"][name] for name in real_names]
                    if sum(math.dist(a, b) for a, b in zip(expected, expected[1:])) <= 1e-9:
                        continue
                    actual = lines[identifier]
                    for a, b in zip(actual["points"], expected):
                        self.assertVector(a, b)
                    self.assertEqual(actual["action_id"], f"draw-inverse-{index}-{path_name}")
                    generation = inverse["from_generation"] if path_name.startswith("new_") else inverse["to_generation"]
                    self.assertEqual(actual.get("projection_stage"), generation,
                                     "Old-system helpers must not remain as unexplained lines after a later inverse stage")

    def test_solid_overlay_accepts_faces_motion_and_stage_metadata_without_mesh_mutation(self):
        lesson = solid_plane_change_fixture()
        before = copy.deepcopy(lesson)
        validate_lesson(lesson)
        exported = _prepare_lesson(lesson, "full")
        for name in ("positions", "normals", "edge_positions", "bounds", "triangle_count", "edge_segment_count"):
            self.assertEqual(exported["model3d"][name], before["model3d"][name])
        expected = before["model3d"]["teaching_primitives"]
        overlay = exported["model3d"]["teaching_primitives"]
        self.assertEqual(overlay["faces"], expected["faces"])
        self.assertEqual(overlay["projection_stages"], expected["projection_stages"])
        self.assertEqual(overlay["projection_events"], expected["projection_events"])
        self.assertTrue(any("motion" in face for face in overlay["faces"]))
        self.assertEqual(lesson, before)

    def test_face_only_solid_overlay_survives_full_export(self):
        lesson = solid_plane_change_fixture()
        lesson["model3d"]["teaching_primitives"].update(points=[], lines=[])
        validate_lesson(lesson)
        exported = _prepare_lesson(lesson, "full")
        self.assertTrue(exported["model3d"]["teaching_primitives"]["faces"])

    def test_hide_after_action_is_validated_and_filtered_with_its_timeline_dependency(self):
        lesson = lifecycle_fixture()
        validate_lesson(lesson)
        for mode in ("full", "answer"):
            exported = _prepare_lesson(lesson, mode)
            edge = next(e for e in exported["scene"]["elements"] if e["id"] == "front-edge")
            self.assertEqual(edge.get("hide_after_action_id"), "result-stroke")
        for mode in ("construction", "exercise"):
            exported = _prepare_lesson(lesson, mode)
            edge = next(e for e in exported["scene"]["elements"] if e["id"] == "front-edge")
            self.assertNotIn("hide_after_action_id", edge)
        for invalid in ("missing-action", "", 1, "result stroke"):
            malformed = lifecycle_fixture()
            malformed["scene"]["elements"][0]["hide_after_action_id"] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate_lesson(malformed)


if __name__ == "__main__":
    unittest.main()
