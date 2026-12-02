#!/usr/bin/env python3
"""Behavioral checks for the offline lesson exporter; browser checks are separate."""
import copy
from html.parser import HTMLParser
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))


def lesson_fixture():
    return {
        "version": 1, "title": "补全左视图", "subtitle": "用投影辅助线对应同一点。",
        "scene": {
            "version": 1, "title": "INTERNAL_SCENE_TITLE", "width": 900, "height": 700,
            "metadata": {"answer": "PRIVATE_SCENE_METADATA"},
            "elements": [
                {"id": "front-edge", "type": "polyline", "layer": "given", "view": "front", "stage": 0, "points": [[20, 80], [200, 80]], "metadata": "PRIVATE_ELEMENT_METADATA"},
                {"id": "object-hidden", "type": "polyline", "layer": "given", "view": "front", "stage": 0, "points": [[20, 90], [200, 90]], "line_type": "hidden"},
                {"id": "axis", "type": "polyline", "layer": "center", "view": "front", "points": [[100, 20], [100, 150]], "line_type": "center"},
                {"id": "top-edge", "type": "polyline", "layer": "given", "view": "top", "points": [[20, 400], [200, 400]]},
                {"id": "AUX_PROJECTOR", "type": "polyline", "layer": "construction", "view": "guide", "stage": 1, "points": [[200, 80], [650, 80]]},
                {"id": "AUX_TRANSFER", "type": "polyline", "layer": "transfer", "view": "guide", "stage": 1, "points": [[300, 300], [500, 500]]},
                {"id": "AUX_POINT", "type": "point", "layer": "construction", "view": "guide", "stage": 1, "at": [500, 500]},
                {"id": "AUX_LABEL", "type": "text", "layer": "construction", "view": "guide", "stage": 1, "at": [510, 500], "text": "PRIVATE_AUX_LABEL"},
                {"id": "SOLUTION_EDGE", "type": "polyline", "layer": "solution", "view": "left", "stage": 2, "points": [[450, 80], [650, 80]], "line_type": "hidden"},
                {"id": "SOLUTION_LABEL", "type": "text", "layer": "solution", "view": "left", "stage": 2, "at": [450, 65], "text": "PRIVATE_SOLUTION_TEXT"},
                {"id": "ISO_ANSWER", "type": "polyline", "layer": "solution", "view": "iso", "stage": 0, "points": [[700, 500], [850, 600]]},
                {"id": "iso-caption", "type": "text", "layer": "note", "view": "iso", "at": [700, 480], "text": "PRIVATE_ISO_CAPTION"},
                {"id": "note", "type": "text", "layer": "note", "at": [20, 680], "text": "长度按同一比例。"},
            ],
        },
        "steps": [
            {"id": "given", "title": "已知条件", "description": "先找主视与俯视。", "stage": 0, "disclosure": "given", "focus": "front", "metadata": "PRIVATE_STEP_METADATA"},
            {"id": "aux", "title": "PRIVATE_AUX_STEP_TITLE", "description": "PRIVATE_AUX_DESCRIPTION", "stage": 1, "disclosure": "construction", "focus": "guide"},
            {"id": "result", "title": "PRIVATE_SOLUTION_STEP_TITLE", "description": "PRIVATE_SOLUTION_DESCRIPTION", "stage": 2, "disclosure": "solution", "focus": "left"},
        ],
        "views": {
            "front": {"label": "主视", "bounds": [0, 0, 250, 220]},
            "left": {"label": "左视", "bounds": [400, 0, 260, 220]},
            "top": {"label": "俯视", "bounds": [0, 340, 250, 260]},
            "iso": {"label": "PRIVATE_ISO_VIEW_LABEL", "bounds": [680, 450, 210, 230], "metadata": "PRIVATE_VIEW_METADATA"},
            "guide": {"label": "投影", "bounds": [0, 0, 670, 630]},
        },
        "timeline": {"version": 1, "metadata": "PRIVATE_TIMELINE_METADATA", "actions": [
            {"id": "height-stroke", "stage": 1, "kind": "draw", "targets": ["AUX_PROJECTOR"], "sources": ["front-edge"], "title": "PRIVATE_AUX_ACTION_TITLE", "description": "PRIVATE_AUX_ACTION_DESCRIPTION", "duration_ms": 1000, "hold_ms": 200, "disclosure": "construction", "metadata": "PRIVATE_ACTION_METADATA"},
            {"id": "turn-stroke", "stage": 1, "kind": "draw", "targets": ["AUX_TRANSFER"], "sources": ["AUX_PROJECTOR"], "title": "沿45°转向", "description": "传递同一点的深度。", "duration_ms": 800, "hold_ms": 200, "disclosure": "construction"},
            {"id": "aux-mark", "stage": 1, "kind": "mark", "targets": ["AUX_POINT", "AUX_LABEL"], "sources": ["AUX_TRANSFER"], "title": "标记交点", "description": "保留对应点号。", "duration_ms": 200, "hold_ms": 200, "disclosure": "construction"},
            {"id": "aux-observe", "stage": 1, "kind": "observe", "targets": [], "sources": ["AUX_POINT"], "title": "查看对应点", "description": "核对投影位置。", "duration_ms": 300, "hold_ms": 200, "disclosure": "construction"},
            {"id": "result-stroke", "stage": 2, "kind": "draw", "targets": ["SOLUTION_EDGE"], "sources": ["AUX_POINT"], "title": "PRIVATE_SOLUTION_ACTION_TITLE", "description": "PRIVATE_SOLUTION_ACTION_DESCRIPTION", "duration_ms": 1200, "hold_ms": 200, "disclosure": "solution"},
            {"id": "result-mark", "stage": 2, "kind": "mark", "targets": ["SOLUTION_LABEL"], "sources": ["SOLUTION_EDGE"], "title": "说明完成线", "description": "核对最后的线型。", "duration_ms": 200, "hold_ms": 200, "disclosure": "solution"},
        ]},
        "note": "可拖动、缩放并选择视图。",
        "metadata": {"answer": "PRIVATE_LESSON_METADATA"},
    }


