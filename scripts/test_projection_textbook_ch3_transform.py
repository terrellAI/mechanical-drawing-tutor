"""Textbook source and independent geometry checks for pp. 101–115."""

import json
import math
import unittest

from projection_plane_change import ProjectionSystem, reconstruct_point, standard_system

try:
    import projection_textbook_ch3_transform as fixtures
except ModuleNotFoundError as exc:
    if exc.name != "projection_textbook_ch3_transform":
        raise
    fixtures = None


def sub(a, b):
    return [x - y for x, y in zip(a, b)]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0]]


def area(points):
    n = cross(sub(points[1], points[0]), sub(points[2], points[0]))
    return math.sqrt(dot(n, n)) / 2


def signed_area2(a, b, c):
    u, v = sub(b, a), sub(c, a)
    return (u[0] * v[1] - u[1] * v[0]) / 2


class TransformFixtureTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(fixtures, "textbook transformation fixtures are not implemented")

    def case(self, identifier):
        return fixtures.build_transform_case(identifier)

    def assertPoint(self, actual, expected, places=7):
        self.assertEqual(len(actual), len(expected))
        for a, b in zip(actual, expected):
            self.assertAlmostEqual(a, b, places=places)

    def test_exact_catalog_27_and_source_figure_coverage_without_duplicate_examples(self):
        cases = fixtures.transform_cases()
        self.assertEqual(len(cases), 27)
        ids = {c["id"] for c in cases}
        expected = {f"ch3_ex_{n}" for n in range(13, 24)}
        expected |= {"ch3_fig_3_51a", "ch3_fig_3_51b", "ch3_fig_3_52", "ch3_fig_3_56",
                     "ch3_fig_3_57", "ch3_fig_3_58", "ch3_fig_3_59", "ch3_fig_3_62", "ch3_fig_3_67"}
        expected |= {f"ch3_fig_3_63{letter}" for letter in "abcdefg"}
        self.assertEqual(ids, expected)
        figures = {figure.rstrip("abcdefg") for c in cases for figure in c["source_figures"]}
        self.assertEqual(figures, {f"3-{n}" for n in range(51, 71)})
        self.assertEqual({c["example_number"] for c in cases if c["example_number"]},
                         {f"3-{n}" for n in range(13, 24)})
        self.assertEqual(sum(c["method_category"] == "plane_change" for c in cases), 15)
        self.assertEqual(sum(c["method_category"] == "rotation" for c in cases), 5)
        self.assertEqual(sum(c["category"] == "direct_metric_illustration" for c in cases), 7)

    def test_common_schema_real_checks_json_and_strict_known_result_partition(self):
        required = {"id", "title", "example_number", "source_pages", "source_figures", "known",
                    "goal", "solution_steps", "answer_summary", "parameter_note", "book_numeric_givens",
                    "points", "given_points", "result_points", "lines", "faces", "checks",
                    "initial_system", "segments"}
        for case in fixtures.transform_cases():
            with self.subTest(case=case["id"]):
                self.assertTrue(required <= set(case))
                self.assertTrue(all(isinstance(s, str) and s for s in case["solution_steps"]))
                self.assertTrue(all(isinstance(page, int) for page in case["source_pages"]))
                self.assertIn("自拟", case["parameter_note"])
                self.assertFalse(set(case["given_points"]) & set(case["result_points"]))
                self.assertTrue(set(case["given_points"] + case["result_points"]) <= set(case["points"]))
                self.assertTrue(case["checks"])
                for check in case["checks"]:
                    self.assertIs(check["passed"], True, check)
                    self.assertIn("measured", check)
                    self.assertIn("expected", check)
                for kind in ("lines", "faces"):
                    identifiers = [item["id"] for item in case[kind]]
                    self.assertEqual(len(set(identifiers)), len(identifiers))
                    for item in case[kind]:
                        self.assertIn(item["role"], ("given", "construction", "solution"))
                        self.assertTrue({"title", "description", "points"} <= set(item))
                        self.assertTrue(all(len(p) == 3 for p in item["points"]))
                self.assertTrue(all(a in case["points"] and b in case["points"]
                                    for a, b in case["segments"]))
                json.dumps(case, ensure_ascii=False, allow_nan=False)

    def test_case52_retains_original_5_53_absolute_heights_and_correct_unfolding(self):
        case = self.case("ch3_fig_3_52")
        change = case["plane_changes"][0]
        self.assertPoint(change["new_axis"]["point_3d"], (-44.4, -44.2, 0))
        self.assertAlmostEqual(change["points"]["A"]["signed_transfer_distance"], 5)
        self.assertAlmostEqual(change["points"]["B"]["signed_transfer_distance"], 53)
        self.assertPoint(change["points"]["A"]["new_2d"], (-40.4, 47.2))
        self.assertPoint(change["points"]["B"]["new_2d"], (10, 60))
        self.assertAlmostEqual(case["measurements"]["true_length"], 52)

    def test_13_keeps_v_14_keeps_w_and_neither_transfers_world_height(self):
        for number, keep in ((13, "V"), (14, "W")):
            case = self.case(f"ch3_ex_{number}")
            change = case["plane_changes"][0]
            self.assertEqual(change["retained_name"], keep)
            for name in ("A", "B"):
                p = case["points"][name]
                expected = -p[1] if keep == "V" else p[0]
                self.assertAlmostEqual(change["points"][name]["signed_transfer_distance"], expected)
        self.assertEqual(self.case("ch3_ex_14")["initial_system"], "VW")

    def test_15_partial_known_front_only_preserves_literal_45_and_behind_branch(self):
        case = self.case("ch3_ex_15")
        self.assertEqual(case["given_points"], ["A"])
        self.assertIn("B", case["result_points"])
        self.assertEqual(set(case["given_projections"]["H"]), {"A"})
        self.assertEqual(set(case["given_projections"]["V"]), {"A", "B"})
        self.assertTrue(case["partial_givens"])
        a, b = case["points"]["A"], case["points"]["B"]
        self.assertGreater(b[1], a[1])
        self.assertAlmostEqual(math.degrees(math.asin(abs(b[1] - a[1]) / math.dist(a, b))), 45)
        self.assertIn({"name": "beta", "value": 45, "unit": "degree"}, case["book_numeric_givens"])
        self.assertEqual(len(case["branches"]), 2)
        self.assertEqual(sum(branch["accepted"] for branch in case["branches"]), 1)
        self.assertTrue(case["inverse_transforms"])

    def test_56_parallel_line_one_change_and_57_general_line_two_changes(self):
        first = self.case("ch3_fig_3_56")
        self.assertEqual(first["points"]["A"][1], first["points"]["B"][1])
        self.assertEqual(len(first["plane_changes"]), 1)
        second = self.case("ch3_fig_3_57")
        self.assertEqual(len(second["plane_changes"]), 2)
        for case in (first, second):
            result = case["plane_changes"][-1]["points"]
            self.assertPoint(result["A"]["new_2d"], result["B"]["new_2d"])
        old, new = second["plane_changes"]
        self.assertNotEqual(new["points"]["B"]["signed_transfer_distance"],
                            old["points"]["B"]["signed_transfer_distance"])

    def test_58_level_line_is_in_face_and_connects_vertex_a_to_edge_bc(self):
        case = self.case("ch3_fig_3_58")
        a, b, c, d = (case["points"][key] for key in ("A", "B", "C", "D"))
        self.assertAlmostEqual(a[2], d[2])
        self.assertAlmostEqual(math.dist(b, d) + math.dist(d, c), math.dist(b, c))
        result = case["plane_changes"][0]["points"]
        self.assertPoint(result["A"]["new_2d"], result["D"]["new_2d"])
        self.assertAlmostEqual(signed_area2(*(result[k]["new_2d"] for k in "ABC")), 0)

    def test_51a_is_upright_right_triangle_and_59_16_62_show_actual_true_shape(self):
        upright = self.case("ch3_fig_3_51a")
        a, b, c = (upright["points"][key] for key in "ABC")
        self.assertPoint(a[:2], c[:2])
        self.assertAlmostEqual(b[2], c[2])
        self.assertAlmostEqual(dot(sub(a, c), sub(b, c)), 0)
        for identifier in ("ch3_fig_3_51a", "ch3_fig_3_59", "ch3_ex_16", "ch3_fig_3_62"):
            case = self.case(identifier)
            new = case["plane_changes"][-1]["points"]
            for a, b in (("A", "B"), ("B", "C"), ("C", "A")):
                self.assertAlmostEqual(math.dist(new[a]["new_2d"], new[b]["new_2d"]),
                                       math.dist(case["points"][a], case["points"][b]))
            self.assertAlmostEqual(abs(signed_area2(*(new[k]["new_2d"] for k in "ABC"))),
                                   area([case["points"][k] for k in "ABC"]))
        self.assertEqual(self.case("ch3_ex_16")["initial_system"], "VW")
        self.assertEqual(len(self.case("ch3_fig_3_62")["plane_changes"]), 2)

    def test_17_equilateral_branch_uses_front_half_plane_not_global_minimum_y(self):
        case = self.case("ch3_ex_17")
        a, b, c = (case["points"][key] for key in "ABC")
        self.assertEqual(set(case["given_points"]), {"A", "B"})
        self.assertAlmostEqual(math.dist(a, b), math.dist(a, c))
        self.assertAlmostEqual(math.dist(a, b), math.dist(b, c))
        normal = cross(sub(b, a), sub(c, a))
        self.assertAlmostEqual(normal[1], 0)
        midpoint = [(x + y) / 2 for x, y in zip(a, b)]
        self.assertLess(c[1], midpoint[1])
        self.assertGreater(c[1], min(a[1], b[1]), "fixture must catch the overstrong global-y test")
        self.assertEqual(len(case["branches"]), 2)
        self.assertEqual(sum(branch["accepted"] for branch in case["branches"]), 1)
        self.assertTrue(case["inverse_transforms"])

    def test_18_matches_book_keep_v_front_parallel_be_and_inverse_perpendicular_foot(self):
        case = self.case("ch3_ex_18")
        p = case["points"]
        result = case["plane_changes"][0]
        self.assertEqual(result["retained_name"], "V")
        self.assertEqual(result["new_name"], "H1")
        self.assertAlmostEqual(p["B"][1], p["E"][1])
        self.assertAlmostEqual(math.dist(p["C"], p["E"]) + math.dist(p["E"], p["D"]),
                               math.dist(p["C"], p["D"]))
        normal = cross(sub(p["C"], p["B"]), sub(p["D"], p["B"]))
        ak = sub(p["A"], p["K"])
        self.assertAlmostEqual(dot(sub(p["K"], p["B"]), normal), 0, places=6)
        self.assertAlmostEqual(math.sqrt(dot(cross(ak, normal), cross(ak, normal))), 0, places=6)
        self.assertAlmostEqual(math.dist(result["points"]["A"]["new_2d"],
                                        result["points"]["K"]["new_2d"]), math.dist(p["A"], p["K"]))
        self.assertTrue(case["inverse_transforms"])

    def test_19_is_four_trapezoid_hopper_and_retains_obtuse_interior_dihedral(self):
        case = self.case("ch3_ex_19")
        given_faces = [face for face in case["faces"] if face["role"] == "given"]
        self.assertEqual(len(given_faces), 4)
        for face in given_faces:
            a, b, c, d = face["points"]
            normal = cross(sub(b, a), sub(c, a))
            self.assertAlmostEqual(dot(normal, sub(d, a)), 0)
            self.assertAlmostEqual(math.sqrt(dot(cross(sub(a, d), sub(b, c)),
                                                cross(sub(a, d), sub(b, c)))), 0)
        final = case["plane_changes"][-1]["points"]
        self.assertPoint(final["C"]["new_2d"], final["D"]["new_2d"])
        self.assertGreater(case["measurements"]["dihedral_degrees"], 90)
        self.assertLess(case["measurements"]["supplement_degrees"], 90)

    def test_20_preserves_10_20_finite_triangle_filter_and_two_inverse_stages(self):
        case = self.case("ch3_ex_20")
        p = case["points"]
        self.assertAlmostEqual(p["C"][2], 0)
        self.assertAlmostEqual(p["D"][2], 10)
        self.assertAlmostEqual(math.dist(p["C"], p["D"]), 20)
        self.assertEqual({(item["value"], item["unit"]) for item in case["book_numeric_givens"]},
                         {(10, "mm"), (20, "mm")})
        self.assertEqual(len(case["plane_changes"]), 2)
        self.assertEqual(len(case["branches"]), 2)
        self.assertEqual(sum(b["accepted"] for b in case["branches"]), 1)
        rejected = next(b for b in case["branches"] if not b["accepted"])
        self.assertGreater(rejected["parameter"], 1)
        self.assertLess(min(rejected["barycentric"]), 0)
        accepted = next(b for b in case["branches"] if b["accepted"])
        self.assertTrue(all(v > 0 for v in accepted["barycentric"]))
        self.assertEqual({r["from_generation"] for r in case["inverse_transforms"]}, {1, 2})
        first = case["plane_changes"][0]["points"]
        self.assertPoint(first["E"]["new_2d"], first["F"]["new_2d"])

    def test_20_solver_zero_tangent_two_solutions_and_boundary_policy_without_changing_literals(self):
        for depth, expected in ((40, 0), (2 * math.sqrt(300), 1), (10, 2)):
            with self.subTest(depth=depth):
                result = fixtures.solve_triangle_height_distance(
                    (-50, depth, 20), (50, depth, 20), (0, 0, 0), height=10, radius=20)
                self.assertEqual(len(result["solutions"]), expected)
                for point in result["solutions"]:
                    self.assertAlmostEqual(point[2], 10)
                    self.assertAlmostEqual(math.dist(point, (0, 0, 0)), 20)
        half_width = 2 * math.sqrt(275)
        triangle = ((-half_width, 10, 20), (half_width, 10, 20), (0, 0, 0))
        strict = fixtures.solve_triangle_height_distance(*triangle, height=10, radius=20)
        closed = fixtures.solve_triangle_height_distance(*triangle, height=10, radius=20, strict_inside=False)
        self.assertEqual(len(strict["solutions"]), 0)
        self.assertEqual(len(closed["solutions"]), 2)
        with self.assertRaises(ValueError):
            fixtures.solve_triangle_height_distance((0, 0, 10), (2, 0, 10), (0, 3, 10))
        with self.assertRaises(ValueError):
            fixtures.solve_triangle_height_distance((0, 0, 0), (1, 1, 1), (2, 2, 2))

    def test_63_are_seven_zero_change_special_positions(self):
        for letter in "abcdefg":
            case = self.case(f"ch3_fig_3_63{letter}")
            self.assertEqual(case["category"], "direct_metric_illustration")
            self.assertEqual(case["plane_changes"], [])
            self.assertNotIn("rotation", case)
            self.assertIsNone(case["example_number"])
        p = self.case("ch3_fig_3_63b")["points"]
        self.assertPoint(p["A"][:2], p["B"][:2])
        self.assertEqual(p["M"][2], p["K"][2])
        p = self.case("ch3_fig_3_63c")["points"]
        kn = sub(p["N"], p["K"])
        self.assertAlmostEqual(kn[2], 0)
        self.assertAlmostEqual(dot(kn, sub(p["D"], p["C"])), 0)
        self.assertAlmostEqual(dot(kn, sub(p["B"], p["A"])), 0)
        self.assertGreater(self.case("ch3_fig_3_63e")["measurements"]["angle_degrees"], 90)
        self.assertGreater(self.case("ch3_fig_3_63g")["measurements"]["dihedral_degrees"], 90)

    def test_all_rotations_use_fixed_planes_true_space_arcs_and_one_rigid_matrix_per_branch(self):
        for case in fixtures.transform_cases():
            if case["method_category"] != "rotation":
                continue
            with self.subTest(case=case["id"]):
                self.assertEqual(case["plane_changes"], [])
                rotation = case["rotation"]
                self.assertTrue(rotation["projection_planes_fixed"])
                source = {name: case["points"][name] for name in case["given_points"]}
                self.assertEqual(len(rotation["branches"]), 2)
                for branch in rotation["branches"]:
                    matrix = branch["matrix"]
                    self.assertAlmostEqual(dot(matrix[0], cross(matrix[1], matrix[2])), 1)
                    for i in range(3):
                        for j in range(3):
                            self.assertAlmostEqual(dot(matrix[i], matrix[j]), float(i == j))
                    for a in source:
                        for b in source:
                            self.assertAlmostEqual(math.dist(source[a], source[b]),
                                                   math.dist(branch["points"][a], branch["points"][b]))
                    for arc in branch["arcs"]:
                        self.assertPoint(arc["points"][0], source[arc["point_name"]])
                        self.assertPoint(arc["points"][-1], branch["points"][arc["point_name"]])
                        for point in arc["points"]:
                            self.assertAlmostEqual(math.dist(point, arc["center"]), arc["radius"])
                            self.assertAlmostEqual(dot(sub(point, arc["center"]), rotation["axis_direction"]), 0)
                self.assertNotIn("camera", rotation)

    def test_rotation_21_axis_y_22_axis_z_and_23_axis_x_with_shared_branch(self):
        for number, direction, invariant_index in ((21, (0, 1, 0), 1),
                                                   (22, (0, 0, 1), 2),
                                                   (23, (1, 0, 0), 0)):
            case = self.case(f"ch3_ex_{number}")
            self.assertPoint(case["rotation"]["axis_direction"], direction)
            for branch in case["rotation"]["branches"]:
                for name in case["given_points"]:
                    self.assertAlmostEqual(case["points"][name][invariant_index],
                                           branch["points"][name][invariant_index])
        case = self.case("ch3_ex_23")
        p = case["points"]
        self.assertEqual(case["initial_system"], "VW")
        self.assertAlmostEqual(p["B1"][2], 20)
        self.assertAlmostEqual(p["C1"][2], 10)
        self.assertAlmostEqual(p["A"][1], p["B1"][1])
        self.assertAlmostEqual(p["A"][1], p["C1"][1])
        self.assertAlmostEqual(area([p[k] for k in ("A", "B1", "C1")]), 475)

    def test_all_serialized_changes_reconstruct_the_same_named_world_points(self):
        for case in fixtures.transform_cases():
            for change in case["plane_changes"]:
                current = ProjectionSystem.from_dict(change["system"])
                for name, record in change["points"].items():
                    with self.subTest(case=case["id"], generation=current.generation, point=name):
                        world = reconstruct_point(current, {
                            change["retained_name"]: record["retained_2d"],
                            change["new_name"]: record["new_2d"],
                        })
                        self.assertPoint(world, case["points"][name])

    def test_inverse_questions_construct_answers_in_new_system_before_old_view_reveal(self):
        for number in (15, 17, 18, 20):
            case = self.case(f"ch3_ex_{number}")
            results = set(case["result_points"])
            self.assertFalse(results & set(case["forward_points"]))
            sequence = case["construction_sequence"]
            paper = {item["id"]: item for item in case["paper_constructions"]}
            for event in sequence:
                if event["kind"] == "plane_change":
                    self.assertFalse(results & set(event["point_names"]))
                elif event["kind"] == "paper":
                    self.assertIn(event["id"], paper)
            inverse_positions = [i for i, event in enumerate(sequence) if event["kind"] == "inverse_change"]
            result_mark = next(i for i, event in enumerate(sequence)
                               if event["kind"] == "paper" and paper[event["id"]].get("point_name") in results)
            self.assertLess(result_mark, min(inverse_positions))
            for i, event in enumerate(sequence):
                if event["kind"] == "point" and event["id"] in results:
                    self.assertGreater(i, max(inverse_positions))
                if event["kind"] == "line" and event["id"] in case["result_lines"]:
                    self.assertGreater(i, max(inverse_positions))

    def test_inverse_paper_paths_are_explicitly_separate_from_real_spatial_footpoints(self):
        projector = next(p for p in self.case("ch3_ex_15")["paper_constructions"]
                         if p["id"] == "b-front-projector")
        self.assertTrue(projector["paper_only"])
        for number in (15, 17, 18, 20):
            case = self.case(f"ch3_ex_{number}")
            for inverse in case["inverse_transforms"]:
                self.assertTrue(inverse["paper_paths_are_unfolded"])
                change = case["plane_changes"][inverse["from_generation"] - 1]
                current = ProjectionSystem.from_dict(change["system"])
                old = ProjectionSystem.from_dict(change["previous_system"])
                real = inverse["spatial_points"]
                p = real["point_3d"]
                self.assertPoint(real["retained_projection_3d"], current.project_3d(change["retained_name"], p))
                self.assertPoint(real["new_projection_3d"], current.project_3d(change["new_name"], p))
                self.assertPoint(real["previous_projection_3d"], old.project_3d(change["replaced_name"], p))
                for kind in ("new_to_retained", "new_axis_distance", "retained_to_previous", "old_axis_distance"):
                    self.assertEqual(len(inverse["paper_paths"][kind]), 2)
                    self.assertTrue(all(len(point) == 2 for point in inverse["paper_paths"][kind]))

    def test_drawn_rotation_axis_contains_all_actual_circle_centers(self):
        for case in fixtures.transform_cases():
            if case["method_category"] != "rotation":
                continue
            axis = next(line for line in case["lines"] if line["id"] == "rotation-axis")["points"]
            a, b = axis
            for branch in case["rotation"]["branches"]:
                for arc in branch["arcs"]:
                    with self.subTest(case=case["id"], point=arc["point_name"]):
                        self.assertAlmostEqual(math.dist(a, arc["center"]) + math.dist(arc["center"], b), math.dist(a, b))

    def test_builder_returns_fresh_data_and_unknown_ids_fail(self):
        a = self.case("ch3_ex_13")
        a["points"]["A"][0] = 999
        self.assertNotEqual(self.case("ch3_ex_13")["points"]["A"][0], 999)
        with self.assertRaises(ValueError):
            self.case("ch3_ex_999")


if __name__ == "__main__":
    unittest.main()
