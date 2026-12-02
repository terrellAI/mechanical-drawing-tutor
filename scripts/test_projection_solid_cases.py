"""Real BRep regressions for the chapter-four teaching solids.

Run: python -B -m unittest discover -s scripts -p test_projection_solid_cases.py
The expectations below come from the stated dimensions and surface equations,
not from the implementation's validation helpers.
"""

import math
import unittest

try:
    import cadquery as cq
except ImportError:
    cq = None

try:
    import projection_solid_cases as cases_module
except ModuleNotFoundError as error:
    if error.name != "projection_solid_cases":
        raise
    cases_module = None


KEYS = (
    "prism", "pyramid", "cylinder", "cone", "sphere", "cut_prism",
    "cut_cylinder", "cut_cone", "cut_sphere", "cross_cylinders",
    "offset_cylinders", "cone_cylinder_union",
)


class FactoryAPI(unittest.TestCase):
    def api(self):
        self.assertIsNotNone(cases_module, "projection_solid_cases.py is not implemented")
        builder = getattr(cases_module, "build_solid_case", None)
        self.assertTrue(callable(builder), "missing build_solid_case(key)")
        return builder

    def test_unknown_case_is_rejected_instead_of_silently_using_another_model(self):
        builder = self.api()
        for key in ("missing", "CYLINDER", "", None, []):
            with self.subTest(key=key), self.assertRaises(ValueError):
                builder(key)


