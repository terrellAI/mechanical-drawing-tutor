"""Independent numerical contracts for textbook pp. 101–111 plane changes.

Figures 3-67–3-70 on pp. 112–115 rotate the object instead; they are not
silently relabelled as changes of projection plane by this numerical kernel.
"""

import json
import math
import unittest

try:
    import projection_plane_change as pc
except ModuleNotFoundError as exc:
    if exc.name != "projection_plane_change":
        raise
    pc = None


def add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def mul(k, a):
    return tuple(k * x for x in a)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def unit(a):
    return mul(1 / math.sqrt(dot(a, a)), a)


def signed_area(a, b, c):
    v, w = sub(b, a), sub(c, a)
    return (v[0] * w[1] - v[1] * w[0]) / 2


class PlaneChangeTests(unittest.TestCase):
    A = (-50.0, -40.0, 5.0)
    B = (-38.0, -24.0, 53.0)
    Q = (-44.4, -44.2, 0.0)
    T = (0.6, 0.8, 0.0)

    def setUp(self):
        self.assertIsNotNone(pc, "projection-plane-change kernel is not implemented")

    def assertVector(self, actual, expected, places=8):
        self.assertEqual(len(actual), len(expected))
        for a, b in zip(actual, expected):
            self.assertAlmostEqual(a, b, places=places)

    def first_change(self, extra=None):
        points = {"A": self.A, "B": self.B, **(extra or {})}
        return pc.change_plane(pc.standard_system("VH"), points, keep="H",
                               new_name="V1", axis_point=self.Q,
                               axis_direction=self.T, unfold_sign=1)

    def collapse_line(self, extra=None):
        points = {"A": self.A, "B": self.B, **(extra or {})}
        first = self.first_change(extra)
        frame = first.system.planes["V1"]
        q2 = add(frame.origin, add(mul(8, frame.u), mul(12, frame.v)))
        plane = pc.line_normal_plane(first.system, "V1", self.A, self.B,
                                     new_name="H2", axis_point=q2)
        second = pc.change_plane(first.system, points, keep="V1",
                                 new_plane=plane, unfold_sign=-1)
        return first, second

    def test_standard_vh_and_vw_keep_existing_world_conventions(self):
        vh, vw = pc.standard_system("VH"), pc.standard_system("VW")
        self.assertVector(vh.project("V", self.A), (-50, -5))
        self.assertVector(vh.project("H", self.A), (-50, 40))
        self.assertVector(vw.project("V", self.A), (-50, -5))
        self.assertVector(vw.project("W", self.A), (40, -5))
        self.assertVector(vh.planes["H"].normal, (0, 0, 1))
        self.assertVector(vh.planes["V"].normal, (0, -1, 0))
        self.assertVector(vw.planes["W"].normal, (1, 0, 0))

    def test_case22_transfers_absolute_5_and_53_not_0_and_48(self):
        result = self.first_change()
        a, b = result.points["A"], result.points["B"]
        self.assertAlmostEqual(a["signed_transfer_distance"], 5)
        self.assertAlmostEqual(b["signed_transfer_distance"], 53)
        self.assertAlmostEqual(a["replaced_axis_signed_distance"], -5)
        self.assertAlmostEqual(b["replaced_axis_signed_distance"], -53)
        self.assertVector(a["old_axis_foot_2d"], (-50, 0))
        self.assertVector(b["old_axis_foot_2d"], (-38, 0))
        self.assertVector(a["new_axis_foot_2d"], (-44.4, 44.2))
        self.assertVector(b["new_axis_foot_2d"], (-32.4, 28.2))
        self.assertVector(a["new_2d"], (-40.4, 47.2))
        self.assertVector(b["new_2d"], (10, 60))
        self.assertVector(a["projection_3d"], (-44.4, -44.2, 5))
        self.assertVector(b["projection_3d"], (-32.4, -28.2, 53))
        self.assertAlmostEqual(math.dist(a["new_2d"], b["new_2d"]), 52)
        t2 = result.new_axis["direction_2d"]
        d2 = sub(b["new_2d"], a["new_2d"])
        self.assertAlmostEqual(dot(d2, t2), 20)
        self.assertAlmostEqual(math.degrees(math.acos(dot(d2, t2) / 52)),
                               67.38013505195957)
        self.assertTrue(a["opposite_sides"])
        self.assertTrue(b["opposite_sides"])
        self.assertTrue(all(item["passed"] for item in result.invariants), result.invariants)

    def test_new_axis_is_actual_intersection_at_zero_height(self):
        result = self.first_change()
        self.assertVector(result.new_axis["point_3d"], self.Q)
        self.assertVector(result.new_axis["direction_3d"], self.T)
        self.assertVector(result.new_axis["point_2d"], (-44.4, 44.2))
        self.assertVector(result.new_axis["direction_2d"], (0.6, -0.8))
        for station in (-120, 0, 83):
            p = add(self.Q, mul(station, self.T))
            for name in ("H", "V1"):
                self.assertAlmostEqual(result.system.planes[name].signed_distance(p), 0)
        self.assertVector(result.new_plane.normal, (0.8, -0.6, 0))
        self.assertEqual(result.new_plane.origin[2], 0)

    def test_projection_rays_are_normal_and_retained_projection_never_moves(self):
        before = pc.standard_system("VH")
        result = self.first_change()
        for name, p in {"A": self.A, "B": self.B}.items():
            item = result.points[name]
            self.assertVector(item["retained_2d"], before.project("H", p))
            self.assertVector(result.system.project("H", p), before.project("H", p))
            ray = sub(item["projection_ray_3d"][1], item["projection_ray_3d"][0])
            self.assertAlmostEqual(dot(ray, result.new_plane.u), 0)
            self.assertAlmostEqual(dot(ray, result.new_plane.v), 0)
            self.assertAlmostEqual(result.new_plane.signed_distance(item["projection_3d"]), 0)

    def test_v_retained_uses_depth_and_vw_w_retained_uses_lateral_distance(self):
        for pair, keep, new_name, expected in (
            ("VH", "V", "H1", (40, 24)),
            ("VW", "W", "V1", (-50, -38)),
        ):
            with self.subTest(pair=pair):
                initial = pc.standard_system(pair)
                plane = pc.line_parallel_plane(initial, keep, self.A, self.B,
                                               new_name=new_name)
                result = pc.change_plane(initial, {"A": self.A, "B": self.B},
                                         keep=keep, new_plane=plane)
                for key, value in zip(("A", "B"), expected):
                    self.assertAlmostEqual(result.points[key]["signed_transfer_distance"], value)
                self.assertAlmostEqual(math.dist(result.points["A"]["new_2d"],
                                                result.points["B"]["new_2d"]), 52)

    def test_two_changes_make_general_line_true_length_then_point(self):
        first, second = self.collapse_line()
        self.assertAlmostEqual(math.dist(first.points["A"]["new_2d"],
                                        first.points["B"]["new_2d"]), 52)
        self.assertVector(second.points["A"]["new_2d"], second.points["B"]["new_2d"])
        self.assertEqual(second.system.generation, 2)
        for key in ("A", "B"):
            self.assertVector(second.points[key]["retained_2d"], first.points[key]["new_2d"])
            self.assertAlmostEqual(second.points[key]["signed_transfer_distance"], -7)
            self.assertNotAlmostEqual(second.points[key]["signed_transfer_distance"],
                                      first.points[key]["signed_transfer_distance"])
        self.assertTrue(all(item["passed"] for item in second.invariants), second.invariants)

    def test_two_rounds_with_rotated_bases_and_nonzero_spatial_and_paper_origins(self):
        rotation_axis, angle = unit((2, 3, 5)), 0.67

        def rotate(p):
            return add(add(mul(math.cos(angle), p),
                           mul(math.sin(angle), cross(rotation_axis, p))),
                       mul((1 - math.cos(angle)) * dot(rotation_axis, p), rotation_axis))

        translation, paper = (17, -23, 11), (140, -83)
        axis2, across2 = (0.8, 0.6), (-0.6, 0.8)
        world = lambda p: add(rotate(p), translation)
        sheet = lambda p: add(paper, add(mul(p[0], axis2), mul(p[1], across2)))
        h = pc.PlaneFrame("Hr", world((0, 0, 0)), rotate((1, 0, 0)), rotate((0, 1, 0)))
        v = pc.PlaneFrame("Vr", world((0, 0, 0)), rotate((1, 0, 0)), rotate((0, 0, 1)))
        system = pc.make_system(h, v, axis_point=translation,
                                axis_direction=rotate((1, 0, 0)),
                                sheet_origin=paper, sheet_axis=axis2, unfold_sign=-1)
        points = {"A": world(self.A), "B": world(self.B)}
        first = pc.change_plane(system, points, keep="Hr", new_name="Vr1",
                                axis_point=world(self.Q), axis_direction=rotate(self.T),
                                unfold_sign=1)
        self.assertVector(first.points["A"]["new_2d"], sheet((-40.4, 47.2)))
        self.assertVector(first.points["B"]["new_2d"], sheet((10, 60)))
        plane = first.new_plane
        origin2 = add(plane.origin, add(mul(19, plane.u), mul(-8, plane.v)))
        next_plane = pc.line_normal_plane(first.system, "Vr1", points["A"], points["B"],
                                          new_name="Hr2", axis_point=origin2)
        second = pc.change_plane(first.system, points, keep="Vr1", new_plane=next_plane,
                                 unfold_sign=1)
        self.assertVector(second.points["A"]["new_2d"], second.points["B"]["new_2d"])
        for key, p in points.items():
            self.assertAlmostEqual(second.points[key]["signed_transfer_distance"], -7)
            self.assertNotAlmostEqual(p[2], -7)
            restored = pc.reconstruct_point(second.system, {
                "Vr1": second.points[key]["retained_2d"],
                "Hr2": second.points[key]["new_2d"],
            })
            self.assertVector(restored, p)

    def test_general_plane_edge_on_then_true_shape_preserves_every_edge_and_area(self):
        c = (-12, -49, 21)
        points = {"A": self.A, "B": self.B, "C": c}
        polygon = list(points.values())
        system = pc.standard_system("VH")
        edge_plane = pc.plane_edge_on_plane(system, "H", polygon,
                                           new_name="V1", axis_point=(8, -3, 0))
        first = pc.change_plane(system, points, keep="H", new_plane=edge_plane)
        self.assertAlmostEqual(signed_area(*(first.points[k]["new_2d"] for k in points)), 0)
        true_plane = pc.plane_true_shape_plane(first.system, "V1", polygon,
                                              new_name="H2", axis_point=edge_plane.origin)
        second = pc.change_plane(first.system, points, keep="V1", new_plane=true_plane)
        for a, b in (("A", "B"), ("B", "C"), ("C", "A")):
            self.assertAlmostEqual(math.dist(points[a], points[b]),
                                   math.dist(second.points[a]["new_2d"], second.points[b]["new_2d"]))
        area3 = math.sqrt(dot(cross(sub(self.B, self.A), sub(c, self.A)),
                                  cross(sub(self.B, self.A), sub(c, self.A)))) / 2
        area2 = abs(signed_area(*(second.points[k]["new_2d"] for k in points)))
        self.assertAlmostEqual(area3, area2)

    def test_inverse_change_recovers_original_views_and_an_unseen_constructed_point(self):
        first, second = self.collapse_line()
        points = {"A": self.A, "B": self.B, "D": (-7.25, 13.5, -4.75)}
        for p in points.values():
            inverse2 = pc.inverse_change(second, second.system.project("V1", p),
                                          second.system.project("H2", p))
            self.assertVector(inverse2["point_3d"], p)
            self.assertVector(inverse2["replaced_2d"], first.system.project("H", p))
            inverse1 = pc.inverse_change(first, inverse2["replaced_2d"],
                                          inverse2["retained_2d"])
            self.assertVector(inverse1["point_3d"], p)
            self.assertVector(inverse1["replaced_2d"], pc.standard_system("VH").project("V", p))

    def test_point_line_distance_in_collapsed_view_and_inverse_perpendicular_foot(self):
        m = (-30, -8, 35)
        _, second = self.collapse_line({"M": m})
        a2, m2 = second.points["A"]["new_2d"], second.points["M"]["new_2d"]
        d = sub(self.B, self.A)
        foot = add(self.A, mul(dot(sub(m, self.A), d) / dot(d, d), d))
        self.assertAlmostEqual(math.dist(a2, m2), math.dist(m, foot))
        ar, br, mr = (second.points[k]["retained_2d"] for k in ("A", "B", "M"))
        dr = sub(br, ar)
        kr = add(ar, mul(dot(sub(mr, ar), dr) / dot(dr, dr), dr))
        reconstructed = pc.reconstruct_point(second.system, {"V1": kr, "H2": a2})
        self.assertVector(reconstructed, foot)

    def test_point_plane_distance_edge_view_and_inverse_foot_fig_3_64(self):
        a, b, c, m = (-20, -15, 7), (12, -11, 23), (-8, 18, 17), (9, 4, 48)
        points = {"A": a, "B": b, "C": c, "M": m}
        system = pc.standard_system("VH")
        plane = pc.plane_edge_on_plane(system, "H", [a, b, c], new_name="V1")
        result = pc.change_plane(system, points, keep="H", new_plane=plane)
        a2, b2, m2 = (result.points[k]["new_2d"] for k in ("A", "B", "M"))
        edge = sub(b2, a2)
        k2 = add(a2, mul(dot(sub(m2, a2), edge) / dot(edge, edge), edge))
        normal = unit(cross(sub(b, a), sub(c, a)))
        foot = sub(m, mul(dot(sub(m, a), normal), normal))
        self.assertAlmostEqual(math.dist(m2, k2), math.dist(m, foot))
        axis2 = result.new_axis["direction_2d"]
        kr = add(result.points["M"]["retained_2d"], mul(dot(sub(k2, m2), axis2), axis2))
        self.assertVector(pc.reconstruct_point(result.system, {"H": kr, "V1": k2}), foot)

    def test_skew_line_distance_survives_two_changes_and_inverse_construction(self):
        c, d = (-5, -12, 9), (-25, 18, 24)
        _, result = self.collapse_line({"C": c, "D": d})
        a2, c2, d2 = (result.points[k]["new_2d"] for k in ("A", "C", "D"))
        cd2 = sub(d2, c2)
        fraction = dot(sub(a2, c2), cd2) / dot(cd2, cd2)
        n2 = add(c2, mul(fraction, cd2))
        common_normal = cross(sub(self.B, self.A), sub(d, c))
        expected = abs(dot(sub(c, self.A), common_normal)) / math.sqrt(dot(common_normal, common_normal))
        self.assertAlmostEqual(math.dist(a2, n2), expected)
        cr, dr = (result.points[k]["retained_2d"] for k in ("C", "D"))
        nr = add(cr, mul(fraction, sub(dr, cr)))
        self.assertVector(pc.reconstruct_point(result.system, {"V1": nr, "H2": n2}),
                          add(c, mul(fraction, sub(d, c))))

    def test_dihedral_after_shared_edge_collapses_matches_60_degrees_fig_3_65(self):
        along = unit(sub(self.B, self.A))
        e = unit(cross(along, (0, 0, 1)))
        f = cross(along, e)
        c = add(self.A, add(mul(10, e), mul(3, along)))
        d = add(self.A, add(mul(20, add(mul(0.5, e), mul(math.sqrt(3) / 2, f))), mul(5, along)))
        _, result = self.collapse_line({"C": c, "D": d})
        apex = result.points["A"]["new_2d"]
        v = unit(sub(result.points["C"]["new_2d"], apex))
        w = unit(sub(result.points["D"]["new_2d"], apex))
        self.assertAlmostEqual(math.degrees(math.acos(dot(v, w))), 60)

    def test_signed_points_use_one_uniform_fold_without_absolute_value_cheat(self):
        result = pc.change_plane(pc.standard_system("VH"),
                                 {"P": (-50, -40, 5), "N": (-50, -40, -53)},
                                 keep="H", new_name="V1", axis_point=self.Q,
                                 axis_direction=self.T, unfold_sign=1)
        self.assertAlmostEqual(result.points["N"]["signed_transfer_distance"], -53)
        self.assertAlmostEqual(result.points["N"]["new_axis_signed_distance"], -53)
        self.assertTrue(result.points["P"]["opposite_sides"])
        self.assertFalse(result.points["N"]["opposite_sides"])
        self.assertAlmostEqual(math.dist(result.points["P"]["new_2d"],
                                        result.points["N"]["new_2d"]), 58)

    def test_auto_fold_is_global_and_reports_when_both_sides_are_impossible(self):
        result = self.first_change()
        auto = pc.change_plane(pc.standard_system("VH"), {"A": self.A, "B": self.B},
                               keep="H", new_name="V1", axis_point=self.Q,
                               axis_direction=self.T)
        self.assertEqual(auto.unfold_sign, 1)
        self.assertEqual(auto.points, result.points)
        mixed = pc.change_plane(pc.standard_system("VH"),
                                {"P": (-50, -40, 5), "N": (-50, -40, -53)},
                                keep="H", new_name="V1", axis_point=self.Q,
                                axis_direction=self.T)
        self.assertEqual(mixed.unfold_sign, 1)
        self.assertFalse(mixed.all_opposite_sides)

    def test_serializable_stable_schema_and_system_round_trip(self):
        result = self.first_change()
        payload = json.loads(json.dumps(result.to_dict(), allow_nan=False))
        self.assertEqual(payload, result.as_dict())
        for key in ("retained_2d", "replaced_2d", "new_2d", "old_axis_foot_2d",
                    "new_axis_foot_2d", "signed_transfer_distance", "projection_3d"):
            self.assertIn(key, payload["points"]["A"])
        for axis in ("old_axis", "new_axis"):
            for key in ("point_2d", "direction_2d", "point_3d", "direction_3d"):
                self.assertIn(key, payload[axis])
        restored = pc.ProjectionSystem.from_dict(payload["system"])
        self.assertVector(restored.project("V1", self.B), (10, 60))
        values = pc.project_points(restored, {"B": self.B})
        self.assertVector(values["B"]["V1"]["projection_2d"], (10, 60))
        self.assertVector(values["B"]["V1"]["projection_3d"], (-32.4, -28.2, 53))

    def test_explicit_new_plane_and_axis_route_are_identical(self):
        result = self.first_change()
        explicit = pc.change_plane(pc.standard_system("VH"), {"A": self.A, "B": self.B},
                                   keep="H", new_plane=result.new_plane, unfold_sign=1)
        for key in ("A", "B"):
            self.assertVector(explicit.points[key]["new_2d"], result.points[key]["new_2d"])
            self.assertVector(explicit.points[key]["projection_3d"], result.points[key]["projection_3d"])

    def test_frame_origins_need_not_be_on_shared_axis(self):
        h = pc.PlaneFrame("H", (2, 3, 7), (1, 0, 0), (0, 1, 0))
        v = pc.PlaneFrame("V", (4, -8, 9), (1, 0, 0), (0, 0, 1))
        system = pc.make_system(h, v, axis_point=(6, -8, 7), sheet_origin=(100, 200))
        p = (13, -19, 31)
        self.assertVector(pc.reconstruct_point(system, {name: system.project(name, p)
                                                        for name in system.planes}), p)
        plane = pc.line_parallel_plane(system, "H", p, (20, -11, 51), new_name="V1")
        result = pc.change_plane(system, {"P": p}, keep="H", new_plane=plane)
        self.assertAlmostEqual(result.points["P"]["signed_transfer_distance"], 24)

    def test_invalid_axis_plane_and_nonfinite_input_are_rejected(self):
        system = pc.standard_system("VH")
        kwargs = dict(keep="H", new_name="V1", axis_point=self.Q, axis_direction=self.T)
        invalid = [
            {"axis_point": (-44.4, -44.2, 5)},
            {"axis_direction": (0, 0, 0)},
            {"axis_direction": (0.6, 0.8, 0.01)},
            {"axis_direction": (float("nan"), 0, 0)},
            {"axis_point": (float("inf"), 0, 0)},
            {"unfold_sign": 0},
            {"new_name": "H"},
            {"keep": "missing"},
        ]
        for overwrite in invalid:
            with self.subTest(overwrite=overwrite), self.assertRaises(ValueError):
                pc.change_plane(system, {"A": self.A}, **{**kwargs, **overwrite})
        for p in ((float("nan"), 0, 0), (0, float("inf"), 0), (1, 2), (True, 0, 0)):
            with self.subTest(p=p), self.assertRaises(ValueError):
                pc.change_plane(system, {"P": p}, **kwargs)
        parallel = pc.PlaneFrame("bad", (0, 0, 4), (1, 0, 0), (0, 1, 0))
        oblique = pc.PlaneFrame.from_normal("bad", (0, 0, 0), (0, 1, 1))
        for plane in (parallel, oblique):
            with self.subTest(normal=plane.normal), self.assertRaises(ValueError):
                pc.change_plane(system, {"A": self.A}, keep="H", new_plane=plane)

    def test_degenerate_helpers_and_invalid_system_are_rejected(self):
        system = pc.standard_system("VH")
        with self.assertRaises(ValueError):
            pc.line_parallel_plane(system, "H", self.A, self.A, new_name="V1")
        with self.assertRaises(ValueError):
            pc.line_parallel_plane(system, "H", (0, 0, 2), (0, 0, 5), new_name="V1")
        with self.assertRaises(ValueError):
            pc.line_normal_plane(system, "H", self.A, self.B, new_name="V1")
        with self.assertRaises(ValueError):
            pc.plane_true_shape_plane(system, "H", [self.A, self.B, (-12, -49, 21)], new_name="V1")
        for polygon in ([(0, 0, 0), (1, 0, 0), (2, 0, 0)],
                        [(0, 0, 0), (1, 0, 0), (0, 1, 1), (1, 1, 0)]):
            with self.assertRaises(ValueError):
                pc.plane_edge_on_plane(system, "H", polygon, new_name="V1")
        with self.assertRaises(ValueError):
            pc.PlaneFrame("bad", (0, 0, 0), (1, 0, 0), (1, 1, 0))
        with self.assertRaises(ValueError):
            pc.make_system(system.planes["H"], system.planes["H"])
        with self.assertRaises(ValueError):
            pc.standard_system("HW")

    def test_reconstruction_rejects_inconsistent_correspondence(self):
        system = pc.standard_system("VH")
        with self.assertRaises(ValueError):
            pc.reconstruct_point(system, {"V": (-50, -5), "H": (-49, 40)})
        with self.assertRaises(ValueError):
            pc.reconstruct_point(system, {"V": (-50, -5)})
        with self.assertRaises(ValueError):
            pc.reconstruct_point(system, {"V": (-50, -5), "H": (float("nan"), 40)})

    def test_mutated_serialized_system_cannot_silently_break_isometry(self):
        payload = self.first_change().system.to_dict()
        payload["charts"]["V1"]["u_2d"] = [2, 0]
        with self.assertRaises(ValueError):
            pc.ProjectionSystem.from_dict(payload)


if __name__ == "__main__":
    unittest.main()
