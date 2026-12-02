"""Geometric contracts for the 24 chapter-three primitive teaching cases."""

import json
import math
import unittest

from projection_curriculum import curriculum_specs
from projection_foundations import classify_line, classify_plane, line_plane_intersection
from interactive_lesson import validate_model3d

try:
    from projection_primitive_cases import build_primitive_case
except ModuleNotFoundError as exc:
    if exc.name != "projection_primitive_cases":
        raise
    build_primitive_case = None


def difference(a, b):
    return [x - y for x, y in zip(a, b)]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0]]


class PrimitiveCaseTests(unittest.TestCase):
    def case(self, key):
        self.assertTrue(callable(build_primitive_case), "primitive case factory is not implemented")
        return build_primitive_case(key)

    def assertPoint(self, actual, expected):
        self.assertEqual(len(actual), 3)
        for actual_value, expected_value in zip(actual, expected):
            self.assertAlmostEqual(actual_value, expected_value, places=8)

    def test_every_non_solid_recipe_produces_valid_v2_geometry_and_checks(self):
        specs = [item for item in curriculum_specs() if item["kind"] != "solid"]
        self.assertEqual(len(specs), 24)
        for spec in specs:
            with self.subTest(key=spec["recipe"]):
                case = self.case(spec["recipe"])
                self.assertEqual(set(case) - {"derived_points"},
                                 {"points", "lines", "faces", "auxiliary",
                                  "checks", "notes", "parameters"})
                self.assertLessEqual(len(case["points"]), 12)
                self.assertTrue(case["checks"])
                for check in case["checks"]:
                    self.assertIs(check["passed"], True, check)
                    self.assertIn("measured", check)
                    self.assertIn("expected", check)
                points = [{"id": key, "at": value, "role": "object"}
                          for key, value in case["points"].items()]
                points += case["auxiliary"]["points"]
                lines = case["lines"] + case["auxiliary"]["lines"]
                faces = case["faces"] + case["auxiliary"]["faces"]
                coordinates = [point["at"] for point in points]
                coordinates += [point for item in lines + faces for point in item["points"]]
                for point in coordinates:
                    self.assertTrue(all(math.isfinite(value) for value in point))
                    self.assertTrue(-65 <= point[0] <= 0, point)
                    self.assertTrue(-65 <= point[1] <= 0, point)
                    self.assertTrue(0 <= point[2] <= 65, point)
                for item in case["lines"] + case["faces"]:
                    self.assertEqual(item["role"], "object")
                for items in case["auxiliary"].values():
                    self.assertTrue(all(item["role"] == "construction" for item in items))
                for face in faces:
                    self.assertNotEqual(face["points"][0], face["points"][-1])
                    classify_plane(face["points"])
                bounds = [min(point[i] for point in coordinates) for i in range(3)]
                bounds += [max(point[i] for point in coordinates) for i in range(3)]
                model = {"version": 2, "kind": "primitives", "unit": "mm",
                         "source_mode": "proportional", "bounds": bounds,
                         "points": points, "lines": lines, "faces": faces}
                validate_model3d(model)
                json.dumps(case, allow_nan=False)

    def test_general_line_uses_the_authorized_asymmetric_world_fixture(self):
        case = self.case("general-line")
        self.assertEqual(case["points"], {"A": [-50, -40, 5], "B": [-38, -24, 53]})
        self.assertEqual(difference(case["points"]["B"], case["points"]["A"]), [12, 16, 48])
        self.assertAlmostEqual(math.dist(case["points"]["A"], case["points"]["B"]), 52)

    def test_ratio_point_is_the_same_three_fifths_point_in_all_views(self):
        points = self.case("ratio-point")["points"]
        self.assertPoint(points["C"], [-42.8, -30.4, 33.8])
        self.assertAlmostEqual(math.dist(points["A"], points["C"]) /
                               math.dist(points["C"], points["B"]), 1.5)

    def test_named_special_lines_match_the_course_text(self):
        for key, expected in (
                ("parallel-lines", {"AB": ("top", "true_length"),
                                    "CD": ("front", "true_length"),
                                    "EF": ("left", "true_length")}),
                ("perpendicular-lines", {"AB": ("top", "point"),
                                         "CD": ("front", "point"),
                                         "EF": ("left", "point")})):
            points = self.case(key)["points"]
            for names, (view, kind) in expected.items():
                with self.subTest(key=key, names=names):
                    result = classify_line(points[names[0]], points[names[1]])
                    self.assertEqual(result["projections"][view]["kind"], kind)

    def test_right_angle_contains_a_true_case_and_a_false_projected_case(self):
        points = self.case("right-angle")["points"]
        ab, ac = difference(points["B"], points["A"]), difference(points["C"], points["A"])
        de, df = difference(points["E"], points["D"]), difference(points["F"], points["D"])
        self.assertEqual(ab[2], 0)
        self.assertAlmostEqual(dot(ab, ac), 0)
        self.assertGreater(math.hypot(*ac[:2]), 0)
        self.assertAlmostEqual(dot(de[:2], df[:2]), 0)
        self.assertNotEqual(de[2], 0)
        self.assertNotEqual(df[2], 0)
        self.assertGreater(abs(dot(de, df)), 1)

    def test_general_plane_and_definition_place_m_at_true_centroid(self):
        for key in ("general-plane", "plane-definition"):
            with self.subTest(key=key):
                case = self.case(key)
                points = case["points"]
                self.assertPoint(points["M"], [sum(points[p][i] for p in "ABC") / 3
                                               for i in range(3)])
                self.assertEqual(len(case["faces"]), 1)
                result = classify_plane(case["faces"][0]["points"])
                self.assertTrue(all(item["kind"] == "distorted"
                                    for item in result["projections"].values()))

    def test_three_special_faces_have_the_named_accumulation_patterns(self):
        for key, selected in (("parallel-planes", "true_shape"),
                              ("perpendicular-planes", "edge_on")):
            case = self.case(key)
            self.assertEqual(len(case["faces"]), 3)
            for face, view in zip(case["faces"], ("top", "front", "left")):
                result = classify_plane(face["points"])
                self.assertEqual(result["projections"][view]["kind"], selected)
                self.assertEqual(sum(item["kind"] == selected for item in
                                     result["projections"].values()), 1)

    def test_line_plane_parallel_distinguishes_containment_and_offset(self):
        case = self.case("line-plane-parallel")
        points = case["points"]
        face = case["faces"][0]["points"]
        normal = classify_plane(face)["normal"]
        for names, kind in (("AB", "contained"), ("CD", "parallel")):
            a, b = points[names[0]], points[names[1]]
            result = line_plane_intersection(a, difference(b, a), face[0], normal)
            self.assertEqual(result["kind"], kind)

    def test_line_plane_intersection_k_lies_inside_both_finite_domains(self):
        case = self.case("line-plane-intersection")
        points = case["points"]
        self.assertPoint(points["K"], [-35, -30, 30])
        self.assertPoint(points["K"], [(x + y) / 2 for x, y in zip(points["A"], points["B"])])
        self.assertAlmostEqual(points["K"][0] + points["K"][1], -65)
        self.assertTrue(-50 < points["K"][0] < -20)
        self.assertTrue(10 < points["K"][2] < 50)
        self.assertEqual(classify_plane(case["faces"][0]["points"])
                         ["projections"]["top"]["kind"], "edge_on")

    def test_plane_normal_example_has_the_same_horizontal_counterexample(self):
        case = self.case("perpendicular-plane-line")
        points = case["points"]
        normal = classify_plane(case["faces"][0]["points"])["normal"]
        ab, cd = difference(points["B"], points["A"]), difference(points["D"], points["C"])
        self.assertEqual(ab[:2], cd[:2])
        self.assertEqual(ab[2], 0)
        self.assertNotEqual(cd[2], 0)
        self.assertAlmostEqual(math.hypot(*cross(ab, normal)), 0)
        self.assertGreater(math.hypot(*cross(cd, normal)), 1)

    def test_plane_plane_common_segment_has_true_finite_endpoints(self):
        case = self.case("plane-plane-intersection")
        points = case["points"]
        self.assertPoint(points["K"], [-45, -20, 30])
        self.assertPoint(points["L"], [-20, -45, 30])
        for key in ("K", "L"):
            self.assertAlmostEqual(points[key][2], 30)
            self.assertAlmostEqual(points[key][0] + points[key][1], -65)
        self.assertGreater(math.dist(points["K"], points["L"]), 0)

    def test_line_change_of_plane_preserves_original_and_true_length(self):
        case = self.case("change-plane-line")
        self.assertEqual(case["points"]["A"], [-50, -40, 5])
        self.assertEqual(case["points"]["B"], [-38, -24, 53])
        new = {point["id"]: point["at"] for point in case["auxiliary"]["points"]}
        self.assertAlmostEqual(math.dist(new["A1"], new["B1"]), 52)
        normal = classify_plane(case["auxiliary"]["faces"][0]["points"])["normal"]
        self.assertAlmostEqual(normal[2], 0)
        self.assertAlmostEqual(dot(normal, [12, 16, 48]), 0)
        for key in ("A", "B"):
            self.assertAlmostEqual(case["points"][key][2], new[key + "1"][2])
            self.assertAlmostEqual(math.hypot(*cross(difference(new[key + "1"], case["points"][key]), normal)), 0)

    def test_final_true_shape_is_a_parallel_projection_without_false_steps(self):
        case = self.case("change-plane-shape")
        self.assertIs(case["parameters"]["two_step_construction_shown"], False)
        points = case["points"]
        new = {point["id"]: point["at"] for point in case["auxiliary"]["points"]}
        for first, second in (("A", "B"), ("B", "C"), ("C", "A")):
            self.assertAlmostEqual(math.dist(points[first], points[second]),
                                   math.dist(new[first + "1"], new[second + "1"]))
        original_normal = classify_plane(case["faces"][0]["points"])["normal"]
        new_normal = classify_plane(case["auxiliary"]["faces"][0]["points"])["normal"]
        self.assertAlmostEqual(math.hypot(*cross(original_normal, new_normal)), 0)

    def test_rotation_has_one_axis_one_angle_and_a_constant_height_arc(self):
        case = self.case("rotation")
        points = case["points"]
        self.assertPoint(points["A"], [-50, -44, 10])
        self.assertPoint(points["C"], [-20, -44, 48])
        self.assertAlmostEqual(math.dist(points["A"], points["B"]),
                               math.dist(points["A"], points["C"]))
        self.assertAlmostEqual(case["parameters"]["angle_degrees"], -53.13010235415598)
        arc = next(line for line in case["auxiliary"]["lines"] if line["id"] == "rotation_arc")
        self.assertPoint(arc["points"][0], points["B"])
        self.assertPoint(arc["points"][-1], points["C"])
        for point in arc["points"]:
            self.assertAlmostEqual(point[2], 48)
            self.assertAlmostEqual(math.hypot(point[0] + 50, point[1] + 44), 30)

    def test_circle_samples_satisfy_same_analytic_plane_and_circle(self):
        case = self.case("circle-projection")
        center, radius = case["parameters"]["center"], case["parameters"]["radius"]
        normal = case["parameters"]["unit_normal"]
        samples = case["faces"][0]["points"]
        self.assertGreaterEqual(len(samples), 64)
        for point in samples:
            offset = difference(point, center)
            self.assertAlmostEqual(math.hypot(*offset), radius)
            self.assertAlmostEqual(dot(offset, normal), 0)
        for first, opposite in (("A", "C"), ("B", "D")):
            self.assertPoint([(x + y) / 2 for x, y in zip(case["points"][first],
                                                         case["points"][opposite])], center)

    def test_circle_adds_real_left_ellipse_axis_endpoints(self):
        case = self.case("circle-projection")
        points = case["points"]
        self.assertTrue(set("EFGH").issubset(points), "left ellipse axis endpoints are missing")
        projected = {name: [-points[name][1], points[name][2]] for name in "EFGH"}
        major = difference(projected["F"], projected["E"])
        minor = difference(projected["H"], projected["G"])
        self.assertAlmostEqual(math.hypot(*major), 36)
        self.assertAlmostEqual(math.hypot(*minor), 20.784609690826528)
        self.assertAlmostEqual(dot(major, minor), 0)
        for name in "EFGH":
            offset = difference(points[name], points["O"])
            self.assertAlmostEqual(math.hypot(*offset), 18)
            self.assertAlmostEqual(dot(offset, case["parameters"]["unit_normal"]), 0)
        axes = {line["id"]: line for line in case["auxiliary"]["lines"]}
        self.assertEqual(axes["left_major_axis_EF"]["points"], [points["E"], points["F"]])
        self.assertEqual(axes["left_minor_axis_GH"]["points"], [points["G"], points["H"]])

    def test_derived_intersections_have_actual_first_view_constructions(self):
        for key, names in (("line-plane-intersection", ["K"]),
                           ("plane-plane-intersection", ["K", "L"])):
            with self.subTest(key=key):
                case = self.case(key)
                self.assertIn("derived_points", case, "intersection construction metadata is missing")
                self.assertEqual(set(case["derived_points"]), set(names))
                for name in names:
                    record = case["derived_points"][name]
                    view = record["first_view"]
                    self.assertIn(view, ("front", "top"))
                    self.assertEqual(len(record["sources"]), 4)
                    self.assertTrue(record["description"])
                    def project(point):
                        return [point[0], point[2]] if view == "front" else point[:2]
                    a, b, c, d = [project(case["points"][source]) for source in record["sources"]]
                    u, v, w = difference(b, a), difference(d, c), difference(c, a)
                    determinant = u[0] * v[1] - u[1] * v[0]
                    self.assertGreater(abs(determinant), 1e-8)
                    parameter = (w[0] * v[1] - w[1] * v[0]) / determinant
                    found = [a[i] + parameter * u[i] for i in range(2)]
                    wanted = project(case["points"][name])
                    self.assertAlmostEqual(found[0], wanted[0])
                    self.assertAlmostEqual(found[1], wanted[1])

    def test_factory_rejects_unknown_keys_and_returns_fresh_data(self):
        first = self.case("general-line")
        first["points"]["A"][0] = 999
        self.assertEqual(self.case("general-line")["points"]["A"][0], -50)
        for key in ("missing", "prism", None, 1):
            with self.subTest(key=key), self.assertRaises(ValueError):
                build_primitive_case(key)


if __name__ == "__main__":
    unittest.main()
