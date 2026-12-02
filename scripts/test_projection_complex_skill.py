"""Structural regression checks for eight complex skill-source solids."""
import importlib
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    factory = importlib.import_module("projection_complex_skill")
except ModuleNotFoundError as exc:
    if exc.name != "projection_complex_skill":
        raise
    factory = None

EXPECTED_KEYS = (
    "three_rib_bracket", "ear_connected_holes", "semicylinder_d_union",
    "notched_pyramid", "stepped_wing_lug", "dimensioned_bracket",
    "ear_fork_slot", "bracket_feed_slot",
)


class ComplexSkillCasesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {} if factory is None else {key: factory.build_skill_complex_case(key) for key in EXPECTED_KEYS}

    def case(self, key):
        self.assertIsNotNone(factory, "The complex skill-case factory is not implemented")
        return self.models[key]

    def test_exactly_eight_distinct_complex_sources(self):
        self.assertIsNotNone(factory, "The complex skill-case factory is not implemented")
        self.assertEqual(EXPECTED_KEYS, tuple(factory.CASE_KEYS))
        for key in EXPECTED_KEYS:
            model = self.case(key)
            self.assertTrue(model["shape"].isValid())
            self.assertEqual(1, len(model["shape"].Solids()))
            self.assertTrue(all(s.Closed() for s in model["shape"].Shells()))
            self.assertGreaterEqual(len(model["complexity_features"]), 3)
            self.assertEqual({"label", "basis", "reference"}, set(model["source"]))
            self.assertTrue(all(isinstance(v, str) and v for v in model["source"].values()))
            self.assertTrue(all(c["passed"] for c in model["checks"]), model["checks"])

    def test_points_are_finite_real_boundary_landmarks(self):
        import cadquery as cq
        for key in EXPECTED_KEYS:
            model = self.case(key)
            self.assertGreaterEqual(len(model["points"]), 6)
            self.assertLessEqual(len(model["points"]), 10)
            self.assertEqual(list(model["points"]), model["selected_point_names"])
            for name, point in model["points"].items():
                with self.subTest(case=key, point=name):
                    self.assertEqual(3, len(point))
                    self.assertTrue(all(math.isfinite(x) for x in point))
                    self.assertLess(min(cq.Vertex.makeVertex(*point).distance(f) for f in model["shape"].Faces()), 2e-6)

    def test_original_three_rib_model_keeps_real_ribs_and_counterbores(self):
        model = self.case("three_rib_bracket"); shape = model["shape"]
        self.assertAlmostEqual(shape.Volume(tol=1e-9), 236228.88502189296, places=3)
        self.assertEqual((124, 88, 100), tuple(round(v) for v in (shape.BoundingBox().xlen, shape.BoundingBox().ylen, shape.BoundingBox().zlen)))
        for p in ((30, 70, 50), (94, 70, 50), (62, 60, 30), (81, 80, 72), (22, 18, 4)):
            self.assertTrue(shape.isInside(p), p)
        for p in ((62, 7, 6), (62, 80, 72), (81, 70, 72), (22, 18, 10), (16, 18, 6)):
            self.assertFalse(shape.isInside(p), p)
        self.assertGreaterEqual(sum("bridge" in c["name"] for c in model["checks"]), 6)

    def test_original_ear_preserves_connected_holes_and_step_heights(self):
        shape = self.case("ear_connected_holes")["shape"]
        self.assertEqual((320, 160, 200), tuple(round(v) for v in (shape.BoundingBox().xlen, shape.BoundingBox().ylen, shape.BoundingBox().zlen)))
        for p in ((0, -37.5, 20), (100, -20, 80), (140, -20, 50)):
            self.assertTrue(shape.isInside(p), p)
        for p in ((0, -37.5, 120), (0, -37.5, 185), (140, -20, 70), (0, -120, 60)):
            self.assertFalse(shape.isInside(p), p)

    def test_semicylinder_d_curve_is_the_original_hyperbolic_projection(self):
        model = self.case("semicylinder_d_union")
        self.assertEqual(120, model["parameters"]["R"])
        self.assertEqual(80, model["parameters"]["r"])
        for name in ("A", "B", "C", "D", "F"):
            x, y, z = model["points"][name]
            self.assertAlmostEqual(x*x+y*y, 6400, places=7)
            self.assertAlmostEqual(y*y+z*z, 14400, places=7)
            self.assertAlmostEqual(z*z-x*x, 8000, places=7)
        self.assertTrue(model["shape"].isInside((-40, 0, 150)))
        self.assertTrue(model["shape"].isInside((150, 0, 60)))
        self.assertFalse(model["shape"].isInside((150, 0, 130)))

    def test_notched_pyramid_preserves_original_roof_floor_and_web(self):
        model = self.case("notched_pyramid"); shape = model["shape"]
        self.assertEqual((124, 224, 62, 137, 1.875), tuple(model["parameters"][key] for key in ("a", "H", "h", "b", "k")))
        self.assertTrue(shape.isInside((0, 0, 30)))
        self.assertFalse(shape.isInside((0, 0, 90)))
        self.assertTrue(shape.isInside((60, 0, 90)))
        self.assertTrue(shape.isInside((0, 0, 180)))
        for name in ("A", "E_front", "E_back", "B_front", "B_back"):
            x, _, z = model["points"][name]
            self.assertAlmostEqual(z+1.875*x, 137, places=8)

    def test_q1_is_explicitly_reconstructed_and_keeps_the_open_notch(self):
        model = self.case("stepped_wing_lug"); shape = model["shape"]
        self.assertIn("重建", model["source"]["basis"])
        self.assertTrue(any("非唯一" in note for note in model["notes"]))
        for p in ((-165, -180, 80), (165, -180, 80), (0, -120, 25), (0, -20, 235)):
            self.assertTrue(shape.isInside(p), p)
        for p in ((0, -180, 25), (0, -120, 80), (0, -20, 172)):
            self.assertFalse(shape.isInside(p), p)

    def test_original_dimensioned_bracket_matches_the_specified_void_volume(self):
        model = self.case("dimensioned_bracket"); shape = model["shape"]
        expected = 100*70*12 + 60*20*60 - math.pi*14**2*20 - 2*math.pi*4**2*12
        self.assertAlmostEqual(shape.Volume(tol=1e-9), expected, places=5)
        for z in (1, 6, 11):
            self.assertFalse(shape.isInside((16, 18, z)))
            self.assertFalse(shape.isInside((84, 18, z)))

    def test_fork_variant_is_a_real_through_slot_and_preserves_both_prongs(self):
        original = self.case("ear_connected_holes")["shape"]
        model = self.case("ear_fork_slot"); shape = model["shape"]
        self.assertIn("变体", model["source"]["basis"])
        for z in (1, 20, 39):
            self.assertTrue(original.isInside((0, -130, z)))
            self.assertFalse(shape.isInside((0, -130, z)))
            self.assertTrue(shape.isInside((-40, -130, z)))
            self.assertTrue(shape.isInside((40, -130, z)))
        self.assertTrue(shape.isInside((0, -90, 20)))
        self.assertFalse(shape.isInside((0, -37.5, 185)))

    def test_feed_slot_variant_changes_topology_not_just_dimensions(self):
        original = self.case("dimensioned_bracket")["shape"]
        model = self.case("bracket_feed_slot"); shape = model["shape"]
        self.assertIn("变体", model["source"]["basis"])
        self.assertTrue(original.isInside((50, 60, 70)))
        self.assertFalse(shape.isInside((50, 60, 70)))
        self.assertTrue(shape.isInside((58, 60, 70)))
        for z in (1, 6, 11):
            for x in (76, 92):
                self.assertTrue(original.isInside((x, 18, z)))
                self.assertFalse(shape.isInside((x, 18, z)))
        self.assertFalse(shape.isInside((16, 18, 6)))
        self.assertTrue(shape.isInside((76, 24, 6)))

    def test_unknown_key_rejects_without_silently_substituting_an_example(self):
        self.assertIsNotNone(factory, "The complex skill-case factory is not implemented")
        for key in ("box", "ear", None, True, []):
            with self.subTest(key=key), self.assertRaises(ValueError):
                factory.build_skill_complex_case(key)

    def test_proportional_sources_do_not_claim_measured_dimensions(self):
        for key in EXPECTED_KEYS[:5] + ("ear_fork_slot",):
            model = self.case(key)
            self.assertEqual("proportional", model["source_mode"])
            self.assertTrue(model["assumptions"])
            self.assertTrue(any("名义" in item or "比例" in item for item in model["assumptions"]))
        self.assertIn("非唯一", " ".join(self.case("stepped_wing_lug")["assumptions"]))

    def test_dimensioned_source_and_variant_identify_design_parameters(self):
        for key in ("dimensioned_bracket", "bracket_feed_slot"):
            self.assertEqual("dimensioned", self.case(key)["source_mode"])
        self.assertIn("自拟", " ".join(self.case("bracket_feed_slot")["assumptions"]))


if __name__ == "__main__":
    unittest.main()
