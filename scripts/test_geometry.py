"""Run with: python3 -B -m unittest discover -s scripts -p 'test_geometry.py'."""

import math
import unittest

try:
    import projection_geometry as geometry
except ModuleNotFoundError as error:
    if error.name != "projection_geometry":
        raise
    geometry = None


class GeometryTest(unittest.TestCase):
    def api(self, name):
        self.assertIsNotNone(geometry, "projection_geometry.py is not implemented")
        function = getattr(geometry, name, None)
        self.assertTrue(callable(function), f"missing public function: {name}")
        return function

    def assertPointClose(self, actual, expected):
        self.assertEqual(len(actual), len(expected))
        for got, want in zip(actual, expected):
            self.assertAlmostEqual(got, want, places=9)

    def test_projection_signs_scale_and_page_origin(self):
        project = self.api("project_point")
        expected = {"front": (108, 180), "top": (108, 188),
                    "left": (88, 180), "right": (112, 180)}
        for view, want in expected.items():
            with self.subTest(view=view):
                self.assertEqual(project((2, 3, 5), view, (100, 200), 4), want)

    def test_left_and_right_are_mirrors_about_their_page_origin(self):
        project = self.api("project_point")
        for point in ((2, 3, 5), (-2, -7, -4), (0, 0, 0)):
            left = project(point, "left", (19, 27), 2.5)
            right = project(point, "right", (19, 27), 2.5)
            self.assertAlmostEqual(left[0] + right[0], 38)
            self.assertEqual(left[1], right[1])

    def test_origins_are_not_silently_realigned(self):
        project = self.api("project_point")
        self.assertEqual(project((2, 3, 5), "front", (10, 200)), (12, 195))
        self.assertEqual(project((2, 3, 5), "top", (17, 300)), (19, 297))
        self.assertEqual(project((2, 3, 5), "left", (400, 900)), (397, 895))

    def test_projection_rejects_malformed_or_nonfinite_points(self):
        project = self.api("project_point")
        bad_points = ((1, 2), (1, 2, 3, 4), (1, math.nan, 3),
                      (math.inf, 0, 0), (True, 2, 3), "123", None,
                      {1: 0, 2: 0, 3: 0})
        for point in bad_points:
            with self.subTest(point=point), self.assertRaises(ValueError):
                project(point, "front")

    def test_projection_rejects_bad_scale_origin_and_view(self):
        project = self.api("project_point")
        for scale in (0, -1, math.nan, math.inf, True, "2"):
            with self.subTest(scale=scale), self.assertRaises(ValueError):
                project((1, 2, 3), "front", scale=scale)
        for origin in ((0,), (0, 0, 0), (0, math.inf), (False, 0), "00"):
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                project((1, 2, 3), "front", origin=origin)
        for view in ("rear", "LEFT", None, []):
            with self.subTest(view=view), self.assertRaises(ValueError):
                project((1, 2, 3), view)
        with self.assertRaises(ValueError):
            project((1e308, 0, 0), "front", scale=2)

    def test_miter_route_has_the_expected_left_and_right_coordinates(self):
        route = self.api("miter_route")
        args = ((2, 3, 5), (100, 400), (800, 200))
        self.assertEqual(route(*args, scale=2),
                         ((104, 394), (794, 394), (794, 190)))
        self.assertEqual(route(*args, scale=2, side="right"),
                         ((104, 394), (806, 394), (806, 190)))

    def test_miter_residual_is_constant_across_depths(self):
        route = self.api("miter_route")
        for side in ("left", "right"):
            for point in ((2, 3, 5), (7, -4, 12), (0, 0, 0)):
                top, turn, side_point = route(point, (100, 400), (800, 200), 2, side)
                self.assertEqual(top[1], turn[1])
                self.assertEqual(turn[0], side_point[0])
                residual = turn[1] - turn[0] if side == "left" else turn[1] + turn[0]
                self.assertAlmostEqual(residual, -400 if side == "left" else 1200)

    def test_miter_validates_side_and_propagates_geometry_validation(self):
        route = self.api("miter_route")
        for side in ("front", "top", None, []):
            with self.subTest(side=side), self.assertRaises(ValueError):
                route((1, 2, 3), (0, 0), (50, 0), side=side)
        for point, top, side, scale in (
                ((1, 2), (0, 0), (50, 0), 1),
                ((1, 2, 3), (0, math.nan), (50, 0), 1),
                ((1, 2, 3), (0, 0), (50,), 1),
                ((1, 2, 3), (0, 0), (50, 0), -1)):
            with self.assertRaises(ValueError):
                route(point, top, side, scale)

    def test_intersection_known_points_and_both_depth_endpoints(self):
        intersect = self.api("semicylinder_d_intersection")
        self.assertPointClose(intersect(10, 5, 0), (5, 10))
        self.assertPointClose(intersect(10, 5, 3), (4, math.sqrt(91)))
        self.assertPointClose(intersect(10, 5, 4), (3, math.sqrt(84)))
        self.assertPointClose(intersect(10, 5, 5), (0, math.sqrt(75)))
        self.assertEqual(intersect(10, 5, -3), intersect(10, 5, 3))
        self.assertEqual(intersect(10, 5, -5), intersect(10, 5, 5))

    def test_intersection_points_satisfy_both_surfaces(self):
        intersect = self.api("semicylinder_d_intersection")
        for radius, small_radius in ((10, 5), (7, 2), (1, 0.4)):
            for fraction in (-1, -0.6, 0, 0.25, 1):
                depth = fraction * small_radius
                x, z = intersect(radius, small_radius, depth)
                self.assertGreaterEqual(x, 0)
                self.assertGreater(z, 0)
                self.assertAlmostEqual(x*x + depth*depth, small_radius*small_radius)
                self.assertAlmostEqual(z*z + depth*depth, radius*radius)
                self.assertAlmostEqual(z*z - x*x, radius*radius - small_radius*small_radius)

    def test_intersection_rejects_out_of_model_parameters(self):
        intersect = self.api("semicylinder_d_intersection")
        for args in ((5, 5, 0), (4, 5, 0), (10, 0, 0), (10, -2, 0),
                     (10, 5, 6), (10, 5, math.nextafter(5, math.inf)),
                     (math.inf, 5, 0), (10, 5, math.nan), (True, 0.5, 0),
                     (10, "5", 0)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                intersect(*args)

    def test_intersection_handles_large_finite_radii_without_squaring_overflow(self):
        intersect = self.api("semicylinder_d_intersection")
        x, z = intersect(1e308, 5e307, 3e307)
        self.assertTrue(math.isfinite(x) and math.isfinite(z))
        self.assertAlmostEqual(x / 1e308, 0.4)
        self.assertAlmostEqual(z / 1e308, math.sqrt(0.91))

    def test_cut_pyramid_hand_checked_fixture(self):
        cut = self.api("cut_pyramid")
        points = cut(60, 100, 25, 65, 1.5)
        expected = {
            "S": (0, 0, 100), "A": (-210/19, 0, 1550/19),
            "C": (-45, 0, 25), "E_back": (0, 21, 65),
            "E_front": (0, -21, 65), "B_back": (80/3, 55/3, 25),
            "B_front": (80/3, -55/3, 25), "D_back": (0, 45, 25),
            "D_front": (0, -45, 25), "base_left": (-60, 0, 0),
            "base_right": (60, 0, 0), "base_back": (0, 60, 0),
            "base_front": (0, -60, 0), "base_center": (0, 0, 0),
            "cut_center": (0, 0, 25),
        }
        self.assertEqual(set(points), set(expected))
        for name, want in expected.items():
            with self.subTest(point=name):
                self.assertPointClose(points[name], want)

    def test_cut_pyramid_slope_variants_change_the_neck_width(self):
        cut = self.api("cut_pyramid")
        for slope, a_point, b_point in (
                (1.2, (-9.375, 0, 61.25), (25, 5, 20)),
                (2, (-7.5, 0, 65), (15, 15, 20)),
                (4, (-5, 0, 70), (7.5, 22.5, 20))):
            points = cut(40, 80, 20, 50, slope)
            self.assertPointClose(points["A"], a_point)
            self.assertPointClose(points["B_back"], b_point)
            self.assertPointClose(points["E_back"], (0, 15, 50))

    def test_cut_pyramid_points_lie_on_the_required_edges_and_planes(self):
        cut = self.api("cut_pyramid")
        fixtures = ((60, 100, 25, 65, 1.5), (124, 224, 62, 137, 1.875),
                    (40, 80, 20, 50, 1.2), (40, 80, 20, 50, 4),
                    (0.000060, 0.000100, 0.000025, 0.000065, 1.5))
        for a, height, h, b, slope in fixtures:
            points = cut(a, height, h, b, slope)
            for name, (x, y, z) in points.items():
                with self.subTest(fixture=(a, height, h, b, slope), point=name):
                    self.assertGreaterEqual(z, 0)
                    self.assertLessEqual(z, height)
                    l1 = (abs(x) + abs(y)) / a + z / height
                    if name not in ("base_center", "cut_center"):
                        self.assertAlmostEqual(l1, 1)
                    else:
                        self.assertLessEqual(l1, 1)
                    if name in ("A", "E_back", "E_front", "B_back", "B_front"):
                        self.assertAlmostEqual((z + slope*x) / height, b / height)
                    if name in ("C", "D_back", "D_front", "B_back", "B_front", "cut_center"):
                        self.assertAlmostEqual(z / height, h / height)
                    if name.endswith("_front"):
                        self.assertLess(y, 0)
                    if name.endswith("_back"):
                        self.assertGreater(y, 0)
            self.assertEqual(points["A"][1], 0)
            self.assertEqual(points["C"][1], 0)
            for name in ("E_back", "E_front", "D_back", "D_front"):
                self.assertEqual(points[name][0], 0)

    def test_cut_pyramid_rejects_degenerate_and_other_topologies(self):
        cut = self.api("cut_pyramid")
        invalid = ((0, 100, 25, 65, 1.5), (-60, 100, 25, 65, 1.5),
                   (60, 0, 25, 65, 1.5), (60, 100, 0, 65, 1.5),
                   (60, 100, 65, 65, 1.5), (60, 100, 70, 65, 1.5),
                   (60, 100, 25, 100, 1.5), (60, 100, 25, 65, 0),
                   (60, 100, 25, 65, -1), (60, 100, 25, 65, 40/45),
                   (60, 100, 25, 65, 0.5), (math.inf, 100, 25, 65, 1.5),
                   (60, 100, 25, math.nan, 1.5), (True, 100, 25, 65, 1.5))
        for args in invalid:
            with self.subTest(args=args), self.assertRaises(ValueError):
                cut(*args)

    def test_cut_pyramid_rejects_numerically_critical_parameter_margins(self):
        cut = self.api("cut_pyramid")
        critical = ((60, 100, 1e-12, 65, 1.5),
                    (60, 100, 25, 25 + 1e-12, 1.5),
                    (60, 100, 25, math.nextafter(100, 0), 1.5),
                    (60, 100, 25, 65, 40/(45*(1-1e-12))),
                    (60, 100, 25, 65, 1e15))
        for args in critical:
            with self.subTest(args=args), self.assertRaises(ValueError):
                cut(*args)


if __name__ == "__main__":
    unittest.main()
