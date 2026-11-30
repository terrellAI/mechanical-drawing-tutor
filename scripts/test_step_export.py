#!/usr/bin/env python3
"""Actual OCP STEP round-trips and invalid-input behavior (pythonocc is optional)."""
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import tempfile
import unittest

from step_export import Kernel, export_step, inspect_step, read_step


@unittest.skipUnless(importlib.util.find_spec("OCP"), "optional OCP backend unavailable")
class StepExportTests(unittest.TestCase):
    def setUp(self):
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
        from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
        from OCP.gp import gp_Ax2, gp_Pnt, gp_Dir
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name) / "part.step"
        outer = BRepPrimAPI_MakeBox(80, 60, 30).Shape()
        hole = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(40, 30, -1), gp_Dir(0, 0, 1)), 9, 32).Shape()
        self.shape = BRepAlgoAPI_Cut(outer, hole).Shape()

    def test_real_roundtrip_and_hash(self):
        report = export_step(self.shape, self.out, backend="ocp")
        self.assertEqual(report["status"], "passed")
        self.assertTrue(all(report["checks"].values()))
        self.assertAlmostEqual(report["before"]["volume_mm3"], 80*60*30-math.pi*9**2*30, places=6)
        self.assertEqual(report["sha256"], hashlib.sha256(self.out.read_bytes()).hexdigest())
        saved = json.loads(self.out.with_suffix(".step.validation.json").read_text())
        self.assertEqual(saved, report)
        loaded, units = read_step(self.out, backend="ocp")
        self.assertTrue(units)
        self.assertEqual(Kernel("ocp").metrics(loaded)["solid_count"], 1)

    def test_trimmed_intersecting_cylinders_use_accurate_volume(self):
        if not importlib.util.find_spec("cadquery"):
            self.skipTest("optional CadQuery absent")
        from example_ear_model import build_model
        report = export_step(build_model(), self.out, backend="ocp", source_mode="proportional",
                             assumptions=["第26题无尺寸，使用技能示例的名义比例。"])
        self.assertLess(report["volume_relative_error"], 1e-9)
        self.assertAlmostEqual(report["before"]["volume_mm3"], 3206762.7815736, places=4)

    def test_optional_cadquery_shape_wrapper(self):
        if not importlib.util.find_spec("cadquery"):
            self.skipTest("optional CadQuery absent")
        import cadquery as cq
        report = export_step(cq.Shape(self.shape), self.out)
        self.assertEqual(report["backend"], "ocp")

    def test_exchange_settings_do_not_change_model_units_or_leak(self):
        from OCP.Interface import Interface_Static
        Kernel("ocp")
        previous = Interface_Static.CVal_s("write.step.unit")
        self.addCleanup(Interface_Static.SetCVal_s, "write.step.unit", previous)
        Interface_Static.SetCVal_s("write.step.unit", "INCH")
        report = export_step(self.shape, self.out, backend="ocp")
        self.assertEqual(Interface_Static.CVal_s("write.step.unit"), "INCH")
        self.assertLess(report["bbox_max_error_mm"], 1e-5)
        self.assertTrue(report["checks"]["millimetre_file_units"])

    def test_proportional_model_needs_scale_assumption(self):
        with self.assertRaisesRegex(ValueError, "explicit scale"):
            export_step(self.shape, self.out, source_mode="proportional")
        report = export_step(self.shape, self.out, source_mode="proportional",
                             assumptions=["照片没有尺寸；将底座宽度约定为80 mm，仅用于投影学习。"])
        self.assertEqual(report["source_mode"], "proportional")
        self.assertEqual(len(report["assumptions"]), 1)

    def test_invalid_and_open_shapes_do_not_overwrite(self):
        from OCP.TopoDS import TopoDS_Shape
        from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
        from OCP.gp import gp_Pnt
        self.out.write_text("existing", encoding="utf-8")
        for invalid in (TopoDS_Shape(), BRepBuilderAPI_MakeEdge(gp_Pnt(0, 0, 0), gp_Pnt(1, 1, 1)).Shape()):
            with self.assertRaises(ValueError):
                export_step(invalid, self.out, backend="ocp")
            self.assertEqual(self.out.read_text(), "existing")

    def test_multiple_solids_require_explicit_count(self):
        from OCP.BRep import BRep_Builder
        from OCP.TopoDS import TopoDS_Compound
        from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
        from OCP.gp import gp_Pnt
        builder = BRep_Builder()
        compound = TopoDS_Compound()
        builder.MakeCompound(compound)
        builder.Add(compound, self.shape)
        builder.Add(compound, BRepPrimAPI_MakeBox(gp_Pnt(100, 0, 0), 10, 10, 10).Shape())
        with self.assertRaisesRegex(ValueError, "expected 1 solids"):
            export_step(compound, self.out)
        report = export_step(compound, self.out, expected_solids=2)
        self.assertEqual(report["after"]["solid_count"], 2)

    def test_bad_step_is_rejected(self):
        self.out.write_text("not a STEP file", encoding="utf-8")
        with self.assertRaises(ValueError):
            inspect_step(self.out, backend="ocp")

    def test_invalid_parameters_are_rejected_before_writes(self):
        for args in ({"source_mode": "photo"}, {"schema": "bogus"},
                     {"expected_solids": True}, {"relative_tolerance": float("nan")},
                     {"length_tolerance_mm": 0}, {"assumptions": "unknown"}):
            with self.assertRaises(ValueError):
                export_step(self.shape, self.out, **args)
        self.assertFalse(self.out.exists())

    def test_explicit_pythonocc_never_silently_uses_ocp(self):
        try:
            available = importlib.util.find_spec("OCC") is not None
        except ModuleNotFoundError:
            available = False
        if not available:
            with self.assertRaisesRegex(RuntimeError, "pythonocc"):
                Kernel("pythonocc")
        with self.assertRaisesRegex(TypeError, "cannot be mixed"):
            export_step(self.shape, self.out, backend="pythonocc")


if __name__ == "__main__":
    unittest.main()
