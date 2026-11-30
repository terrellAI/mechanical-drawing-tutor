"""Real geometry, source dependencies and pen order for the ear example."""

from collections import Counter
import importlib
import json
import math
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from render_scene import render, validate


class InteractiveExampleTests(unittest.TestCase):
    _built = None

    def lesson(self):
        if type(self)._built is None:
            type(self)._built = importlib.import_module("example_interactive_lesson").build_lesson()
        return type(self)._built

    def elements(self):
        return {e["id"]: e for e in self.lesson()["scene"]["elements"]}

    def actions(self):
        lesson = self.lesson()
        self.assertTrue("timeline" in lesson, "A sequence of actual pen actions is required, not stage jumps.")
        return lesson["timeline"]["actions"]

    def assertPointClose(self, actual, expected, places=6):
        self.assertEqual(len(actual), 2)
        for value, want in zip(actual, expected):
            self.assertAlmostEqual(value, want, places=places)

    def test_starts_with_known_views_and_iso_but_an_empty_target_view(self):
        lesson = self.lesson()
        validate(lesson["scene"])
        json.dumps(lesson, ensure_ascii=False, allow_nan=False)
        self.assertEqual(lesson["initial_stage"], 0)
        self.assertEqual((lesson["scene"]["width"], lesson["scene"]["height"]), (1720, 1100))
        self.assertEqual([step["stage"] for step in lesson["steps"]], list(range(7)))
        self.assertFalse(any("focus" in step for step in lesson["steps"]))
        initial = [e for e in lesson["scene"]["elements"] if e["stage"] == 0]
        self.assertEqual({e["view"] for e in initial}, {"front", "top", "left", "iso"})
        self.assertTrue(all(e["layer"] == "given" for e in initial if e["view"] in {"front", "top"}))
        self.assertTrue(all(e["layer"] == "solution" for e in initial if e["view"] == "iso"))
        self.assertTrue(all(e["type"] == "text" and e["layer"] == "note" for e in initial if e["view"] == "left"))

    def test_every_future_element_has_one_action_and_only_existing_sources_are_highlighted(self):
        elements, actions = self.elements(), self.actions()
        self.assertEqual(self.lesson()["timeline"]["version"], 1)
        self.assertEqual([a["stage"] for a in actions], sorted(a["stage"] for a in actions))
        self.assertEqual(len({a["id"] for a in actions}), len(actions))
        targets = Counter(target for a in actions for target in a["targets"])
        self.assertEqual(set(targets), {key for key, e in elements.items() if e["stage"] > 0})
        self.assertTrue(all(count == 1 for count in targets.values()))
        available = {key for key, e in elements.items() if e["stage"] == 0}
        for action in actions:
            self.assertTrue(action["sources"], action["id"])
            self.assertTrue(set(action["sources"]) <= available, action["id"])
            for source in action["sources"]:
                self.assertTrue(elements[source]["stage"] == 0 or elements[source]["type"] == "point",
                                f"{action['id']} highlights a non-point teaching result")
            for target in action["targets"]:
                self.assertEqual(elements[target]["stage"], action["stage"])
            if action["kind"] == "draw":
                self.assertEqual(len(action["targets"]), 1)
                self.assertIn(elements[action["targets"][0]]["type"], {"polyline", "circle"})
                self.assertTrue(1000 <= action["duration_ms"] <= 4000)
            elif action["kind"] == "mark":
                self.assertTrue(action["targets"])
                self.assertTrue(all(elements[t]["type"] in {"point", "text"} for t in action["targets"]))
            else:
                self.assertEqual(action["kind"], "observe")
                self.assertFalse(action["targets"])
            self.assertTrue(400 <= action["hold_ms"] <= 800)
            if any(elements[t]["layer"] == "solution" for t in action["targets"]):
                self.assertEqual(action["disclosure"], "solution")
            available.update(action["targets"])

    def test_miter_origin_is_constructed_from_a_chosen_paper_reference_and_known_rear_edge(self):
        elements, actions = self.elements(), self.actions()
        by_id = {a["id"]: a for a in actions}
        required = ["mark-left-placement", "draw-left-placement-reference", "extend-top-rear-reference", "mark-miter-origin"]
        self.assertTrue(all(key in by_id for key in required), "The miter origin needs an explicit paper-placement construction.")
        positions = {a["id"]: i for i, a in enumerate(actions)}
        self.assertEqual([positions[key] for key in required], sorted(positions[key] for key in required))
        placement = elements["point-left-placement"]["at"]
        vertical = elements["construction-left-placement-reference"]["points"]
        horizontal = elements["construction-top-rear-reference"]["points"]
        origin = elements["point-miter-origin"]["at"]
        self.assertPointClose(vertical[0], placement)
        self.assertTrue(all(abs(point[0]-origin[0]) < 1e-7 for point in vertical))
        self.assertLess(min(point[1] for point in vertical), origin[1])
        self.assertGreater(max(point[1] for point in vertical), origin[1])
        self.assertPointClose(horizontal[0], (622, 650))
        self.assertPointClose(horizontal[-1], origin)
        self.assertIn("point-left-placement", by_id["mark-miter-origin"]["sources"])

    def test_known_intersections_highlight_real_boundaries_as_well_as_axes(self):
        elements = self.elements()
        actions = {a["id"]: a for a in self.actions()}
        for action_id, center, radius in (
            ("mark-upper-hole-rear-front-source", (350, 246), 85),
            ("mark-lower-hole-rear-front-source", (350, 246), 85),
            ("mark-ear-rear-crown-front-source", (350, 246), 136),
            ("hole-1-top-mark", (350, 713.75), 42.5),
            ("hole-5-top-mark", (350, 713.75), 42.5),
        ):
            sources = [elements[key] for key in actions[action_id]["sources"]]
            self.assertTrue(any(e.get("line_type") == "visible" and e["type"] == "polyline"
                                and all(abs(math.dist(point, center)-radius) < .01 for point in e["points"])
                                for e in sources), action_id)
            self.assertTrue(any(e.get("line_type") == "center" for e in sources), action_id)
        for action_id, height in (("mark-ear-front-base-top-source", 777.5),
                                  ("mark-front-low-front-source", 382.0)):
            sources = [elements[key] for key in actions[action_id]["sources"]]
            self.assertTrue(any(e.get("line_type") == "visible" and e["type"] == "polyline"
                                and all(abs(y-height) < 1e-5 for _, y in e["points"])
                                and min(x for x, _ in e["points"]) < 350 < max(x for x, _ in e["points"])
                                for e in sources), action_id)

    def test_small_hole_walls_are_drawn_down_from_outer_to_inner_points(self):
        elements = self.elements()
        actions = {a["id"]: a for a in self.actions()}
        for edge, sample in (("rear", "1"), ("front", "5")):
            action = actions["draw-left-small-hole-"+edge]
            points = elements[action["targets"][0]]["points"]
            self.assertPointClose(points[0], elements[f"point-hole-{sample}-left-outer"]["at"])
            self.assertPointClose(points[-1], elements[f"point-hole-{sample}-left-inner"]["at"])
            self.assertLess(points[0][1], points[-1][1])

    def test_m_and_n_have_real_separate_horizontal_and_vertical_transfers(self):
        elements = self.elements()
        positions = {a["id"]: i for i, a in enumerate(self.actions())}
        for name, top_x, top_y, side_x in (
            ("M", 554.0, 829.9110891523922, 1079.9110891523922),
            ("N", 486.0, 885.5589098293674, 1135.5589098293674),
        ):
            horizontal = elements[f"construction-depth-{name}-horizontal"]["points"]
            vertical = elements[f"construction-depth-{name}-vertical"]["points"]
            self.assertPointClose(horizontal[0], (top_x, top_y))
            self.assertPointClose(horizontal[-1], (side_x, top_y))
            self.assertPointClose(vertical[0], (side_x, top_y))
            self.assertPointClose(vertical[-1], (side_x, 305.5))
            self.assertAlmostEqual(horizontal[-1][1]-horizontal[-1][0], -250)
            x, d = (top_x-350)/1.7, (top_y-650)/1.7
            self.assertAlmostEqual(x*x+d*d, 160*160)
            self.assertLess(positions[f"depth-{name}-horizontal"], positions[f"mark-{name}-turn"])
            self.assertLess(positions[f"mark-{name}-turn"], positions[f"depth-{name}-vertical"])
            self.assertLess(positions[f"depth-{name}-vertical"], positions[f"mark-{name}-left"])

    def test_p_keeps_its_complete_known_point_to_target_route_in_pen_order(self):
        self.actions()
        elements = self.elements()
        expected = {
            "top": (392.5, 713.75), "turn": (963.75, 713.75),
            "front-outer": (392.5, 116.8111846946494),
            "front-inner": (392.5, 172.38784067832273),
            "left-outer": (963.75, 116.8111846946494),
            "left-inner": (963.75, 172.38784067832273),
        }
        for key, point in expected.items():
            self.assertPointClose(elements[f"point-hole-P-{key}"]["at"], point)
        for name, start, end in (
            ("x", "top", "front-outer"),
            ("outer", "front-outer", "left-outer"),
            ("inner", "front-inner", "left-inner"),
            ("depth-horizontal", "top", "turn"),
            ("depth-vertical", "turn", "left-outer"),
        ):
            path = elements[f"construction-hole-P-{name}"]["points"]
            self.assertPointClose(path[0], expected[start])
            self.assertPointClose(path[-1], expected[end])
        positions = {a["id"]: i for i, a in enumerate(self.actions())}
        ordered = ["hole-P-top-mark", "hole-P-x", "hole-P-front-mark", "hole-P-outer",
                   "hole-P-inner", "hole-P-depth-horizontal", "hole-P-turn-mark",
                   "hole-P-depth-vertical", "hole-P-left-mark"]
        self.assertEqual([positions[key] for key in ordered], sorted(positions[key] for key in ordered))

    def test_five_hole_samples_satisfy_both_cylinders_before_either_curve_is_drawn(self):
        elements, actions = self.elements(), self.actions()
        positions = {a["id"]: i for i, a in enumerate(actions)}
        for name, depth in (("1", 12.5), ("2", 25.0), ("P", 37.5), ("4", 50.0), ("5", 62.5)):
            top = elements[f"point-hole-{name}-top"]["at"]
            x, d = (top[0]-350)/1.7, (top[1]-650)/1.7
            self.assertAlmostEqual(d, depth)
            self.assertAlmostEqual(x*x+(d-37.5)**2, 25*25, places=6)
            for boundary, radius in (("outer", 80), ("inner", 50)):
                point = elements[f"point-hole-{name}-left-{boundary}"]["at"]
                self.assertAlmostEqual((point[0]-900)/1.7, depth)
                z = (450-point[1])/1.7
                self.assertAlmostEqual(x*x+(z-120)**2, radius*radius, places=6)
                self.assertLess(positions[f"hole-{name}-left-mark"], positions[f"draw-left-{boundary}-curve"])
        for boundary in ("outer", "inner"):
            action = actions[positions[f"draw-left-{boundary}-curve"]]
            self.assertEqual(set(action["sources"]),
                             {f"point-hole-{name}-left-{boundary}" for name in ("1", "2", "P", "4", "5")})
            self.assertEqual(action["disclosure"], "solution")

    def test_every_left_answer_stroke_uses_already_located_endpoint_points(self):
        elements, actions = self.elements(), self.actions()
        left_draws = [a for a in actions if a["kind"] == "draw"
                      and elements[a["targets"][0]]["view"] == "left"
                      and elements[a["targets"][0]]["layer"] == "solution"]
        self.assertTrue(left_draws)
        self.assertEqual(left_draws[0]["id"], "draw-left-bottom")
        self.assertEqual(set(left_draws[0]["sources"]), {"point-left-rear-bottom", "point-left-front-bottom"})
        for action in left_draws:
            element = elements[action["targets"][0]]
            sources = [elements[key] for key in action["sources"] if elements[key]["type"] == "point"]
            self.assertGreaterEqual(len(sources), 2, action["id"])
            if element["line_type"] == "center":
                continue
            for endpoint in (element["points"][0], element["points"][-1]):
                self.assertTrue(any(math.dist(endpoint, point["at"]) < 1e-4 for point in sources), action["id"])

    def test_iso_is_clear_of_projection_routes_and_main_edges_keep_visible_priority(self):
        elements = self.lesson()["scene"]["elements"]
        iso = [e for e in elements if e["view"] == "iso" and e["type"] == "polyline"]
        self.assertTrue(iso)
        for element in iso:
            self.assertEqual((element["layer"], element["stage"], element["line_type"]), ("solution", 0, "visible"))
            self.assertTrue(all(1220 <= x <= 1670 and 595 <= y <= 1045 for x, y in element["points"]))
        for element in elements:
            if element["layer"] in {"construction", "transfer"}:
                self.assertTrue(all(point[0] < 1220 for point in element.get("points", [element.get("at")])))
        hidden = [i for i, e in enumerate(elements) if e.get("line_type") == "hidden"]
        visible = [i for i, e in enumerate(elements) if e["type"] == "polyline"
                   and e["layer"] in {"given", "solution"} and e.get("line_type") == "visible"]
        self.assertLess(max(hidden), min(visible))
        self.assertLess(max(elements[i]["width"] for i in hidden), min(elements[i]["width"] for i in visible))
        curves = [e for e in elements if e["view"] == "left" and e["layer"] == "solution"
                  and e["type"] == "polyline" and len(e["points"]) > 2]
        self.assertEqual(len(curves), 2)

    def test_real_svg_filters_leave_no_answer_or_auxiliary_labels_in_excluded_modes(self):
        scene = self.lesson()["scene"]
        with tempfile.TemporaryDirectory() as temp:
            def ids(mode, stage):
                path = render(scene, Path(temp)/f"{mode}-{stage}", mode=mode, stage=stage, formats=("svg",))[0]
                return {e.get("id", "") for e in ET.parse(path).getroot().iter()}

            initial = ids("full", 0)
            self.assertFalse(any(e["id"] in initial for e in scene["elements"] if e["stage"] > 0))
            for mode in ("construction", "exercise"):
                actual = ids(mode, 6)
                self.assertFalse(any(e["id"] in actual for e in scene["elements"] if e["layer"] == "solution"))
            answer = ids("answer", 6)
            self.assertFalse(any(e["id"] in answer for e in scene["elements"] if e["layer"] in {"construction", "transfer"}))


if __name__ == "__main__":
    unittest.main()