@unittest.skipIf(cq is None, "optional CadQuery/OCP is not installed")
class SolidGeometryTests(FactoryAPI):
    cache = {}

    def case(self, key):
        builder = self.api()
        if key not in self.cache:
            self.cache[key] = builder(key)
        return self.cache[key]

    def assertNear(self, actual, expected, tolerance=1e-6):
        self.assertAlmostEqual(actual, expected, delta=tolerance)

    def assertOnFaces(self, point, shape, tolerance=2e-6):
        vertex = cq.Vertex.makeVertex(*point)
        self.assertLessEqual(min(vertex.distance(face) for face in shape.Faces()), tolerance)

    def assertOnEdges(self, point, shape, tolerance=2e-6):
        vertex = cq.Vertex.makeVertex(*point)
        self.assertLessEqual(min(vertex.distance(edge) for edge in shape.Edges()), tolerance)

    def test_every_case_is_one_closed_valid_solid_in_the_teaching_envelope(self):
        for key in KEYS:
            with self.subTest(case=key):
                result = self.case(key)
                self.assertTrue({"shape", "points", "centerlines", "parameters", "checks", "notes"} <= set(result))
                shape = result["shape"]
                self.assertIsInstance(shape, cq.Shape)
                self.assertTrue(shape.isValid())
                self.assertEqual(len(shape.Solids()), 1)
                self.assertTrue(all(shell.Closed() for shell in shape.Shells()))
                self.assertGreater(shape.Volume(), 0)
                bounds = shape.BoundingBox()
                for actual, lower, upper in (
                    (bounds.xmin, -70, 0), (bounds.xmax, -70, 0),
                    (bounds.ymin, -70, 0), (bounds.ymax, -70, 0),
                    (bounds.zmin, 0, 70), (bounds.zmax, 0, 70),
                ):
                    self.assertGreaterEqual(actual, lower - 2e-6)
                    self.assertLessEqual(actual, upper + 2e-6)
                self.assertIn("A", result["points"])
                self.assertTrue(result["notes"])
                for point in result["points"].values():
                    self.assertEqual(len(point), 3)
                    self.assertTrue(all(math.isfinite(c) for c in point))
                    self.assertOnFaces(point, shape)
                for path in result["centerlines"]:
                    self.assertGreaterEqual(len(path), 2)
                    self.assertTrue(all(len(p) == 3 and all(math.isfinite(c) for c in p) for p in path))
                self.assertTrue(result["checks"])
                for check in result["checks"]:
                    self.assertTrue({"name", "passed", "measured", "expected"} <= set(check))
                    self.assertIs(check["passed"], True, check)

    def test_basic_solid_volumes_detect_hemispheres_open_shells_and_wrong_height(self):
        expected = {
            "prism": 5 * 24**2 * math.sin(2 * math.pi / 5) / 2 * 46,
            "pyramid": 3 * math.sqrt(3) * 24**2 / 4 * 48 / 3,
            "cylinder": math.pi * 20**2 * 45,
            "cone": math.pi * 22**2 * 48 / 3,
            "sphere": 4 * math.pi * 25**3 / 3,
        }
        for key, volume in expected.items():
            with self.subTest(case=key):
                self.assertNear(self.case(key)["shape"].Volume(), volume, 1e-6 * volume)

    def test_basic_curved_surface_point_uses_local_radius_at_its_height(self):
        x, y, z = self.case("cylinder")["points"]["A"]
        self.assertNear(math.hypot(x + 35, y + 35), 20)
        self.assertTrue(0 < z < 45)
        x, y, z = self.case("cone")["points"]["A"]
        self.assertNear(math.hypot(x + 35, y + 35), 22 * (1 - z / 48))
        self.assertTrue(0 < z < 48)
        x, y, z = self.case("sphere")["points"]["A"]
        self.assertNear(math.sqrt((x + 35)**2 + (y + 35)**2 + (z - 27)**2), 25)

    def test_surface_constructions_preserve_the_original_single_A_point(self):
        expected = {
            "pyramid": [-35 - 3*math.sqrt(3), -28.4, 16.8],
            "cone": [-35 + 77/(6*math.sqrt(2)), -35 - 77/(6*math.sqrt(2)), 20],
            "sphere": [-20, -47, 43],
            "cylinder": [-25, -35 - 10*math.sqrt(3), 28],
        }
        for key, point in expected.items():
            result = self.case(key)
            with self.subTest(case=key):
                self.assertEqual(set(result["points"]), {"A"})
                self.assertLess(math.dist(result["points"]["A"], point), 1e-10)
                self.assertIn("teaching_auxiliary", result)
                self.assertTrue(result["teaching_auxiliary"]["lines"])
                self.assertTrue(result["teaching_auxiliary"]["points"])

    def test_pyramid_helper_reaches_only_the_valid_base_edge_through_A(self):
        result = self.case("pyramid")
        self.assertIn("teaching_auxiliary", result)
        helper = next(line for line in result["teaching_auxiliary"]["lines"] if line["method"] == "face_line")
        self.assertLess(math.dist(helper["points"][0], [-35, -35, 48]), 1e-10)
        self.assertNear(helper["points"][-1][2], 0)
        self.assertTrue(any(math.dist(p, result["points"]["A"]) < 1e-10 for p in helper["points"]))
        # The foot belongs to the finite edge from (-35,-11,0) to
        # (-35-12*sqrt(3),-47,0), with barycentric parameter 5/13.
        expected_foot = [-35 - 60*math.sqrt(3)/13, -11 - 180/13, 0]
        self.assertLess(math.dist(helper["points"][-1], expected_foot), 1e-10)
        for first, last in zip(helper["points"], helper["points"][1:]):
            for t in (0, 0.25, 0.5, 0.75, 1):
                point = [(1-t)*a + t*b for a, b in zip(first, last)]
                self.assertOnFaces(point, result["shape"])
                self.assertTrue(-1e-10 <= point[2] <= 48 + 1e-10)

    def test_cone_generator_is_a_finite_surface_segment_through_A(self):
        result = self.case("cone")
        self.assertIn("teaching_auxiliary", result)
        line = next(line for line in result["teaching_auxiliary"]["lines"] if line["method"] == "generatrix")
        self.assertLess(math.dist(line["points"][0], [-35, -35, 48]), 1e-10)
        self.assertNear(line["points"][-1][2], 0)
        self.assertTrue(any(math.dist(p, result["points"]["A"]) < 1e-10 for p in line["points"]))
        for first, last in zip(line["points"], line["points"][1:]):
            for t in (0, 0.25, 0.5, 0.75, 1):
                x, y, z = [(1-t)*a+t*b for a, b in zip(first, last)]
                self.assertTrue(-1e-10 <= z <= 48 + 1e-10)
                self.assertNear(math.hypot(x+35, y+35), 22*(1-z/48), 1e-10)

    def test_latitude_circles_are_closed_surface_samples_through_A_and_true_extrema(self):
        for key, height, radius in (
            ("cone", 20, 77/6), ("sphere", 43, math.sqrt(369)), ("cylinder", 28, 20),
        ):
            result = self.case(key)
            with self.subTest(case=key):
                self.assertIn("teaching_auxiliary", result)
                circle = next(line for line in result["teaching_auxiliary"]["lines"] if line["method"] == "latitude_circle")
                points = circle["points"]
                self.assertGreaterEqual(len(points), 97)
                self.assertLess(math.dist(points[0], points[-1]), 1e-10)
                self.assertLess(math.dist(points[0], result["points"]["A"]), 1e-10)
                self.assertTrue(all(math.dist(a,b) > 1e-6 for a,b in zip(points, points[1:])))
                for point in points:
                    x, y, z = point
                    self.assertNear(z, height, 1e-10)
                    self.assertNear(math.hypot(x+35, y+35), radius, 1e-10)
                    self.assertOnFaces(point, result["shape"])
                for axis in (0, 1):
                    self.assertNear(min(p[axis] for p in points), -35-radius, 1e-10)
                    self.assertNear(max(p[axis] for p in points), -35+radius, 1e-10)

    def test_every_auxiliary_line_has_chinese_reason_and_measured_surface_check(self):
        for key in ("pyramid", "cone", "sphere", "cylinder"):
            result = self.case(key)
            with self.subTest(case=key):
                self.assertIn("teaching_auxiliary", result)
                auxiliary = result["teaching_auxiliary"]
                report = {check["name"]: check for check in result["checks"]}
                identifiers = [item["id"] for item in auxiliary["points"] + auxiliary["lines"]]
                self.assertEqual(len(identifiers), len(set(identifiers)))
                for point in auxiliary["points"]:
                    self.assertOnFaces(point["at"], result["shape"])
                for line in auxiliary["lines"]:
                    self.assertTrue(any('\u4e00' <= c <= '\u9fff' for c in line["explanation"]))
                    samples = list(line["points"])
                    if line["method"] != "latitude_circle":
                        samples += [[(a+b)/2 for a,b in zip(p,q)] for p,q in zip(samples,samples[1:])]
                    measured = max(min(cq.Vertex.makeVertex(*p).distance(face) for face in result["shape"].Faces()) for p in samples)
                    check = report["auxiliary_" + line["id"] + "_surface_distance_mm"]
                    self.assertNear(check["measured"], measured, 1e-10)
                    self.assertIs(check["passed"], True)

    def test_cut_points_are_on_actual_finite_section_edges(self):
        for key in ("cut_prism", "cut_cylinder", "cut_cone", "cut_sphere"):
            result = self.case(key)
            with self.subTest(case=key):
                self.assertGreaterEqual(len(result["points"]), 4)
                for point in result["points"].values():
                    self.assertOnEdges(point, result["shape"])
                    x, y, z = point
                    if key == "cut_prism":
                        self.assertNear(z, 24 + 0.35 * (x + 35) + 0.20 * (y + 35))
                        self.assertTrue(0 <= z <= 46)
                    elif key == "cut_cylinder":
                        self.assertNear(z, 26 + 0.55 * (x + 35))
                        self.assertNear(math.hypot(x + 35, y + 35), 22)
                        self.assertTrue(0 <= z <= 50)
                    elif key == "cut_cone":
                        self.assertNear(z, 26 + 0.35 * (x + 35))
                        self.assertNear(math.hypot(x + 35, y + 35), 24 * (1 - z / 52))
                        self.assertTrue(0 <= z <= 52)
                    else:
                        self.assertNear(z + 0.60 * (x + 35), 32)
                        self.assertNear(math.sqrt((x + 35)**2 + (y + 35)**2 + (z - 27)**2), 25)

    def test_cutters_keep_the_requested_material_side(self):
        for key in ("cut_prism", "cut_cylinder", "cut_cone"):
            solid = self.case(key)["shape"].Solids()[0]
            with self.subTest(case=key):
                self.assertTrue(solid.isInside((-35, -35, 10)))
                self.assertFalse(solid.isInside((-35, -35, 44)))
        sphere = self.case("cut_sphere")["shape"].Solids()[0]
        self.assertTrue(sphere.isInside((-35, -35, 3)))
        self.assertTrue(sphere.isInside((-35, -35, 27)))
        self.assertFalse(sphere.isInside((-35, -35, 48)))

    def test_cut_volumes_agree_with_independent_section_formulas(self):
        k = 24 / 52
        delta = 5 / math.sqrt(1 + 0.60**2)
        cap_height = 25 - delta
        expected = {
            "cut_prism": 5 * 24**2 * math.sin(2 * math.pi / 5) / 2 * 24,
            "cut_cylinder": math.pi * 22**2 * 26,
            "cut_cone": math.pi * 24**2 * 52 / 3 - math.pi * k*k * 26**3 / (3 * (1 - (0.35*k)**2)**1.5),
            "cut_sphere": 4 * math.pi * 25**3 / 3 - math.pi * cap_height**2 * (25 - cap_height / 3),
        }
        for key, volume in expected.items():
            with self.subTest(case=key):
                self.assertNear(self.case(key)["shape"].Volume(), volume, volume * 2e-6)

    def test_equal_cross_cylinders_preserve_the_two_plane_ellipse_degeneracy(self):
        result = self.case("cross_cylinders")
        lower, upper = False, False
        for point in result["points"].values():
            x, y, z = point
            u, v, w = x + 35, y + 35, z - 30
            self.assertNear(v*v + w*w, 16**2)
            self.assertNear(u*u + v*v, 16**2)
            self.assertNear(abs(u), abs(w))
            self.assertOnEdges(point, result["shape"])
            lower |= w < -1
            upper |= w > 1
        self.assertTrue(lower and upper)
        expected_volume = math.pi * 16**2 * (60 + 62) - 16 * 16**3 / 3
        self.assertNear(result["shape"].Volume(), expected_volume, expected_volume * 2e-6)

    def test_offset_unequal_cylinders_do_not_reuse_the_symmetric_intersection(self):
        result = self.case("offset_cylinders")
        points = list(result["points"].values())
        for point in points:
            x, y, z = point
            self.assertNear((y + 35)**2 + (z - 28)**2, 20**2)
            self.assertNear((x + 32)**2 + (y + 29)**2, 12**2)
            self.assertTrue(-65 <= x <= -5 and 2 <= z <= 64)
            self.assertOnEdges(point, result["shape"])
        self.assertNear(min(p[1] for p in points), -41)
        self.assertNear(max(p[1] for p in points), -17)
        self.assertNear(max(p[2] for p in points), 48)
        self.assertNear(min(p[2] for p in points), 8)
        solid = result["shape"].Solids()[0]
        self.assertTrue(solid.isInside((-62, -35, 28)))
        self.assertTrue(solid.isInside((-32, -29, 62)))
        self.assertFalse(solid.isInside((-32, -10, 62)))

    def test_textbook_cone_cylinder_positions_and_common_points_are_real(self):
        result = self.case("cone_cylinder_union")
        for point in result["points"].values():
            x, y, z = point
            self.assertNear(math.hypot(x + 30, y + 35), 25 * (1 - z / 50))
            self.assertNear(math.hypot(y + 35, z - 15), 12)
            self.assertTrue(-65 <= x <= -30 and 0 <= z <= 50)
            self.assertOnEdges(point, result["shape"])
        solid = result["shape"].Solids()[0]
        self.assertTrue(solid.isInside((-30, -35, 40)))
        self.assertTrue(solid.isInside((-62, -35, 15)))
        self.assertFalse(solid.isInside((-62, -35, 40)))
        bounds = solid.BoundingBox()
        for actual, wanted in zip(
            (bounds.xmin, bounds.ymin, bounds.zmin, bounds.xmax, bounds.ymax, bounds.zmax),
            (-65, -60, 0, -5, -10, 50),
        ):
            self.assertNear(actual, wanted, 2e-6)

    def test_check_report_contains_actual_kernel_measurements(self):
        for key in KEYS:
            result = self.case(key)
            report = {item["name"]: item for item in result["checks"]}
            with self.subTest(case=key):
                self.assertEqual(report["solid_count"]["measured"], len(result["shape"].Solids()))
                # The offset-cylinder boundary needs adaptive mass integration;
                # the kernel's default fixed quadrature is about 0.72 mm³ low.
                self.assertNear(report["volume_mm3"]["measured"], result["shape"].Volume(tol=1e-9), 1e-8)
                measured_distance = max(
                    min(cq.Vertex.makeVertex(*point).distance(face) for face in result["shape"].Faces())
                    for point in result["points"].values()
                )
                self.assertNear(report["surface_distance_mm"]["measured"], measured_distance, 1e-10)

    def test_offset_union_volume_report_uses_accurate_mass_integration(self):
        result = self.case("offset_cylinders")
        volume = next(item["measured"] for item in result["checks"] if item["name"] == "volume_mm3")
        # Independently integrated yz cross-sections: overlap=16231.826354161705.
        self.assertNear(volume, 87214.536543243, 1e-4)


if __name__ == "__main__":
    unittest.main()
