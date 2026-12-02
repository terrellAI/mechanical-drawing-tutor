"""Independent geometric assertions for the first twelve solved examples."""

import math
import unittest

try:
    import projection_textbook_ch3_basic as module
except ModuleNotFoundError as error:
    if error.name != "projection_textbook_ch3_basic":
        raise
    module = None


IDS = [f"ch3_ex_{i:02d}" for i in range(1, 13)]


def sub(a, b):
    return [x-y for x, y in zip(a, b)]


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def cross(a, b):
    return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]


def norm(a):
    return math.sqrt(dot(a, a))


def normal(face):
    a, b, c = face["points"][:3]
    raw = cross(sub(b, a), sub(c, a))
    return [x/norm(raw) for x in raw]


class BasicTextbookCases(unittest.TestCase):
    def api(self):
        self.assertIsNotNone(module, "basic chapter-three fixture module is not implemented")
        self.assertTrue(callable(getattr(module, "basic_cases", None)))
        self.assertTrue(callable(getattr(module, "build_basic_case", None)))
        return module

    def case(self, number):
        return self.api().build_basic_case(f"ch3_ex_{number:02d}")

    def assertNear(self, actual, expected, tolerance=1e-8):
        self.assertAlmostEqual(actual, expected, delta=tolerance)

    def assertOnLine(self, p, a, b):
        self.assertLess(norm(cross(sub(p, a), sub(b, a))), 1e-7)

    def assertOnPlane(self, p, face):
        self.assertNear(dot(sub(p, face["points"][0]), normal(face)), 0)

    def test_factory_order_invalid_ids_and_fresh_data(self):
        api = self.api()
        self.assertEqual([case["id"] for case in api.basic_cases()], IDS)
        for invalid in (None, [], "", "ch3_ex_00", "ch3_ex_13"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                api.build_basic_case(invalid)
        first = self.case(1)
        original = first["points"]["A"][0]
        first["points"]["A"][0] = 123456
        self.assertEqual(self.case(1)["points"]["A"][0], original)

    def test_common_schema_geometry_and_delayed_result_dependencies(self):
        required = {"id", "title", "example_number", "source_pages", "source_figures", "known", "goal",
                    "solution_steps", "answer_summary", "parameter_note", "book_numeric_givens", "points",
                    "given_points", "result_points", "lines", "faces", "checks", "point_methods", "views"}
        for number in range(1, 13):
            with self.subTest(example=number):
                case = self.case(number)
                self.assertTrue(required <= set(case))
                self.assertEqual(case["example_number"], f"3-{number}")
                self.assertTrue(case["solution_steps"])
                self.assertTrue(all(isinstance(s, str) and s for s in case["solution_steps"]))
                self.assertIn("自拟", case["parameter_note"])
                self.assertFalse(set(case["given_points"]) & set(case["result_points"]))
                self.assertEqual(set(case["points"]), set(case["given_points"]) | set(case["result_points"]))
                self.assertEqual(set(case["point_methods"]), set(case["result_points"]))
                ids = []
                for point in case["points"].values():
                    self.assertEqual(len(point), 3)
                    self.assertTrue(all(math.isfinite(v) for v in point))
                for group in ("lines", "faces"):
                    for geometry in case[group]:
                        ids.append(geometry["id"])
                        self.assertIn(geometry["role"], ("given", "construction", "solution"))
                        self.assertTrue(geometry["title"])
                        self.assertTrue(geometry["description"])
                        self.assertTrue(all(len(p) == 3 and all(math.isfinite(v) for v in p) for p in geometry["points"]))
                        if group == "lines":
                            self.assertGreater(sum(math.dist(a, b) for a, b in zip(geometry["points"], geometry["points"][1:])), 0)
                        else:
                            self.assertGreaterEqual(len(geometry["points"]), 3)
                            self.assertGreater(norm(cross(sub(geometry["points"][1], geometry["points"][0]), sub(geometry["points"][2], geometry["points"][0]))), 0)
                            self.assertGreater(math.dist(geometry["points"][0], geometry["points"][-1]), 1e-8)
                            for p in geometry["points"]:
                                self.assertOnPlane(p, geometry)
                self.assertEqual(len(ids), len(set(ids)))
                for name, method in case["point_methods"].items():
                    self.assertTrue(method["description"])
                    self.assertTrue(set(method.get("depends_on", [])) <= set(case["points"]))
                    self.assertIn(method["after_line"], {line["id"] for line in case["lines"]})
                for check in case["checks"]:
                    self.assertTrue({"name", "measured", "expected", "passed"} <= set(check))
                    self.assertIs(check["passed"], True, check)
                self.assertEqual(case["views"], ["front", "top", "left"] if number == 3 else ["front", "top"])

    def test_01_internal_division_and_parallel_auxiliary(self):
        case = self.case(1)
        a, b, c = [case["points"][n] for n in "ABC"]
        self.assertOnLine(c, a, b)
        self.assertNear(math.dist(a, c)/math.dist(c, b), 1.5)
        for index in range(3):
            self.assertNear(c[index], .4*a[index]+.6*b[index])
        lines = {line["id"]: line for line in case["lines"]}
        p = lines["division_parallel"]["points"]
        q = lines["division_diagonal"]["points"]
        self.assertLess(norm(cross(sub(p[-1], p[0]), sub(q[-1], q[0]))), 1e-8)

    def test_02_true_length_two_angles_and_physical_direction(self):
        case = self.case(2)
        a, b = [case["points"][n] for n in "AB"]
        d = sub(b, a)
        length = norm(d)
        self.assertNear(length, 40)
        self.assertNear(math.degrees(math.asin(abs(d[2])/length)), 30)
        self.assertNear(math.degrees(math.asin(abs(d[1])/length)), 45)
        self.assertGreater(d[0], 0)
        self.assertGreater(d[1], 0)
        self.assertLess(d[2], 0)
        self.assertEqual(case["given_points"], ["A"])
        self.assertEqual(case["result_points"], ["B"])

    def test_02_diameter_circle_and_inscribed_right_triangles_are_drawn(self):
        case = self.case(2)
        lines = {line["id"]: line for line in case["lines"]}
        self.assertIn("length_diameter_circle", lines)
        p, q = lines["length_diameter"]["points"]
        center = [(x+y)/2 for x, y in zip(p, q)]
        self.assertNear(math.dist(p, q), 40)
        for sample in lines["length_diameter_circle"]["points"]:
            self.assertNear(sample[2], 0)
            self.assertNear(math.dist(center, sample), 20)
        for angle, prefix in ((30, "alpha"), (45, "beta")):
            start, foot = lines[f"{prefix}_projection_chord"]["points"]
            other_foot, end = lines[f"{prefix}_difference_chord"]["points"]
            self.assertEqual(start, p); self.assertEqual(end, q); self.assertEqual(foot, other_foot)
            self.assertNear(dot(sub(p, foot), sub(q, foot)), 0)
            self.assertNear(math.dist(p, foot), 40*math.cos(math.radians(angle)))
            self.assertNear(math.dist(q, foot), 40*math.sin(math.radians(angle)))
        b = case["points"]["B"]
        arc = lines["top_projection_length_arc"]["points"]
        self.assertTrue(any(math.dist(sample, [b[0], b[1], 0]) < 1e-8 for sample in arc))

    def test_03_side_parallel_lines_need_real_third_view_or_equivalent(self):
        case = self.case(3)
        a, b, c, d = [case["points"][n] for n in "ABCD"]
        self.assertNear(a[0], b[0]); self.assertNear(c[0], d[0])
        self.assertNotEqual(a[0], c[0])
        self.assertLess(norm(cross(sub(b, a), sub(d, c))), 1e-8)
        self.assertTrue({"third_view_parallel", "diagonal_coplanarity", "directed_projection_ratio"} <= {ch["name"] for ch in case["checks"]})

    def test_04_front_crossing_is_two_different_depth_points(self):
        case = self.case(4)
        p = case["points"]
        self.assertOnLine(p["E"], p["A"], p["B"])
        self.assertOnLine(p["F"], p["C"], p["D"])
        self.assertNear(p["E"][0], p["F"][0]); self.assertNear(p["E"][2], p["F"][2])
        self.assertGreater(abs(p["E"][1]-p["F"][1]), 1)
        triple = dot(sub(p["C"], p["A"]), cross(sub(p["B"], p["A"]), sub(p["D"], p["C"])))
        self.assertGreater(abs(triple), 1)
        self.assertIn("异面", case["answer_summary"])

    def test_05_horizontal_transversal_hits_three_lines_and_6mm_front_plane(self):
        p = self.case(5)["points"]
        for target, a, b in (("M", "A", "B"), ("S", "C", "D"), ("T", "E", "F")):
            self.assertOnLine(p[target], p[a], p[b])
            self.assertOnLine(p[target], p["M"], p["N"])
            self.assertNear(p[target][2], p["N"][2])
        self.assertNear(p["N"][1], -6)

    def test_06_point_to_front_parallel_line_uses_spatial_distance(self):
        p = self.case(6)["points"]
        self.assertOnLine(p["D"], p["A"], p["B"])
        self.assertNear(dot(sub(p["C"], p["D"]), sub(p["B"], p["A"])), 0)
        self.assertNear(p["A"][1], p["B"][1])
        self.assertNear(math.dist(p["C"], p["D"]), math.sqrt(481))
        self.assertGreater(math.dist(p["C"], p["D"]), math.hypot(p["C"][0]-p["D"][0], p["C"][2]-p["D"][2]))

    def test_06_true_distance_is_a_planar_H_construction(self):
        case = self.case(6); p = case["points"]
        lines = {line["id"]: line for line in case["lines"]}
        self.assertIn("distance_true_hypotenuse", lines)
        d0, c0 = lines["distance_H_projection"]["points"]
        start, folded = lines["distance_folded_height"]["points"]
        end, returned = lines["distance_true_hypotenuse"]["points"]
        self.assertEqual(c0, start); self.assertEqual(folded, end); self.assertEqual(d0, returned)
        self.assertEqual(d0, [p["D"][0], p["D"][1], 0])
        self.assertEqual(c0, [p["C"][0], p["C"][1], 0])
        self.assertTrue(all(point[2] == 0 for point in (d0, c0, folded)))
        self.assertNear(dot(sub(d0, c0), sub(folded, c0)), 0)
        self.assertNear(math.dist(c0, folded), abs(p["C"][2]-p["D"][2]))
        self.assertNear(math.dist(d0, folded), math.dist(p["C"], p["D"]))

    def test_07_common_normal_is_horizontal_and_minimal(self):
        p = self.case(7)["points"]
        self.assertOnLine(p["E"], p["A"], p["B"]); self.assertOnLine(p["F"], p["C"], p["D"])
        ef = sub(p["F"], p["E"])
        d1, d2 = sub(p["B"], p["A"]), sub(p["D"], p["C"])
        self.assertNear(dot(ef, d1), 0); self.assertNear(dot(ef, d2), 0)
        self.assertNear(ef[2], 0)
        expected = abs(dot(sub(p["C"], p["A"]), cross(d1, d2)))/norm(cross(d1, d2))
        self.assertNear(norm(ef), expected)

    def test_08_membership_has_a_shared_intersection_on_the_opposite_edge(self):
        case = self.case(8); p = case["points"]
        self.assertOnPlane(p["D"], case["faces"][0])
        self.assertOnLine(p["E"], p["B"], p["C"])
        self.assertOnLine(p["E"], p["A"], p["D"])
        self.assertIn("在平面", case["answer_summary"])

    def test_09_both_prescribed_plane_distances_and_plane_membership(self):
        case = self.case(9); p = case["points"]
        self.assertNear(p["K"][2], 10); self.assertNear(p["K"][1], -15)
        self.assertOnPlane(p["K"], case["faces"][0])
        self.assertOnLine(p["E"], p["A"], p["B"]); self.assertOnLine(p["F"], p["C"], p["D"])
        self.assertNear(p["E"][2], 10); self.assertNear(p["F"][2], 10)
        self.assertOnLine(p["K"], p["E"], p["F"])

    def test_10_all_three_subquestions_and_two_45_degree_planes(self):
        case = self.case(10); p = case["points"]
        faces = {f["id"]: f for f in case["faces"]}
        self.assertEqual(set(faces), {"plane_P", "plane_Q", "plane_R", "plane_S"})
        self.assertOnPlane(p["A"], faces["plane_P"])
        self.assertNear(abs(normal(faces["plane_P"])[1]), 1)
        for name in ("plane_Q", "plane_R"):
            self.assertOnPlane(p["B"], faces[name])
            n = normal(faces[name]); self.assertNear(n[1], 0)
            self.assertNear(math.degrees(math.acos(abs(n[2]))), 45)
            self.assertIn("子问b", faces[name]["title"])
        self.assertGreater(norm(cross(normal(faces["plane_Q"]), normal(faces["plane_R"]))), .9)
        self.assertOnPlane(p["C"], faces["plane_S"]); self.assertOnPlane(p["D"], faces["plane_S"])
        self.assertNear(normal(faces["plane_S"])[2], 0)

    def test_11_both_requested_planes_preserve_the_specific_parallelism(self):
        case = self.case(11); p = case["points"]
        faces = {f["id"]: f for f in case["faces"]}
        for name in ("plane_P", "plane_Q"):
            self.assertOnPlane(p["A"], faces[name])
        n_p, n_q, n_given = [normal(faces[name]) for name in ("plane_P", "plane_Q", "plane_DEFG")]
        self.assertNear(n_p[1], 0)
        self.assertNear(dot(n_p, sub(p["C"], p["B"])), 0)
        self.assertGreater(abs(dot(n_p, sub(p["B"], p["A"]))), 1)
        self.assertNear(abs(dot(n_q, n_given)), 1)
        self.assertNear(n_q[2], 0)
        self.assertGreater(abs(dot(n_q, sub(p["D"], p["A"]))), 1)

    def test_12_normal_to_front_perpendicular_plane_has_true_front_length(self):
        case = self.case(12); p = case["points"]
        face = case["faces"][0]; n = normal(face)
        self.assertNear(n[1], 0)
        self.assertOnPlane(p["F"], face)
        af = sub(p["F"], p["A"])
        self.assertLess(norm(cross(af, n)), 1e-8)
        self.assertNear(p["F"][1], p["A"][1])
        self.assertNear(norm(af), math.hypot(af[0], af[2]))
        self.assertNear(norm(af), math.sqrt(136))


if __name__ == "__main__":
    unittest.main()
