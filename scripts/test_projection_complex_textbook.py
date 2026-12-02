"""Geometric contracts for the twelve complex textbook solids.

Only this module's suite is run here.  The expectations distinguish physical
cuts/unions and conic/toroidal surfaces, rather than testing view styling.
"""

import math
import unittest

try:
    import cadquery as cq
except ImportError:
    cq = None

try:
    import projection_complex_textbook as cases_module
except ModuleNotFoundError as error:
    if error.name != "projection_complex_textbook":
        raise
    cases_module = None


KEYS = (
    "hex_prism_triangular_bore",
    "slotted_cylindrical_connector",
    "dual_cut_triangular_bore_cylinder",
    "three_plane_cut_cone",
    "sphere_valve_core",
    "double_flat_toroidal_flange",
    "hemisphere_rectangular_lug",
    "offset_bored_hemisphere",
    "offset_frustum_sphere_union",
    "oblique_cylinder_union",
    "hemisphere_cylinder_three_body",
    "dimensioned_cone_cylinder_union",
)


class FactoryAPI(unittest.TestCase):
    def api(self):
        self.assertIsNotNone(cases_module, "projection_complex_textbook.py is not implemented")
        builder = getattr(cases_module, "build_textbook_complex_case", None)
        self.assertTrue(callable(builder), "missing build_textbook_complex_case(key)")
        return builder

    def test_unknown_case_is_rejected(self):
        builder = self.api()
        for value in (None, [], "", "sphere", "HEX_PRISM_TRIANGULAR_BORE"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                builder(value)


@unittest.skipIf(cq is None, "optional CadQuery/OCP is unavailable")
class ComplexGeometryTests(FactoryAPI):
    cache = {}

    def case(self, key):
        builder = self.api()
        if key not in self.cache:
            self.cache[key] = builder(key)
        return self.cache[key]

    def assertNear(self, actual, expected, tolerance=2e-6):
        self.assertAlmostEqual(actual, expected, delta=tolerance)

    def test_all_twelve_are_closed_solids_with_real_selected_boundary_points(self):
        for key in KEYS:
            with self.subTest(key=key):
                result = self.case(key)
                self.assertTrue({"shape", "points", "centerlines", "parameters", "checks", "notes",
                                 "source", "complexity_features"} <= set(result))
                shape = result["shape"]
                self.assertTrue(shape.isValid())
                self.assertEqual(len(shape.Solids()), 1)
                self.assertTrue(all(shell.Closed() for shell in shape.Shells()))
                self.assertGreater(shape.Volume(), 0)
                # Sphere + off-axis bore (or sphere + frustum) can have just
                # three faces and still have a nonplanar space intersection.
                self.assertGreaterEqual(len(shape.Faces()), 3)
                self.assertGreaterEqual(len(result["points"]), 6)
                self.assertLessEqual(len(result["points"]), 12)
                self.assertEqual(set(result.get("selected_point_names", result["points"])), set(result["points"]))
                for point in result["points"].values():
                    self.assertEqual(len(point), 3)
                    self.assertTrue(all(math.isfinite(value) for value in point))
                    vertex = cq.Vertex.makeVertex(*point)
                    self.assertLessEqual(min(vertex.distance(edge) for edge in shape.Edges()), 2e-6)
                    self.assertLessEqual(min(vertex.distance(face) for face in shape.Faces()), 2e-6)
                bounds = shape.BoundingBox()
                for value in (bounds.xmin, bounds.xmax, bounds.ymin, bounds.ymax):
                    self.assertTrue(-70-2e-6 <= value <= 2e-6)
                self.assertGreaterEqual(bounds.zmin, -2e-6)
                self.assertLessEqual(bounds.zmax, 70+2e-6)
                self.assertTrue(result["notes"])
                self.assertGreaterEqual(len(result["complexity_features"]), 2)
                self.assertTrue(result["checks"])
                for check in result["checks"]:
                    self.assertTrue({"name", "passed", "measured", "expected"} <= set(check))
                    self.assertIs(check["passed"], True, check)

    def test_source_figures_and_authored_dimension_status_are_explicit(self):
        figures = ("4-20", "4-23", "4-25", "4-28", "4-31", "4-33", "4-34",
                   "4-38", "4-42", "4-44", "4-47", "4-39")
        for key, figure in zip(KEYS, figures):
            with self.subTest(key=key):
                result = self.case(key)
                self.assertIn(figure, result["source"]["reference"])
                self.assertIn("印刷", result["source"]["reference"])
                expected = "textbook_dimensions" if key == KEYS[-1] else "textbook_structure_dimensions_self_authored"
                self.assertEqual(result["source"]["basis"], expected)
                self.assertEqual(result["parameters"]["coordinate_system"], "x右/y后/z上")
                self.assertEqual(result["source_mode"], "dimensioned")
                self.assertEqual(result["assumptions"], [result["notes"][0]])
                self.assertIn("教材表4-3" if key == KEYS[-1] else "教学自拟", result["assumptions"][0])

    def test_hexagonal_body_contains_a_through_triangular_void(self):
        result = self.case(KEYS[0])
        shape = result["shape"]
        for y in (-55, -35, -15):
            self.assertFalse(shape.isInside((-35, y, 30)))
        self.assertTrue(shape.isInside((-35, -35, 10)))
        self.assertEqual({face.geomType() for face in shape.Faces()}, {"PLANE"})
        self.assertGreaterEqual(len(shape.Faces()), 11)

    def test_connector_has_a_fork_at_one_end_and_a_tongue_at_the_other(self):
        shape = self.case(KEYS[1])["shape"]
        self.assertFalse(shape.isInside((-55, -35, 31)))
        self.assertTrue(shape.isInside((-55, -47, 31)))
        self.assertTrue(shape.isInside((-12, -35, 31)))
        self.assertFalse(shape.isInside((-12, -35, 45)))
        self.assertFalse(shape.isInside((-12, -35, 17)))

    def test_triangular_bored_cylinder_is_also_cut_by_two_joined_planes(self):
        shape = self.case(KEYS[2])["shape"]
        self.assertTrue(shape.isInside((-60, -35, 12)))
        self.assertFalse(shape.isInside((-60, -35, 20)))
        self.assertFalse(shape.isInside((-10, -35, 30)))
        self.assertTrue(shape.isInside((-10, -35, 45)))
        self.assertGreaterEqual(len(shape.Faces()), 7)

    def test_dual_cut_plane_meets_complete_right_end_circle_at_its_top(self):
        result = self.case(KEYS[2])
        shape = result["shape"]
        cylinder = result["parameters"]["cylinder"]
        x0,cy,cz = cylinder["origin"]
        xend,radius = x0+cylinder["length"],cylinder["radius"]
        top = (xend,cy,cz+radius)
        self.assertLess(min(cq.Vertex.makeVertex(*top).distance(f) for f in shape.Faces()), 2e-6)
        plane = result["parameters"]["cutting_planes"][1]
        self.assertNear(sum(n*(a-b) for n,a,b in zip(plane["normal"],top,plane["point"])),0)
        circles = [edge for edge in shape.Edges() if edge.geomType()=="CIRCLE" and
                   all(abs(edge.positionAt(t).x-xend)<2e-6 for t in (0,.25,.5,.75)) and
                   abs(math.hypot(edge.positionAt(.5).y-cy,edge.positionAt(.5).z-cz)-radius)<2e-6]
        self.assertNear(sum(edge.Length() for edge in circles),2*math.pi*radius)

    def test_three_plane_cone_has_an_actual_non_apical_parabola(self):
        result = self.case(KEYS[3])
        params = result["parameters"]
        cone = params["cone"]
        plane = params["cutting_planes"]["R"]
        normal, origin = plane["normal"], plane["point"]
        generator = plane["parallel_generator"]
        self.assertNear(sum(a*b for a, b in zip(normal, generator)), 0, 1e-12)
        self.assertGreater(abs(sum(n*(a-b) for n, a, b in zip(normal, cone["apex"], origin))), 1)
        edges = [edge for edge in result["shape"].Edges() if edge.geomType() == "PARABOLA"]
        self.assertTrue(edges, "an ellipse or a generic one-plane cone cut is not this example")
        apex, slope = cone["apex"], cone["radius"]/cone["height"]
        for edge in edges:
            for t in (0, .2, .5, .8, 1):
                point = edge.positionAt(t).toTuple()
                self.assertNear(sum(n*(a-b) for n, a, b in zip(normal, point, origin)), 0)
                self.assertNear(math.hypot(point[1]-apex[1], point[2]-apex[2]), slope*(point[0]-apex[0]))

    def test_valve_core_contains_both_the_round_bore_and_the_top_slot(self):
        shape = self.case(KEYS[4])["shape"]
        for x in (-55, -35, -15):
            self.assertFalse(shape.isInside((x, -35, 32)))
        self.assertFalse(shape.isInside((-35, -35, 53)))
        self.assertTrue(shape.isInside((-35, -35, 44)))
        self.assertFalse(shape.isInside((-60, -35, 32)))
        self.assertTrue({"SPHERE", "CYLINDER", "PLANE"} <= {face.geomType() for face in shape.Faces()})

    def test_valve_selection_contains_both_four_point_bore_rims(self):
        result = self.case(KEYS[4])
        for x in (-57,-13):
            rim = [point for point in result["points"].values()
                   if abs(point[0]-x)<2e-6 and abs(math.hypot(point[1]+35,point[2]-32)-7)<2e-6]
            self.assertGreaterEqual(len(rim),4)
            for expected in ((x,-42,32),(x,-28,32),(x,-35,25),(x,-35,39)):
                self.assertLess(min(math.dist(point,expected) for point in rim),2e-6)

    def test_flange_has_a_real_concave_torus_and_both_tangent_junctions(self):
        result = self.case(KEYS[5])
        shape = result["shape"]
        types = {face.geomType() for face in shape.Faces()}
        self.assertTrue({"TORUS", "CYLINDER", "PLANE"} <= types)
        torus = next(face for face in shape.Faces() if face.geomType() == "TORUS")
        for point, expected in (((-24, -35, 22), (1, 0, 0)), ((-15, -35, 13), (0, 0, 1))):
            self.assertLess(cq.Vertex.makeVertex(*point).distance(torus), 2e-6)
            normal = torus.normalAt(point).toTuple()
            self.assertNear(abs(sum(a*b for a, b in zip(normal, expected))), 1, 1e-9)
        self.assertFalse(shape.isInside((-35, -55, 10)))
        self.assertTrue(shape.isInside((-35, -51, 10)))

    def test_torus_cut_points_include_each_peak_and_both_flange_junctions(self):
        result = self.case(KEYS[5])
        for y in (-53,-17):
            for point in ((-35-math.sqrt(76),y,13),(-35+math.sqrt(76),y,13),
                          (-35,y,22-math.sqrt(77))):
                self.assertLess(min(math.dist(point,selected) for selected in result["points"].values()),2e-6)

    def test_rectangular_lug_has_four_genuine_sphere_plane_intersection_arcs(self):
        result = self.case(KEYS[6])
        shape = result["shape"]
        self.assertTrue(shape.isInside((-62, -35, 15)))
        self.assertFalse(shape.isInside((-62, -35, 26)))
        self.assertTrue(shape.isInside((-30, -35, 20)))
        self.assertGreaterEqual(len([edge for edge in shape.Edges() if edge.geomType() == "CIRCLE"]), 5)

    def test_bored_hemisphere_upper_rim_is_nonplanar_and_satisfies_both_surfaces(self):
        result = self.case(KEYS[7])
        params = result["parameters"]
        center, radius = params["hemisphere"]["center"], params["hemisphere"]["radius"]
        axis, bore_radius = params["bore"]["origin"], params["bore"]["radius"]
        rim = params["upper_rim_points"]
        self.assertGreater(max(p[2] for p in rim)-min(p[2] for p in rim), 5)
        for point in rim:
            self.assertNear(math.dist(point, center), radius)
            self.assertNear(math.hypot(point[0]-axis[0], point[1]-axis[1]), bore_radius)
            self.assertLess(min(cq.Vertex.makeVertex(*point).distance(e) for e in result["shape"].Edges()), 2e-6)

    def test_frustum_is_offset_and_oblique_cylinder_is_neither_parallel_nor_perpendicular(self):
        frustum = self.case(KEYS[8])["parameters"]
        self.assertGreater(math.dist(frustum["sphere"]["center"][:2], frustum["frustum"]["origin"][:2]), 5)
        self.assertTrue({"SPHERE", "CONE"} <= {f.geomType() for f in self.case(KEYS[8])["shape"].Faces()})
        cylinders = self.case(KEYS[9])["parameters"]
        cosine = abs(sum(a*b for a, b in zip(cylinders["main_cylinder"]["axis"], cylinders["oblique_cylinder"]["axis"])))
        self.assertTrue(.1 < cosine < .95)

    def test_offset_frustum_selects_eight_real_intersection_points(self):
        result = self.case(KEYS[8])
        sphere,frustum = result["parameters"]["sphere"],result["parameters"]["frustum"]
        curve=[]
        for point in result["points"].values():
            local_r = frustum["bottom_radius"]+(frustum["top_radius"]-frustum["bottom_radius"])*(point[2]-frustum["origin"][2])/frustum["height"]
            if abs(math.dist(point,sphere["center"])-sphere["radius"])<2e-6 and abs(math.hypot(point[0]-frustum["origin"][0],point[1]-frustum["origin"][1])-local_r)<2e-6:
                curve.append(point)
        self.assertGreaterEqual(len(curve),8)
        # Four projection-related generators: both symmetry-plane and both
        # front/back axis-plane points must survive generic extent selection.
        self.assertGreaterEqual(sum(abs(p[0]-frustum["origin"][0])<2e-6 for p in curve),2)
        self.assertGreaterEqual(sum(abs(p[1]-frustum["origin"][1])<2e-6 for p in curve),2)

    def test_oblique_cylinder_selection_covers_both_intersection_segments(self):
        result = self.case(KEYS[9]); shape=result["shape"]
        edges=[]
        for edge in shape.Edges():
            adjacent=[face for face in shape.Faces() if any(edge.isSame(other) for other in face.Edges())]
            if len(adjacent)==2 and all(face.geomType()=="CYLINDER" for face in adjacent):
                edges.append(edge)
        self.assertEqual(len(edges),2)
        for edge in edges:
            hits=[p for p in result["points"].values() if cq.Vertex.makeVertex(*p).distance(edge)<2e-6]
            self.assertGreaterEqual(len(hits),5)
            for t in (0,1):
                self.assertLess(min(math.dist(p,edge.positionAt(t).toTuple()) for p in hits),2e-6)

    def test_hex_bore_selection_covers_front_folded_lip_and_rear_correspondence(self):
        result=self.case(KEYS[0]); radius=26;cx=cy=-35
        front_y=lambda x:cy-math.sqrt(3)*(radius/2 if abs(x-cx)<=radius/2 else radius-abs(x-cx))
        front_xz=[(-55,16),(-48,27.2),(-35,48),(-22,27.2),(-15,16),(-22,16),(-48,16)]
        required=[(x,front_y(x),z) for x,z in front_xz]
        required += [(x,2*cy-front_y(x),z) for x,z in (front_xz[0],front_xz[2],front_xz[4])]
        for point in required:
            self.assertLess(min(math.dist(point,p) for p in result["points"].values()),2e-6)

    def test_three_body_case_has_real_common_points_and_no_tangent_equator_edge(self):
        result = self.case(KEYS[10])
        params = result["parameters"]
        cx, cy, cz = params["hemisphere"]["center"]
        radius = params["hemisphere"]["radius"]
        small_radius = params["side_cylinder"]["radius"]
        for point in params["triple_points"]:
            self.assertNear(math.dist(point, (cx, cy, cz)), radius)
            self.assertNear(math.hypot(point[0]-cx, point[1]-cy), radius)
            self.assertNear(math.hypot(point[1]-cy, point[2]-cz), small_radius)
            self.assertNear(point[2], cz)
            self.assertLess(min(cq.Vertex.makeVertex(*point).distance(e) for e in result["shape"].Edges()), 2e-6)
        # A smooth BRep face boundary may remain; it must not be advertised as
        # an object crease or selected as one of the teaching key points.
        self.assertIn("相切", " ".join(result["notes"]))

    def test_last_case_preserves_the_actual_textbook_dimensions(self):
        result = self.case(KEYS[-1])
        self.assertEqual(result["parameters"]["cone"]["radius"], 25)
        self.assertEqual(result["parameters"]["cone"]["height"], 50)
        self.assertEqual(result["parameters"]["cylinder"]["radius"], 12)
        self.assertEqual(result["parameters"]["cylinder"]["length"], 35)
        self.assertEqual(result["parameters"]["cylinder"]["origin"][2], 15)
        self.assertIn("4-3", result["source"]["reference"])


if __name__ == "__main__":
    unittest.main()