class ParsedHTML(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.tags = []
        self.payload_text = ""
        self.in_payload = False
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if tag == "script" and attrs.get("id") == "lesson-data":
            self.in_payload = True

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_payload = False

    def handle_data(self, data):
        if self.in_payload:
            self.payload_text += data


class InteractiveLessonTests(unittest.TestCase):
    def test_complete_project_budget_blocks_export_before_creating_output(self):
        for index in range(3):
            with (Path(self.temp.name) / f"existing-{index}.bin").open("wb") as handle:
                handle.truncate(9_999_999)
        (Path(self.temp.name) / "three-bytes.txt").write_bytes(b"123")
        with self.assertRaisesRegex(ValueError, "超过30MB"):
            self.write_lesson(lesson_fixture(), self.out)
        self.assertFalse(self.out.exists())

    def test_actual_utf8_file_size_must_be_strictly_below_limit(self):
        lesson = lesson_fixture()
        lesson["title"] = "中文字节与换行\n严格限制"
        self.write_lesson(lesson, self.out)
        original = self.out.read_bytes()
        with patch("interactive_lesson.MAX_FILE_BYTES", len(original)):
            with self.assertRaisesRegex(ValueError, "达到或超过10,000,000"):
                self.write_lesson(lesson, self.out)
        self.assertEqual(self.out.read_bytes(), original, "An invalid export must leave the old file intact")
        with patch("interactive_lesson.MAX_FILE_BYTES", len(original) + 1):
            self.write_lesson(lesson, self.out)
        self.assertEqual(self.out.read_bytes(), original)

    def setUp(self):
        self.assertIsNotNone(importlib.util.find_spec("interactive_lesson"), "interactive_lesson.py has not been implemented")
        from interactive_lesson import write_lesson
        self.write_lesson = write_lesson
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name) / "lesson.html"

    def export(self, lesson=None, mode="full"):
        path = self.write_lesson(lesson or lesson_fixture(), self.out, mode=mode)
        self.assertEqual(str(self.out), str(path))
        text = self.out.read_text(encoding="utf-8")
        parsed = ParsedHTML(text)
        return text, json.loads(parsed.payload_text), parsed

    def test_default_waits_at_zero_with_auxiliary_lines_enabled(self):
        source, payload, parsed = self.export()
        self.assertEqual(0, payload["initial_stage"])
        self.assertTrue(payload["auxiliary_visible"])
        self.assertEqual(13, len(payload["scene"]["elements"]))
        self.assertEqual(6, len(payload["timeline"]["actions"]))
        toggle = next(attrs for _, attrs in parsed.tags if attrs.get("id") == "aux-toggle")
        self.assertIn("checked", toggle)
        # These default colors are part of the exported lesson's public style
        # contract: an author need not override every object edge to get black
        # engineering linework, while the two auxiliary layers stay distinct.
        defaults = dict(re.findall(
            r'\b(given|construction|transfer|solution|center):\s*\["(#[0-9a-fA-F]{6})"',
            source))
        self.assertEqual({
            "given": "#111111", "solution": "#111111", "center": "#111111",
            "construction": "#1489ad", "transfer": "#c47a16",
        }, defaults)
        self.assertIn('hidden: "6 4"', source)
        self.assertIn('center: "12 4 2 4"', source)

    def test_initial_stage_zero_keeps_full_mode_iso_answer_available(self):
        lesson = lesson_fixture()
        lesson["initial_stage"] = 0
        _, payload, _ = self.export(lesson)
        self.assertEqual(0, payload["initial_stage"])
        iso = next(e for e in payload["scene"]["elements"] if e["id"] == "ISO_ANSWER")
        self.assertEqual(0, iso["stage"])
        self.assertEqual("solution", iso["layer"])

    def test_modes_remove_geometry_steps_descriptions_and_empty_views_before_serializing(self):
        for mode in ("construction", "exercise", "answer"):
            with self.subTest(mode=mode):
                source, payload, _ = self.export(mode=mode)
                layers = {e["layer"] for e in payload["scene"]["elements"]}
                disclosures = {s["disclosure"] for s in payload["steps"]}
                if mode in ("construction", "exercise"):
                    for token in ("SOLUTION_EDGE", "PRIVATE_SOLUTION", "ISO_ANSWER", "PRIVATE_ISO"):
                        self.assertNotIn(token, source)
                    self.assertNotIn("solution", layers)
                    self.assertNotIn("solution", disclosures)
                    self.assertNotIn("left", payload["views"])
                    self.assertNotIn("iso", payload["views"])
                if mode in ("exercise", "answer"):
                    for token in ("AUX_PROJECTOR", "AUX_TRANSFER", "AUX_POINT", "AUX_LABEL", "PRIVATE_AUX"):
                        self.assertNotIn(token, source)
                    self.assertFalse(layers.intersection(("construction", "transfer")))
                    self.assertNotIn("construction", disclosures)
                    self.assertNotIn("guide", payload["views"])
                if mode == "exercise":
                    self.assertEqual({"given"}, disclosures)

    def test_only_public_consumed_fields_are_serialized(self):
        original = lesson_fixture()
        snapshot = copy.deepcopy(original)
        source, _, _ = self.export(original)
        for token in ("PRIVATE_SCENE_METADATA", "PRIVATE_ELEMENT_METADATA", "PRIVATE_STEP_METADATA", "PRIVATE_VIEW_METADATA", "PRIVATE_LESSON_METADATA", "PRIVATE_TIMELINE_METADATA", "PRIVATE_ACTION_METADATA", "INTERNAL_SCENE_TITLE"):
            self.assertNotIn(token, source)
        self.assertEqual(snapshot, original)

    def test_script_termination_and_html_are_safe_literal_text(self):
        lesson = lesson_fixture()
        attack = '</script><img src=x onerror=alert(1)> & \u2028\u2029'
        lesson["title"] = attack
        lesson["steps"][0]["description"] = attack
        lesson["scene"]["elements"][-1]["text"] = attack
        source, payload, parsed = self.export(lesson)
        self.assertEqual(attack, payload["title"])
        self.assertEqual(attack, payload["steps"][0]["description"])
        self.assertNotIn(attack, source)
        self.assertNotIn("<", parsed.payload_text)
        self.assertNotIn("&", parsed.payload_text)
        self.assertNotIn("\u2028", parsed.payload_text)
        self.assertFalse(any(tag == "img" for tag, _ in parsed.tags))
        self.assertNotIn(".innerHTML", source)

    def test_invalid_schema_is_rejected_before_any_file_is_written(self):
        changes = [
            lambda x: x.update(version=True), lambda x: x.update(title=3),
            lambda x: x.update(subtitle=None), lambda x: x.update(steps=[]),
            lambda x: x["steps"][1].update(id="given"),
            lambda x: x["steps"][1].update(disclosure="secret"),
            lambda x: x["steps"][1].update(stage=True),
            lambda x: x["steps"][1].update(stage=-1),
            lambda x: x["steps"][1].update(stage=3),
            lambda x: x["steps"][1].update(description=[]),
            lambda x: x["steps"][1].update(focus="missing"),
            lambda x: x["views"]["front"].update(bounds=[0, 0, 0, 20]),
            lambda x: x["views"]["front"].update(bounds=[0, float("nan"), 20, 20]),
            lambda x: x["views"]["front"].update(bounds=[0, 0, 10 ** 400, 20]),
            lambda x: x["views"]["front"].update(bounds=[0, 0, True, 20]),
            lambda x: x["scene"]["elements"][0].update(view="missing"),
            lambda x: x.update(initial_stage=True), lambda x: x.update(initial_stage=200),
            lambda x: x.update(note=[]),
        ]
        for i, change in enumerate(changes):
            with self.subTest(case=i):
                lesson = lesson_fixture()
                change(lesson)
                with self.assertRaises(ValueError):
                    self.write_lesson(lesson, self.out)
                self.assertFalse(self.out.exists())

    def test_invalid_filtered_scene_element_is_still_validated(self):
        lesson = lesson_fixture()
        lesson["scene"]["elements"][8]["points"][0][0] = float("inf")
        with self.assertRaises(ValueError):
            self.write_lesson(lesson, self.out, mode="exercise")
        self.assertFalse(self.out.exists())

    def test_output_is_offline_and_includes_accessible_mobile_controls(self):
        source, _, parsed = self.export()
        for tag, attrs in parsed.tags:
            self.assertFalse(tag == "script" and "src" in attrs)
            self.assertFalse(tag in ("link", "iframe", "img", "video", "audio"))
        for disallowed in ("fetch(", "XMLHttpRequest", "@import", "url(http", ".innerHTML"):
            self.assertNotIn(disallowed, source)
        self.assertIn("connect-src 'none'", source)
        self.assertIn("safe-area-inset-bottom", source)
        ids = {a.get("id"): a for _, a in parsed.tags if "id" in a}
        for identifier in ("drawing", "drawing-pen", "source-highlights", "aux-toggle", "step-select", "step-prev", "step-next", "play-pause", "speed-select", "timeline-progress", "zoom-in", "zoom-out", "fit-view", "from-start", "show-complete"):
            self.assertIn(identifier, ids)
        self.assertNotIn("view-tabs", ids)
        self.assertEqual("polite", ids["step-details"]["aria-live"])

    def test_answer_mode_keeps_answer_strokes_when_auxiliary_sources_are_removed(self):
        source, payload, _ = self.export(mode="answer")
        actions = {action["id"]: action for action in payload["timeline"]["actions"]}
        self.assertEqual({"result-stroke", "result-mark"}, set(actions))
        self.assertEqual([], actions["result-stroke"]["sources"])
        self.assertEqual(["SOLUTION_EDGE"], actions["result-stroke"]["targets"])
        self.assertEqual(["SOLUTION_EDGE"], actions["result-mark"]["sources"])
        self.assertNotIn("AUX_POINT", source)
        self.assertNotIn("PRIVATE_AUX_ACTION", source)

    def test_removed_disclosure_and_empty_observe_actions_do_not_survive_serialization(self):
        lesson = lesson_fixture()
        lesson["timeline"]["actions"].append({
            "id": "observe-filtered-source", "stage": 2, "kind": "observe", "targets": [],
            "sources": ["AUX_POINT"], "title": "EMPTY_OBSERVE_SECRET", "description": "EMPTY_OBSERVE_DESCRIPTION",
            "duration_ms": 300, "hold_ms": 100, "disclosure": "solution"})
        source, payload, _ = self.export(lesson, mode="answer")
        self.assertNotIn("EMPTY_OBSERVE", source)
        self.assertEqual(2, len(payload["timeline"]["actions"]))

    def test_stage_only_lessons_get_a_compatible_sequence_and_still_start_at_zero(self):
        lesson = lesson_fixture()
        lesson.pop("timeline")
        lesson["initial_stage"] = 2
        _, payload, _ = self.export(lesson)
        actions = payload["timeline"]["actions"]
        targets = [target for action in actions for target in action["targets"]]
        self.assertCountEqual([e["id"] for e in lesson["scene"]["elements"] if e.get("stage", 0) > 0], targets)
        self.assertEqual(0, payload["initial_stage"])

    def test_other_orthographic_names_preserve_input_geometry_and_known_roles(self):
        lesson = lesson_fixture()
        renamed = {"front": "right", "top": "bottom", "left": "rear"}
        labels = {"right": "右视图", "bottom": "仰视图", "rear": "后视图"}
        lesson["views"] = {renamed.get(key, key): value for key, value in lesson["views"].items()}
        for key, label in labels.items():
            lesson["views"][key]["label"] = label
        for element in lesson["scene"]["elements"]:
            if "view" in element:
                element["view"] = renamed.get(element["view"], element["view"])
        for step in lesson["steps"]:
            if "focus" in step:
                step["focus"] = renamed.get(step["focus"], step["focus"])
        try:
            _, full, _ = self.export(lesson)
        except ValueError as exc:
            self.fail(f"Valid orthographic view names were rejected: {exc}")
        self.assertEqual({"right", "bottom", "rear", "iso", "guide"}, set(full["views"]))
        known = next(e for e in full["scene"]["elements"] if e["id"] == "front-edge")
        answer = next(e for e in full["scene"]["elements"] if e["id"] == "SOLUTION_EDGE")
        self.assertEqual(("right", "given", [[20, 80], [200, 80]]),
                         (known["view"], known["layer"], known["points"]))
        self.assertEqual(("rear", "solution"), (answer["view"], answer["layer"]))
        _, exercise, _ = self.export(lesson, mode="exercise")
        self.assertEqual({"right", "bottom"}, set(exercise["views"]))
        self.assertFalse(any(e["view"] == "rear" for e in exercise["scene"]["elements"] if "view" in e))

    def test_invalid_timeline_references_types_order_times_and_coverage_are_rejected(self):
        changes = [
            lambda x: x["timeline"].update(version=True),
            lambda x: x["timeline"].update(actions=[]),
            lambda x: x["timeline"]["actions"][0].update(id="turn-stroke"),
            lambda x: x["timeline"]["actions"][0].update(kind="animate"),
            lambda x: x["timeline"]["actions"][0].update(targets=["missing"]),
            lambda x: x["timeline"]["actions"][0].update(targets=["AUX_PROJECTOR", "AUX_TRANSFER"]),
            lambda x: x["timeline"]["actions"][0].update(sources=["missing"]),
            lambda x: x["timeline"]["actions"][0].update(sources=["AUX_POINT"]),
            lambda x: x["timeline"]["actions"][1].update(targets=["AUX_PROJECTOR"]),
            lambda x: x["timeline"]["actions"][0].update(stage=0),
            lambda x: x["timeline"]["actions"][2].update(kind="draw"),
            lambda x: x["timeline"]["actions"][3].update(targets=["AUX_LABEL"]),
            lambda x: x["timeline"]["actions"][3].update(sources=[]),
            lambda x: x["timeline"]["actions"][0].update(duration_ms=0),
            lambda x: x["timeline"]["actions"][0].update(duration_ms=float("nan")),
            lambda x: x["timeline"]["actions"][0].update(hold_ms=-1),
            lambda x: x["timeline"]["actions"][0].update(hold_ms=True),
            lambda x: x["timeline"]["actions"][4].update(disclosure="construction"),
            lambda x: x["timeline"]["actions"].pop(),
        ]
        for i, change in enumerate(changes):
            with self.subTest(case=i):
                lesson = lesson_fixture()
                change(lesson)
                with self.assertRaises(ValueError):
                    self.write_lesson(lesson, self.out)
                self.assertFalse(self.out.exists())

    def test_cli_works_without_optional_python_packages(self):
        source = Path(self.temp.name) / "lesson.json"
        source.write_text(json.dumps(lesson_fixture(), ensure_ascii=False), encoding="utf-8")
        result = subprocess.run([sys.executable, "-S", str(Path(__file__).with_name("interactive_lesson.py")), str(source), "--out", str(self.out), "--mode", "exercise"], text=True, capture_output=True)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertTrue(self.out.is_file())
        self.assertNotIn("PRIVATE_SOLUTION", self.out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
