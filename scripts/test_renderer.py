#!/usr/bin/env python3
"""Run with: python -m unittest discover -s scripts -p 'test_*.py' -v."""
import copy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import warnings
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))


def scene_fixture():
    return {
        "version": 1, "title": "Projection <&> 正视图", "width": 400, "height": 260,
        "elements": [
            {"id": "given", "type": "polyline", "layer": "given", "points": [[10, 80], [90, 80]]},
            {"id": "guide", "type": "polyline", "layer": "construction", "points": [[50, 80], [50, 200]]},
            {"id": "turn", "type": "polyline", "layer": "transfer", "points": [[250, 150], [300, 200]]},
            {"id": "secret-answer", "type": "text", "layer": "solution", "at": [100, 30], "text": "SECRET_SOLUTION_73951", "stage": 2},
            {"id": "axis", "type": "polyline", "layer": "center", "points": [[10, 120], [150, 120]], "line_type": "center"},
            {"id": "caption", "type": "text", "layer": "note", "at": [10, 240], "text": "正视图与投影辅助线 P"},
        ],
    }


class RendererTests(unittest.TestCase):
    def setUp(self):
        # Missing implementation is an explicit initial failure, not an import error.
        self.assertIsNotNone(importlib.util.find_spec("render_scene"), "render_scene.py has not been implemented")
        from render_scene import render
        self.render = render
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name) / "drawing"

    def svg(self, scene=None, **kwargs):
        paths = self.render(scene or scene_fixture(), self.out, formats=("svg",), **kwargs)
        self.assertEqual([str(self.out) + ".svg"], [str(p) for p in paths])
        data = Path(paths[0]).read_text(encoding="utf-8")
        return data, ET.fromstring(data)

    def test_modes_remove_excluded_answers_from_actual_svg(self):
        expected = {
            "full": {"given", "guide", "turn", "secret-answer", "axis", "caption"},
            "construction": {"given", "guide", "turn", "axis", "caption"},
            "answer": {"given", "secret-answer", "axis", "caption"},
            "exercise": {"given", "axis", "caption"},
        }
        for mode, ids in expected.items():
            with self.subTest(mode=mode):
                data, root = self.svg(mode=mode)
                self.assertEqual(ids, {e.attrib["id"] for e in root.iter() if "id" in e.attrib})
                if mode in ("construction", "exercise"):
                    self.assertNotIn("SECRET_SOLUTION_73951", data)
                    self.assertNotIn("secret-answer", data)

    def test_stage_cutoff_removes_future_solution_entirely(self):
        data, root = self.svg(stage=1)
        self.assertNotIn("SECRET_SOLUTION_73951", data)
        self.assertEqual(5, len([e for e in root.iter() if "id" in e.attrib]))
        self.assertIn("SECRET_SOLUTION_73951", self.svg(stage=2)[0])

    def test_svg_escapes_text_and_title_without_executable_content(self):
        scene = scene_fixture()
        label = '正视图 <script>alert("轴&孔")</script>'
        scene["elements"][-1]["text"] = label
        data, root = self.svg(scene)
        self.assertIn(label, list(root.itertext()))
        self.assertIn("Projection <&> 正视图", list(root.itertext()))
        self.assertNotIn("<script>", data)
        self.assertNotIn("href=", data)
        self.assertEqual("0 0 400 260", root.attrib["viewBox"])

    def test_circle_point_and_dashes_keep_geometry_and_styles(self):
        scene = scene_fixture()
        scene["elements"] += [
            {"id": "hole", "type": "circle", "layer": "solution", "center": [210, 70], "radius": 23, "line_type": "hidden"},
            {"id": "P", "type": "point", "layer": "construction", "at": [210, 47], "radius": 3},
            {"id": "label", "type": "text", "layer": "note", "at": [230, 40], "text": "P", "size": 18, "anchor": "end", "bold": True, "rotation": 45},
        ]
        _, root = self.svg(scene)
        nodes = {e.attrib["id"]: e for e in root.iter() if "id" in e.attrib}
        self.assertEqual("23", nodes["hole"].attrib["r"])
        self.assertIn("stroke-dasharray", nodes["hole"].attrib)
        self.assertIn("stroke-dasharray", nodes["axis"].attrib)
        self.assertEqual("210", nodes["P"].attrib["cx"])
        self.assertEqual("end", nodes["label"].attrib["text-anchor"])
        self.assertIn("rotate(45", nodes["label"].attrib["transform"])

    def test_rejects_nonfinite_numbers_and_invalid_geometry_before_writing(self):
        changes = [
            ("canvas NaN", lambda s: s.update(width=float("nan"))),
            ("canvas zero", lambda s: s.update(height=0)),
            ("canvas integer overflow", lambda s: s.update(width=10 ** 400)),
            ("coordinate infinity", lambda s: s["elements"][0].update(points=[[float("inf"), 0], [1, 2]])),
            ("coordinate boolean", lambda s: s["elements"][0].update(points=[[True, 0], [1, 2]])),
            ("width negative", lambda s: s["elements"][0].update(width=-1)),
            ("opacity outside range", lambda s: s["elements"][0].update(opacity=1.1)),
            ("stage fractional", lambda s: s["elements"][0].update(stage=0.5)),
            ("duplicate ID", lambda s: s["elements"][1].update(id="given")),
            ("unknown type", lambda s: s["elements"][0].update(type="script")),
            ("unknown layer", lambda s: s["elements"][0].update(layer="answers")),
            ("malformed layer", lambda s: s["elements"][0].update(layer=[])),
            ("unknown line type", lambda s: s["elements"][0].update(line_type="dotted")),
            ("malformed line type", lambda s: s["elements"][0].update(line_type={})),
            ("unsafe color", lambda s: s["elements"][0].update(color="url(https://example.com/paint.svg)")),
            ("invalid XML character", lambda s: s["elements"][-1].update(text="bad\x00text")),
            ("radius zero", lambda s: s["elements"].append({"id": "bad", "type": "circle", "layer": "given", "center": [20, 20], "radius": 0})),
        ]
        for name, change in changes:
            with self.subTest(name=name):
                scene = copy.deepcopy(scene_fixture())
                change(scene)
                with self.assertRaises(ValueError):
                    self.render(scene, self.out, formats=("svg",))
                self.assertFalse(self.out.with_suffix(".svg").exists())

    def test_invalid_render_options_are_errors(self):
        for options in ({"mode": "all"}, {"stage": -1}, {"stage": True}, {"formats": ("jpeg",)}, {"formats": ()}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.render(scene_fixture(), self.out, **options)

    def test_cli_svg_runs_without_third_party_python_packages(self):
        source = Path(self.temp.name) / "scene.json"
        source.write_text(json.dumps(scene_fixture(), ensure_ascii=False), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, "-S", str(Path(__file__).with_name("render_scene.py")), str(source), "--out", str(self.out), "--mode", "exercise", "--formats", "svg"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        data = self.out.with_suffix(".svg").read_text(encoding="utf-8")
        self.assertNotIn("SECRET_SOLUTION_73951", data)

    @unittest.skipUnless(importlib.util.find_spec("matplotlib") and importlib.util.find_spec("fontTools"), "PNG/PDF need matplotlib and fontTools")
    def test_real_png_pdf_export_preserves_chinese_text(self):
        scene = scene_fixture()
        scene["elements"][-1]["bold"] = True
        scene["elements"].append({"id": "round", "type": "circle", "layer": "given", "center": [200, 120], "radius": 30})
        with warnings.catch_warnings():
            warnings.simplefilter("error", UserWarning)
            paths = self.render(scene, self.out, mode="exercise", formats=("png", "pdf"))
        self.assertEqual([".png", ".pdf"], [Path(p).suffix for p in paths])
        png, pdf = [Path(p) for p in paths]
        self.assertTrue(png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertTrue(pdf.read_bytes().startswith(b"%PDF-"))
        from PIL import Image
        with Image.open(png) as im:
            self.assertEqual((400, 260), im.size)
            self.assertGreater(sum(im.convert("L").histogram()[:180]), 100)
            rgb = im.convert("RGB")
            for pixel in ((170, 120), (230, 120), (200, 90), (200, 150)):
                self.assertLess(min(rgb.getpixel(pixel)), 100)
            self.assertEqual((255, 255, 255), rgb.getpixel((200, 120)))
        if shutil.which("pdftotext"):
            text = subprocess.check_output(["pdftotext", str(pdf), "-"], text=True)
        else:
            from pypdf import PdfReader
            text = "".join(page.extract_text() for page in PdfReader(pdf).pages)
        self.assertIn("正视图与投影辅助线", text.replace(" ", ""))
        self.assertNotIn("SECRET_SOLUTION_73951", text)

    @unittest.skipUnless(importlib.util.find_spec("matplotlib") and importlib.util.find_spec("fontTools"), "PNG/PDF need matplotlib and fontTools")
    def test_missing_glyph_is_reported_instead_of_silent_tofu(self):
        scene = scene_fixture()
        scene["elements"][-1]["text"] = chr(0x10FFFF)
        with self.assertRaisesRegex(ValueError, "(?i)(font|glyph|字体|字形)"):
            self.render(scene, self.out, mode="exercise", formats=("png",))


if __name__ == "__main__":
    unittest.main()
