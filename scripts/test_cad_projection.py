"""Optional CAD checks: python3 -B -m unittest discover -s scripts -p 'test_cad_projection.py'."""

import math
import sys
import unittest
from unittest.mock import patch

try:
    import cadquery as cq
except ImportError:
    cq = None

try:
    import cad_projection
except ModuleNotFoundError as error:
    if error.name != "cad_projection":
        raise
    cad_projection = None


class ProjectionAPI(unittest.TestCase):
    def api(self):
        self.assertIsNotNone(cad_projection, "cad_projection.py is not implemented")
        project = getattr(cad_projection, "project_shape", None)
        self.assertTrue(callable(project), "missing public function project_shape")
        return project

    def test_missing_optional_dependency_reports_a_clear_runtime_error(self):
        project = self.api()
        with patch.dict(sys.modules, {"cadquery": None}):
            with self.assertRaisesRegex(RuntimeError, "CadQuery.*OCP"):
                project(object(), "front")


@unittest.skipIf(cq is None, "optional CadQuery/OCP is not installed")
class CADProjectionTest(ProjectionAPI):
    @classmethod
    def setUpClass(cls):
        cls.box = cq.Solid.makeBox(10, 20, 30, cq.Vector(2, 3, 5))
        block = cq.Solid.makeBox(20, 16, 12, cq.Vector(-10, -8, -6))
        bore = cq.Solid.makeCylinder(3, 18, cq.Vector(0, -9, 0), cq.Vector(0, 1, 0))
        cls.bored_block = block.cut(bore)

    def assertCoordinatesClose(self, actual, expected, tolerance=1e-6):
        self.assertEqual(len(actual), len(expected))
        for got, want in zip(actual, expected):
            self.assertAlmostEqual(got, want, delta=tolerance)

    def test_orthographic_directions_are_unscaled_y_up(self):
        project = self.api()
        # These extrema are derived from x=[2,12], y=[3,23], z=[5,35].
        expected = {"front": (2, 5, 12, 35), "top": (2, 3, 12, 23),
                    "left": (-23, 5, -3, 35)}
        for view, bounds in expected.items():
            with self.subTest(view=view):
                result = project(self.box, view)
                self.assertCoordinatesClose(result["bounds"], bounds)
                self.assertEqual(len(result["visible"]), 4)
                self.assertEqual(result["hidden"], [])

    def test_isometric_basis_and_box_visibility(self):
        result = self.api()(self.box, "iso")
        # X=(x+y)/sqrt(2), Y=(-x+y+2*z)/sqrt(6).
        self.assertCoordinatesClose(result["bounds"],
                                    (5/math.sqrt(2), 1/math.sqrt(6),
                                     35/math.sqrt(2), 91/math.sqrt(6)))
        self.assertEqual(len(result["visible"]), 9)
        self.assertEqual(len(result["hidden"]), 3)

    def test_front_bore_has_a_closed_circular_outline_and_visible_priority(self):
        result = self.api()(self.bored_block, "front", deflection=0.05)
        curves = [path for path in result["visible"] if len(path) > 2]
        self.assertEqual(len(curves), 1)
        self.assertGreater(len(curves[0]), 10)
        self.assertCoordinatesClose(curves[0][0], curves[0][-1])
        for x, y in curves[0]:
            self.assertAlmostEqual(math.hypot(x, y), 3, delta=1e-6)
        self.assertEqual(len(result["visible"]), 5)
        self.assertEqual(result["hidden"], [])

    def test_top_bore_keeps_hidden_silhouettes_but_removes_boundary_overlaps(self):
        result = self.api()(self.bored_block, "top", deflection=0.05)
        self.assertEqual(len(result["visible"]), 4)
        self.assertEqual(len(result["hidden"]), 2)
        offsets = []
        for line in result["hidden"]:
            xs, ys = zip(*line)
            self.assertAlmostEqual(min(xs), max(xs), delta=1e-6)
            self.assertCoordinatesClose((min(ys), max(ys)), (-8, 8))
            offsets.append(xs[0])
        self.assertCoordinatesClose(sorted(offsets), (-3, 3))

    def test_curves_are_finite_nonzero_and_finer_deflection_adds_samples(self):
        project = self.api()
        coarse = project(self.bored_block, "front", deflection=0.2)
        fine = project(self.bored_block, "front", deflection=0.01)
        self.assertGreater(sum(map(len, fine["visible"])),
                           sum(map(len, coarse["visible"])))
        for view in ("front", "top", "left", "iso"):
            result = project(self.bored_block, view)
            self.assertEqual(set(result), {"visible", "hidden", "bounds"})
            self.assertTrue(all(math.isfinite(value) for value in result["bounds"]))
            for path in result["visible"] + result["hidden"]:
                self.assertGreaterEqual(len(path), 2)
                for point in path:
                    self.assertEqual(len(point), 2)
                    self.assertTrue(all(math.isfinite(value) for value in point))
                for first, second in zip(path, path[1:]):
                    self.assertGreater(math.dist(first, second), 1e-8)

    def test_invalid_view_shape_or_deflection_is_rejected(self):
        project = self.api()
        for view in ("right", "FRONT", None, []):
            with self.subTest(view=view), self.assertRaises(ValueError):
                project(self.box, view)
        for deflection in (0, -1, math.nan, math.inf, -math.inf, True, "0.1", 1e-15):
            with self.subTest(deflection=deflection), self.assertRaises(ValueError):
                project(self.box, "front", deflection)
        for shape in (None, object(), cq.Workplane("XY")):
            with self.subTest(shape=type(shape)), self.assertRaises(TypeError):
                project(shape, "front")
        with self.assertRaises(ValueError):
            project(cq.Compound.makeCompound([]), "front")

    def test_optional_source_samples_preserve_real_curve_points_after_hlr_filtering(self):
        # A translated block and bore exercise source coordinates, deduplication,
        # hidden intervals, and curved paths without relying on course case IDs.
        shape = self.bored_block.translate((7, -11, 13))
        for view in ("front", "top", "left", "iso"):
            with self.subTest(view=view):
                plain = self.api()(shape, view, deflection=0.03)
                result = self.api()(shape, view, deflection=0.03, include_sources=True)
                self.assertEqual({key: result[key] for key in plain}, plain)
                for visibility in ("visible", "hidden"):
                    records = result["source_paths"][visibility]
                    self.assertEqual(len(records), len(result[visibility]))
                    for path, record in zip(result[visibility], records):
                        self.assertEqual(len(path), len(record["points"]))
                        self.assertEqual(len(path), len(record["parameters"]))
                        self.assertTrue(record["curve_type"])
                        self.assertGreater(record["parameter_range"][1], record["parameter_range"][0])
                        for xy, xyz in zip(path, record["points"]):
                            x, y, z = xyz
                            expected = {"front": (x, z), "top": (x, y), "left": (-y, z),
                                        "iso": ((x+y)/math.sqrt(2), (-x+y+2*z)/math.sqrt(6))}[view]
                            self.assertCoordinatesClose(xy, expected)
                            self.assertLess(min(cq.Vertex.makeVertex(*xyz).distance(face)
                                                for face in shape.Faces()), 1e-6)
                        self.assertTrue(all(a <= b for a, b in zip(record["parameters"], record["parameters"][1:])))
        # The bore circumference lives on the original front plane y=-19 or
        # the rear plane y=-3; it must not be flattened to the drawing plane.
        front = self.api()(shape, "front", include_sources=True)
        circles = [record for record in front["source_paths"]["visible"]
                   if record["curve_type"] == "circle"]
        self.assertEqual(len(circles), 1)
        for x, y, z in circles[0]["points"]:
            self.assertAlmostEqual(math.hypot(x-7, z-13), 3, delta=1e-6)
            self.assertTrue(abs(y+19) < 1e-6 or abs(y+3) < 1e-6)

    def test_conic_sampling_keeps_coordinate_extrema_for_cross_view_transfer(self):
        # Curves sampled within a chord-error tolerance can still omit their
        # exact extrema. A different view then cannot transfer the same depth
        # to the finite given outline. These bounds are derived analytically.
        radius, height = 17.3, 29
        origin = (7, -11, 3)
        for angle in (0, 27):
            cone = cq.Solid.makeCone(radius, 0, height)
            cone = cone.rotate((0, 0, 0), (1, 1, 0), angle).translate(origin)
            tilt = math.sin(math.radians(angle))/math.sqrt(2)
            n = (tilt, -tilt, math.cos(math.radians(angle)))
            radii = [radius*math.sqrt(1-value*value) for value in n]
            low = [min(origin[i]-radii[i], origin[i]+height*n[i]) for i in range(3)]
            high = [max(origin[i]+radii[i], origin[i]+height*n[i]) for i in range(3)]
            expected = {'front': (low[0], low[2], high[0], high[2]),
                        'top': (low[0], low[1], high[0], high[1]),
                        'left': (-high[1], low[2], -low[1], high[2])}
            for deflection in (0.13, 0.27):
                for view in expected:
                    with self.subTest(angle=angle, deflection=deflection, view=view):
                        result = self.api()(cone, view, deflection, include_sources=True)
                        self.assertCoordinatesClose(result['bounds'], expected[view])


if __name__ == "__main__":
    unittest.main()
