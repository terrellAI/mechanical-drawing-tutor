"""Geometric contracts for the point/line/plane projection helpers.

Expected examples are hand-derived in the existing world axes: x right,
y back, z up. In particular, no automatic textbook-axis conversion is used.
Run with: python -m unittest discover -s scripts -p test_projection_foundations.py
"""

import math
import unittest

try:
    import projection_foundations as foundations
except ModuleNotFoundError as exc:
    if exc.name != "projection_foundations":
        raise
    foundations = None


class ProjectionFoundationsTests(unittest.TestCase):
    def api(self, name):
        self.assertIsNotNone(foundations, "projection_foundations is not implemented")
        function = getattr(foundations, name, None)
        self.assertTrue(callable(function), f"{name} is not implemented")
        return function

    def assertPointAlmostEqual(self, actual, expected):
        self.assertEqual(len(actual), 3)
        for value, wanted in zip(actual, expected):
            self.assertAlmostEqual(value, wanted, places=10)

    def test_projection_uses_plane_offset_and_nonunit_normal(self):
        # Projection of (7,-4,9) onto 2x-y+2z=9 subtracts 3*(2,-1,2).
        project = self.api("orthogonal_project")
        self.assertPointAlmostEqual(
            project((7, -4, 9), (2, 1, 3), (2, -1, 2)), (1, -1, 3)
        )

    def test_projection_is_independent_of_normal_magnitude_and_sign(self):
        project = self.api("orthogonal_project")
        for normal in ((-2, 1, -2), (2e200, -1e200, 2e200),
                       (2e-200, -1e-200, 2e-200)):
            with self.subTest(normal=normal):
                self.assertPointAlmostEqual(
                    project((7, -4, 9), (2, 1, 3), normal), (1, -1, 3)
                )

    def test_general_line_has_true_length_and_plane_inclinations(self):
        # Displacement (3,4,12) gives the 5-12-13 true-length triangle.
        result = self.api("classify_line")((-7, 2, 5), (-4, 6, 17))
        self.assertAlmostEqual(result["length"], 13)
        expected = {
            "front": (12.36931687685298, 17.92021313939229),
            "top": (5, 67.38013505195958),
            "left": (12.649110640673518, 13.342363797088238),
        }
        for view, (length, angle) in expected.items():
            with self.subTest(view=view):
                self.assertEqual(result["projections"][view]["kind"], "shortened")
                self.assertAlmostEqual(result["projections"][view]["length"], length)
                self.assertLess(result["projections"][view]["length"], result["length"])
                self.assertAlmostEqual(result["angles_degrees"][view], angle)

    def test_projection_perpendicular_lines_collapse_only_in_correct_view(self):
        classify = self.api("classify_line")
        for endpoint, collapsed, length in (
                ((-2, 15, 8), "front", 11),
                ((-2, 4, 17), "top", 9),
                ((4, 4, 8), "left", 6)):
            with self.subTest(collapsed=collapsed):
                result = classify((-2, 4, 8), endpoint)
                for view in ("front", "top", "left"):
                    record = result["projections"][view]
                    self.assertEqual(record["kind"], "point" if view == collapsed
                                     else "true_length")
                    self.assertAlmostEqual(record["length"], 0 if view == collapsed
                                           else length)
                    self.assertAlmostEqual(result["angles_degrees"][view],
                                           90 if view == collapsed else 0)

    def test_plane_parallel_line_displays_true_length_in_correct_view(self):
        classify = self.api("classify_line")
        for endpoint, true_view in (((3, 0, 4), "front"),
                                    ((3, 4, 0), "top"),
                                    ((0, 3, 4), "left")):
            with self.subTest(true_view=true_view):
                result = classify((0, 0, 0), endpoint)
                self.assertAlmostEqual(result["length"], 5)
                for view in ("front", "top", "left"):
                    self.assertEqual(result["projections"][view]["kind"],
                                     "true_length" if view == true_view else "shortened")

    def test_line_classification_is_independent_of_translation(self):
        classify = self.api("classify_line")
        translated = classify((1e9, -1e9, 1e9), (1e9 + 3, -1e9 + 4, 1e9 + 12))
        original = classify((0, 0, 0), (3, 4, 12))
        self.assertEqual(translated, original)

    def test_line_tolerance_is_applied_to_direction_not_absolute_length(self):
        classify = self.api("classify_line")
        result = classify((0, 0, 0), (1, 5e-10, 0))
        strict = classify((0, 0, 0), (1, 5e-10, 0), tol=1e-12)
        tiny = classify((0, 0, 0), (3e-20, 0, 4e-20))
        self.assertEqual(result["projections"]["front"]["kind"], "true_length")
        self.assertEqual(strict["projections"]["front"]["kind"], "shortened")
        self.assertEqual(tiny["projections"]["front"]["kind"], "true_length")
        self.assertAlmostEqual(tiny["length"] / 1e-20, 5)

    def test_three_projection_parallel_planes_have_one_true_shape(self):
        classify = self.api("classify_plane")
        cases = (
            ([(1, 7, 2), (5, 7, 2), (5, 7, 5), (1, 7, 5)], "front"),
            ([(1, 2, 7), (5, 2, 7), (5, 5, 7), (1, 5, 7)], "top"),
            ([(7, 1, 2), (7, 5, 2), (7, 5, 5), (7, 1, 5)], "left"),
        )
        for vertices, true_view in cases:
            with self.subTest(true_view=true_view):
                result = classify(vertices)
                self.assertAlmostEqual(math.hypot(*result["normal"]), 1)
                for view in ("front", "top", "left"):
                    self.assertEqual(result["projections"][view]["kind"],
                                     "true_shape" if view == true_view else "edge_on")

    def test_three_projection_perpendicular_planes_have_one_edge_on_view(self):
        classify = self.api("classify_plane")
        cases = (
            ([(0, 2, 0), (1, 2, 1), (0, 5, 0)], "front"),
            ([(0, 0, 0), (1, 1, 0), (0, 0, 2)], "top"),
            ([(2, 0, 0), (2, 1, 1), (5, 0, 0)], "left"),
        )
        for vertices, edge_view in cases:
            with self.subTest(edge_view=edge_view):
                result = classify(vertices)
                for view in ("front", "top", "left"):
                    self.assertEqual(result["projections"][view]["kind"],
                                     "edge_on" if view == edge_view else "distorted")

    def test_general_plane_normal_and_distortion_follow_vertex_winding(self):
        classify = self.api("classify_plane")
        vertices = [(0, 0, 0), (3, 0, 3), (0, 4, 4)]
        result = classify(vertices)
        reverse = classify(list(reversed(vertices)))
        self.assertPointAlmostEqual(result["normal"],
                                    (-0.5773502691896258, -0.5773502691896258,
                                     0.5773502691896258))
        for value, backwards in zip(result["normal"], reverse["normal"]):
            self.assertAlmostEqual(value, -backwards)
        for view in ("front", "top", "left"):
            self.assertEqual(result["projections"][view]["kind"], "distorted")

    def test_convex_boundary_can_have_collinear_intermediate_vertex(self):
        result = self.api("classify_plane")(
            [(0, 0, 2), (1, 0, 2), (3, 0, 2), (3, 2, 2), (0, 2, 2)]
        )
        self.assertEqual(result["projections"]["top"]["kind"], "true_shape")

    def test_invalid_plane_polygons_are_rejected(self):
        classify = self.api("classify_plane")
        cases = {
            "collinear": [(0, 0, 0), (1, 2, 3), (2, 4, 6)],
            "noncoplanar": [(0, 0, 0), (2, 0, 0), (2, 2, 1), (0, 2, 0)],
            "duplicate": [(0, 0, 0), (2, 0, 0), (2, 0, 0), (0, 2, 0)],
            "concave": [(0, 0, 0), (3, 0, 0), (1, 1, 0), (3, 3, 0), (0, 3, 0)],
            "crossed": [(0, 0, 0), (2, 2, 0), (0, 2, 0), (2, 0, 0)],
            "too_few": [(0, 0, 0), (1, 0, 0)],
        }
        for name, vertices in cases.items():
            with self.subTest(name=name), self.assertRaises(ValueError):
                classify(vertices)

    def test_line_plane_distinguishes_contained_from_disjoint_parallel(self):
        intersect = self.api("line_plane_intersection")
        self.assertEqual(intersect((1, 2, 3), (2, 1, 0), (0, 0, 3),
                                   (0, 0, 7))["kind"], "contained")
        self.assertEqual(intersect((1, 2, 4), (2, 1, 0), (0, 0, 3),
                                   (0, 0, 7))["kind"], "parallel")

    def test_line_plane_intersection_is_on_infinite_supporting_line(self):
        # The hit at t=2 is valid for a line, but outside its 0..1 segment.
        result = self.api("line_plane_intersection")(
            (2, -3, 9), (0, 0, -3), (4, 8, 3), (0, 0, 2)
        )
        self.assertEqual(result["kind"], "intersecting")
        self.assertAlmostEqual(result["parameter"], 2)
        self.assertPointAlmostEqual(result["point"], (2, -3, 3))

    def test_line_plane_parameter_tracks_direction_scaling(self):
        intersect = self.api("line_plane_intersection")
        result = intersect((2, -3, 9), (0, 0, 6), (4, 8, 3), (0, 0, -2e200))
        self.assertEqual(result["kind"], "intersecting")
        self.assertAlmostEqual(result["parameter"], -1)
        self.assertPointAlmostEqual(result["point"], (2, -3, 3))

    def test_line_relations_include_coincident_parallel_and_intersecting(self):
        relation = self.api("line_relation")
        cases = (
            (((1, 2, 3), (3, 4, 5), (5, 6, 7), (2, 3, 4)), "coincident"),
            (((1, 2, 3), (3, 4, 5), (1, 3, 3), (3, 5, 5)), "parallel"),
            (((0, 0, 0), (2, 0, 0), (1, -2, 0), (1, 3, 0)), "intersecting"),
        )
        for arguments, kind in cases:
            with self.subTest(kind=kind):
                result = relation(*arguments)
                self.assertEqual(result["kind"], kind)
                if kind == "intersecting":
                    self.assertPointAlmostEqual(result["point"], (1, 0, 0))
                    self.assertAlmostEqual(result["parameters"][0], 0.5)
                    self.assertAlmostEqual(result["parameters"][1], 0.4)

    def test_skew_lines_can_cross_in_front_projection(self):
        # Both front projections cross at (x,z)=(1,1); their y values differ.
        result = self.api("line_relation")(
            (0, 0, 0), (2, 0, 2), (0, 2, 2), (2, 2, 0)
        )
        self.assertEqual(result["kind"], "skew")

    def test_side_parallel_lines_can_look_parallel_in_both_front_and_top(self):
        result = self.api("line_relation")(
            (0, 0, 0), (0, 1, 1), (1, 0, 0), (1, 1, 2)
        )
        self.assertEqual(result["kind"], "skew")

    def test_line_intersection_is_not_restricted_to_endpoint_segments(self):
        result = self.api("line_relation")(
            (0, 0, 0), (1, 0, 0), (2, 1, 0), (2, 2, 0)
        )
        self.assertEqual(result["kind"], "intersecting")
        self.assertPointAlmostEqual(result["point"], (2, 0, 0))
        self.assertAlmostEqual(result["parameters"][0], 2)
        self.assertAlmostEqual(result["parameters"][1], -1)

    def test_degenerate_lines_directions_and_normals_are_rejected(self):
        cases = (
            ("orthogonal_project", ((1, 2, 3), (0, 0, 0), (0, 0, 0))),
            ("classify_line", ((1, 2, 3), (1, 2, 3))),
            ("line_plane_intersection", ((1, 2, 3), (0, 0, 0), (0, 0, 0), (0, 0, 1))),
            ("line_plane_intersection", ((1, 2, 3), (1, 0, 0), (0, 0, 0), (0, 0, 0))),
            ("line_relation", ((0, 0, 0), (0, 0, 0), (1, 0, 0), (2, 0, 0))),
            ("line_relation", ((0, 0, 0), (1, 0, 0), (2, 0, 0), (2, 0, 0))),
        )
        for name, arguments in cases:
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.api(name)(*arguments)

    def test_nonfinite_coordinates_are_rejected_at_all_public_boundaries(self):
        for value in (math.nan, math.inf, -math.inf):
            point = (value, 2, 3)
            cases = (
                ("orthogonal_project", (point, (0, 0, 0), (0, 0, 1))),
                ("orthogonal_project", ((1, 2, 3), point, (0, 0, 1))),
                ("orthogonal_project", ((1, 2, 3), (0, 0, 0), point)),
                ("classify_line", ((0, 0, 0), point)),
                ("classify_plane", ([(0, 0, 0), (1, 0, 0), point],)),
                ("line_plane_intersection", ((0, 0, 0), point, (0, 0, 0), (0, 0, 1))),
                ("line_relation", ((0, 0, 0), (1, 0, 0), point, (0, 1, 0))),
            )
            for name, arguments in cases:
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    self.api(name)(*arguments)

    def test_malformed_vectors_are_not_silently_coerced(self):
        classify = self.api("classify_line")
        for point in ((1, 2), (1, 2, 3, 4), "123", (True, 2, 3),
                      ("1", 2, 3), None):
            with self.subTest(point=point), self.assertRaises(ValueError):
                classify((0, 0, 0), point)

    def test_invalid_tolerances_are_rejected(self):
        cases = (
            ("classify_line", ((0, 0, 0), (1, 2, 3))),
            ("classify_plane", ([(0, 0, 0), (1, 0, 0), (0, 1, 0)],)),
            ("line_plane_intersection", ((0, 0, 1), (0, 0, 1), (0, 0, 0), (0, 0, 1))),
            ("line_relation", ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 0))),
        )
        for tolerance in (0, -1, 1, math.nan, math.inf, True):
            for name, arguments in cases:
                with self.subTest(name=name, tol=tolerance), self.assertRaises(ValueError):
                    self.api(name)(*arguments, tol=tolerance)


if __name__ == "__main__":
    unittest.main()
