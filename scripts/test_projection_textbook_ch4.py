"""Independent semantic/geometry tests for every fully solved chapter-4 task."""
import math
import unittest

import cadquery as cq

from projection_textbook_ch4 import CASE_IDS, build_textbook_ch4_case, list_textbook_ch4_specs


class ChapterFourFixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = {key: build_textbook_ch4_case(key) for key in CASE_IDS}

    def case(self, suffix):
        return self.cases['ch4-' + suffix]

    def test_all_29_source_tasks_and_real_solids(self):
        specs = list_textbook_ch4_specs()
        self.assertEqual(len(specs), 29)
        self.assertEqual(len(set(CASE_IDS)), 29)
        self.assertEqual(sum(s['category'] == 'numbered' for s in specs), 17)
        for key, c in self.cases.items():
            with self.subTest(key=key):
                self.assertTrue(c['shape'].isValid())
                self.assertEqual(len(c['shape'].Solids()), 1)
                self.assertTrue(all(s.Closed() for s in c['shape'].Shells()))
                self.assertGreater(c['shape'].Volume(tol=1e-9), 1)
                self.assertTrue(c['checks'])
                self.assertTrue(all(q['passed'] for q in c['checks']), [q for q in c['checks'] if not q['passed']])

    def test_answers_not_initially_exposed_and_steps_reference_real_geometry(self):
        for key, c in self.cases.items():
            with self.subTest(key=key):
                self.assertFalse(set(c['given_points']) & set(c['result_points']))
                self.assertTrue(c['given_views'])
                self.assertTrue(c['solution_views'])
                self.assertTrue(c['sequence'])
                line_ids = {line['id'] for line in c['lines']}
                revealed = set()
                for step in c['sequence']:
                    self.assertTrue(set(step['point_ids']) <= set(c['points']))
                    self.assertTrue(set(step['line_ids']) <= line_ids)
                    revealed.update(step['point_ids'])
                self.assertTrue(set(c['result_points']) <= revealed)
                self.assertTrue(c['construction_lines'])
                for name in c['result_points']:
                    self.assertIn(name, c['point_methods'])
                    self.assertIn(name, c['derived_points'])
                for view, projection in c['given_projections'].items():
                    for name in projection:
                        self.assertIn(view, c['initial_point_views'].get(name, []))
                self.assertNotEqual(c['solution_views'], ['left'], 'every task must retain its real target')

    def test_result_points_lie_on_final_finite_surface_and_intersections_on_edges(self):
        for key, c in self.cases.items():
            with self.subTest(key=key):
                for name in c['result_points']:
                    v = cq.Vertex.makeVertex(*c['points'][name])
                    self.assertLess(min(v.distance(f) for f in c['shape'].Faces()), 3e-6, name)
                for line in c['solution_lines']:
                    if line.get('boundary_curve'):
                        for p in line['points'][::max(1, len(line['points'])//8)]:
                            self.assertLess(min(cq.Vertex.makeVertex(*p).distance(e) for e in c['shape'].Edges()), 3e-6, line['id'])

    def test_point_cases_have_correct_depth_branch_and_actual_surface_constructions(self):
        for suffix, names, known in [('fig-4-3', ['F','G'], 'V'), ('fig-4-4',['D','E'],'H'),
                                    ('fig-4-9',['A','B'],'V'), ('fig-4-11',['A'],'V'),
                                    ('fig-4-12',['A'],'V'), ('fig-4-13',['E','F','G','H'],'V')]:
            c = self.case(suffix)
            for name in names:
                self.assertEqual(c['initial_point_views'][name], [known])
                self.assertNotIn(name, c['given_points'])
            for line in c['construction_lines']:
                if line.get('surface_scope') == 'original':
                    for p in line['points'][::max(1,len(line['points'])//8)]:
                        self.assertLess(min(cq.Vertex.makeVertex(*p).distance(f) for f in c['original_shape'].Faces()), 3e-6)
        c = self.case('fig-4-9')
        a,b = c['points']['A'],c['points']['B']
        self.assertEqual(a[0], b[0]); self.assertEqual(a[2], b[2])
        self.assertLess(a[1], -35); self.assertGreater(b[1], -35)
        self.assertLess(a[0], -35)
        c = self.case('fig-4-13')
        ys = [c['points'][n][1] for n in 'EFGH']
        self.assertEqual(ys, sorted(ys)); self.assertEqual(len(set(ys)), 4)
        self.assertEqual(len({(c['points'][n][0],c['points'][n][2]) for n in 'EFGH'}),1)

    def test_pyramid_three_methods_and_cone_two_methods_recover_same_point(self):
        for suffix, name, count in [('fig-4-4','D',3), ('fig-4-11','A',2)]:
            c = self.case(suffix)
            branches = c['method_branches']
            self.assertEqual(len(branches), count)
            for branch in branches:
                self.assertLess(math.dist(branch['result_point'], c['points'][name]), 1e-9)
                self.assertTrue(branch['construction_line_ids'])

    def test_oblique_prism_surface_polyline_visibility(self):
        c=self.case('ex-4-1')
        self.assertEqual(c['surface_mark_visibility']['PQ'], {'front': True,'top': True,'left': True})
        self.assertEqual(c['surface_mark_visibility']['QR'], {'front': True,'top': False,'left': False})
        self.assertLess(c['points']['P'][2], c['points']['Q'][2])

    def test_shared_visible_endpoint_does_not_expose_hidden_interval(self):
        c=self.case('ex-4-1')
        qr=next(line for line in c['solution_lines'] if line['id']=='QR')
        for view in ['top','left']:
            self.assertEqual(qr['visibility_runs'][view],[dict(start=0,end=20,visible=False)])
        # Every open interval belongs to BEFC; its outward normal has negative
        # dot product with both the top and left viewing directions.
        p=c['points']; a,b,d=p['E'],p['F'],p['B']
        u=[b[i]-a[i] for i in range(3)];v=[d[i]-a[i] for i in range(3)]
        n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
        self.assertLess(n[2],0);self.assertGreater(n[0],0)
        for midpoint in qr['visibility_segment_midpoints']:
            self.assertAlmostEqual(sum(n[i]*(midpoint[i]-a[i]) for i in range(3)),0,7)
            self.assertGreater(math.dist(midpoint,p['Q']),0)

    def test_capsule_mark_has_real_visibility_transition_and_closed_path(self):
        c=self.case('ex-4-2')
        self.assertEqual(c['surface_path_order'], list('ABCDEFGA'))
        for name in ['III','IV']:
            self.assertAlmostEqual(c['points'][name][2], 28)
        self.assertEqual(c['surface_mark_visibility']['FE']['left'], False)
        self.assertTrue(any(not run['visible'] for line in c['solution_lines'] for run in line.get('visibility_runs',{}).get('top',[])))

    def test_curved_visibility_intervals_use_true_surface_midpoints_and_exact_events(self):
        c=self.case('ex-4-2')
        for line in c['solution_lines']:
            mids=line['visibility_segment_midpoints']
            self.assertEqual(len(mids),len(line['points'])-1)
            for p in mids:
                self.assertLess(min(cq.Vertex.makeVertex(*p).distance(f) for f in c['shape'].Faces()),3e-6,line['id'])
        for line_id,name in [('GF','III'),('DE','IV')]:
            line=next(l for l in c['solution_lines'] if l['id']==line_id)
            index=next(i for i,p in enumerate(line['points']) if math.dist(p,c['points'][name])<1e-9)
            self.assertEqual(line['visibility_runs']['top'],[
                dict(start=0,end=index,visible=True),dict(start=index,end=len(line['points'])-1,visible=False)])

    def test_initial_shape_and_known_traces_retain_exact_question_givens(self):
        for c in self.cases.values():
            self.assertEqual(set(c['given_shape_by_view']),set(c['given_views']))
            self.assertTrue(set(c['given_shape_by_view'].values())<={'final','original'})
        self.assertEqual(self.case('ex-4-7')['given_shape_by_view']['top'],'original')
        self.assertEqual(self.case('ex-4-4')['given_shape_by_view']['top'],'final')
        self.assertEqual(len(self.case('fig-4-20')['original_shape'].Solids()),1)
        for suffix,view in [('ex-4-6','top'),('fig-4-16','front'),('ex-4-10','left')]:
            c=self.case(suffix)
            self.assertTrue(any(view in l.get('views',[]) for l in c['given_lines']),suffix)
        self.assertEqual(self.case('ex-4-1')['initial_line_views']['QR'],['front'])
        self.assertEqual(self.case('ex-4-2')['initial_line_views']['GF'],['front'])

    def test_partial_givens_mask_only_the_missing_source_regions(self):
        expected={'ex-4-4':{'front','top'},'ex-4-14':{'front'},'ex-4-15':{'front','top'},
                  'ex-4-16':{'front'},'ex-4-17':{'front','top'}}
        for key,c in self.cases.items():
            suffix=key.removeprefix('ch4-')
            masks=c['given_solution_mask_paths']
            self.assertEqual(set(masks),expected.get(suffix,set()),suffix)
            for view,paths in masks.items():
                self.assertEqual(c['given_shape_by_view'][view],'final')
                for path in paths:
                    self.assertTrue(path['source_basis'])
                    self.assertGreater(len(path['points']),1)
                    for p in path['points'][::max(1,len(path['points'])//6)]:
                        self.assertLess(min(cq.Vertex.makeVertex(*p).distance(f) for f in c['shape'].Faces()),3e-6)
        c=self.case('ex-4-4');masks=c['given_solution_mask_paths']
        self.assertTrue(all(p[0]<=-43+1e-8 for item in masks['front'] for p in item['points']))
        self.assertTrue(all(p[0]>=-25-1e-8 for item in masks['top'] for p in item['points']))
        self.assertTrue(any(item['kind']=='view_contour' for item in masks['top']))
        c=self.case('ex-4-17')
        self.assertEqual([x['source_line_id'] for x in c['given_solution_mask_paths']['top']],['upper-sphere-circle'])
        self.assertEqual(set(x['source_line_id'] for x in c['given_solution_mask_paths']['front']),
                         {'upper-sphere-circle','lower-cylinder-curve'})

    def test_constructions_and_point_locations_precede_solution_connection(self):
        for key,c in self.cases.items():
            with self.subTest(key=key):
                roles={l['id']:l['role'] for l in c['lines']}
                solved=False;revealed=set()
                for step in c['sequence']:
                    is_solution=any(roles[i]=='solution' for i in step['line_ids'])
                    if is_solution:
                        self.assertTrue(set(c['result_points'])<=revealed)
                        solved=True
                    elif step['line_ids']:
                        self.assertFalse(solved)
                    revealed.update(step['point_ids'])
                self.assertEqual(c['construction_sequence'],c['sequence'])

    def test_connector_is_cut_tongue_not_small_coaxial_cylinder(self):
        s=self.case('ex-4-4')['shape']
        self.assertFalse(s.isInside((-55,-35,28),1e-7))
        self.assertTrue(s.isInside((-55,-50,28),1e-7))
        self.assertTrue(s.isInside((-10,-53,28),1e-7), 'wide y tongue remains')
        self.assertFalse(s.isInside((-10,-35,44),1e-7))
        self.assertFalse(s.isInside((-10,-35,12),1e-7))

    def test_dual_cut_keeps_rising_roof_and_triangular_through_void(self):
        c=self.case('ex-4-5');s=c['shape']
        self.assertFalse(s.isInside((-62,-35,25),1e-7))
        self.assertTrue(s.isInside((-10,-35,46),1e-7))
        self.assertFalse(s.isInside((-10,-35,28),1e-7))
        for n in 'ABC':
            x,y,z=c['points'][n]
            self.assertAlmostEqual(z,15+(35/52)*(x+57),9)

    def test_cone_hyperbola_is_bounded_and_cylindrical_accumulation_is_not_used(self):
        c=self.case('ex-4-6')
        for line in c['solution_lines']:
            if line['id']=='hyperbola':
                for x,y,z in line['points']:
                    self.assertAlmostEqual(y,-47,9)
                    self.assertAlmostEqual(math.hypot(x+35,y+35),24*(1-z/48),9)
                    self.assertGreaterEqual(z,-1e-9)
        self.assertAlmostEqual(c['points']['C'][2],24,9)
        self.assertAlmostEqual(c['points']['A'][2],0,9)
        self.assertAlmostEqual(c['points']['E'][2],0,9)

    def test_true_shape_cases_use_actual_new_planes(self):
        for suffix in ['ex-4-7','fig-4-16','fig-4-17']:
            c=self.case(suffix)
            self.assertTrue(c['plane_changes'])
            ch=c['plane_changes'][0]
            self.assertEqual(ch['retained_name'],'V')
            coords=c['true_shape']['points_2d']; pts=c['points']
            names=list(coords)
            for a,b in zip(names,names[1:]+names[:1]):
                self.assertAlmostEqual(math.dist(coords[a],coords[b]),math.dist(pts[a],pts[b]),7)

    def test_true_shape_retains_complete_curve_and_paper_coordinates(self):
        for suffix in ['ex-4-7','fig-4-16','fig-4-17']:
            c=self.case(suffix);curves=c['true_shape']['curves']
            self.assertTrue(curves,suffix)
            for curve in curves:
                self.assertEqual(len(curve['points_2d']),len(curve['points_3d']))
                self.assertTrue(curve['closed'])
                for i in range(0,len(curve['points_3d'])-1,max(1,len(curve['points_3d'])//10)):
                    self.assertAlmostEqual(math.dist(curve['points_2d'][i],curve['points_2d'][i+1]),
                                           math.dist(curve['points_3d'][i],curve['points_3d'][i+1]),7)
        self.assertGreater(len(self.case('ex-4-7')['true_shape']['curves'][0]['points_2d']),90)

    def test_three_plane_cone_has_correct_step_and_parabola(self):
        c=self.case('ex-4-8');s=c['shape']
        self.assertFalse(s.isInside((-60,-35,30),1e-7))
        self.assertTrue(s.isInside((-20,-35,35),1e-7))
        self.assertFalse(s.isInside((-30,-35,35),1e-7))
        self.assertTrue(s.isInside((-30,-35,20),1e-7))
        self.assertTrue(any(e.geomType()=='PARABOLA' for e in s.Edges()))
        for p in next(l for l in c['solution_lines'] if l['id']=='R-parabola')['points']:
            x,y,z=p
            self.assertAlmostEqual(x,-45+(y+35)**2/12.8,8)
            self.assertAlmostEqual(z,30+.4*(x+25),8)

    def test_sphere_cut_tangent_events_are_on_equator(self):
        c=self.case('ex-4-9')
        for n in ['E','F']:
            x,y,z=c['points'][n]
            self.assertAlmostEqual(z,28,9)
            self.assertAlmostEqual(x,-35-5/.6,9)
            self.assertAlmostEqual(math.hypot(x+35,y+35),25,8)

    def test_sphere_valve_has_two_flats_a_bore_and_a_separate_through_slot(self):
        s=self.case('ex-4-10')['shape']
        for p in [(-35,-35,28),(-35,-35,49),(-60,-35,28),(-10,-35,28)]:
            self.assertFalse(s.isInside(p,1e-7),p)
        self.assertTrue(s.isInside((-35,-35,40),1e-7))
        for y in [-47,-35,-23]:
            self.assertFalse(s.isInside((-35,y,47),1e-7))

    def test_toroidal_example_has_no_annular_platform_from_previous_illustration(self):
        c=self.case('ex-4-11');s=c['shape']
        self.assertTrue(any(f.geomType()=='TORUS' for f in s.Faces()))
        self.assertAlmostEqual(c['parameters']['torus_major_radius'],c['parameters']['lower_radius'])
        self.assertAlmostEqual(c['points']['D'][2],12,8)
        for p in [c['points']['B'],c['points']['F']]:
            self.assertAlmostEqual(p[2],8,8)
            self.assertAlmostEqual(math.hypot(p[0]+35,p[1]+35),30,8)

    def test_latitude_constructions_only_locate_points_at_that_height(self):
        for suffix in ['ex-4-11','ex-4-12']:
            c=self.case(suffix)
            for line in c['construction_lines']:
                if line['method'] not in ['torus_latitude','horizontal_sphere_circle','join_circle','base_circle']:
                    continue
                height=line['points'][0][2]
                for name in line['point_names']:
                    self.assertAlmostEqual(c['points'][name][2],height,8,(suffix,line['id'],name))

    def test_hemisphere_lug_has_four_joining_arcs_and_offset_hole_has_two_rims(self):
        c=self.case('ex-4-12')
        self.assertEqual(len(c['intersection_components']),4)
        c=self.case('ex-4-13')
        self.assertEqual(len(c['intersection_components']),2)
        self.assertGreater(max(c['points'][n][2] for n in 'ABCDEFGH')-min(c['points'][n][2] for n in 'ABCDEFGH'),10)
        self.assertFalse(c['shape'].isInside((-44,-35,5),1e-7))

    def test_dimensioned_cone_cylinder_and_tangent_helpers_are_not_false_extrema(self):
        c=self.case('ex-4-14')
        p=c['parameters'];self.assertEqual((p['cone_radius'],p['cone_height'],p['cylinder_radius'],p['cylinder_length'],p['axis_height']),(25,50,12,35,15))
        self.assertEqual(len(c['book_numeric_givens']),5)
        self.assertNotAlmostEqual(c['points']['E'][0],c['points']['Xmax_front'][0],4)
        for n in c['result_points']:
            x,y,z=c['points'][n]
            self.assertAlmostEqual((y+35)**2+(z-15)**2,144,7)
            self.assertAlmostEqual(math.hypot(x+30,y+35),25*(1-z/50),7)

    def test_frustum_sphere_is_offset_and_auxiliary_circles_recover_points(self):
        c=self.case('ex-4-15')
        self.assertEqual(c['parameters']['axis_xy'],[-42,-35])
        for n in c['result_points']:
            x,y,z=c['points'][n]
            self.assertAlmostEqual(math.dist([x,y,z],[-30,-35,28]),25,7)
            self.assertAlmostEqual(math.hypot(x+42,y+35),11-4*(z-28)/37,7)
        self.assertTrue(any(l.get('method')=='horizontal_sphere_circle' for l in c['construction_lines']))
        self.assertTrue(any(l.get('method')=='horizontal_frustum_circle' for l in c['construction_lines']))

    def test_oblique_cylinder_true_special_points_and_three_surface_junctions(self):
        c=self.case('ex-4-16')
        self.assertAlmostEqual(c['points']['A'][2],40,8);self.assertAlmostEqual(c['points']['B'][2],40,8)
        self.assertAlmostEqual(c['points']['C'][1],-45,8);self.assertAlmostEqual(c['points']['D'][1],-25,8)
        self.assertAlmostEqual(c['points']['C'][2],22+math.sqrt(224),8)
        c=self.case('ex-4-17')
        for n in ['F','G']:
            x,y,z=c['points'][n]
            self.assertAlmostEqual(math.dist([x,y,z],[-30,-35,30]),25,8)
            self.assertAlmostEqual(math.hypot(x+30,y+35),25,8)
            self.assertAlmostEqual(math.hypot(y+35,z-30),18,8)
        upper=next(l for l in c['solution_lines'] if l['id']=='upper-sphere-circle')
        self.assertLess(max(p[0] for p in upper['points'])-min(p[0] for p in upper['points']),1e-9)

    def test_pentagonal_cut_reaches_top_and_notch_keeps_apex(self):
        c=self.case('fig-4-17')
        self.assertEqual(len(c['section_vertices']),5)
        self.assertEqual(sum(abs(c['points'][n][2]-46)<1e-7 for n in c['section_vertices']),2)
        c=self.case('fig-4-18');s=c['shape']
        self.assertFalse(s.isInside((-45,-35,20),1e-7))
        self.assertTrue(s.isInside((-37,-35,40),1e-7))
        self.assertTrue(s.isInside((-45,-35,5),1e-7))

    def test_hex_prism_union_and_bore_have_distinct_topology(self):
        union=self.case('fig-4-19');bore=self.case('fig-4-20')
        self.assertEqual(len(union['rim_point_groups']),1)
        self.assertEqual(len(bore['rim_point_groups']),2)
        self.assertTrue(all(len(g)==7 for g in bore['rim_point_groups']))
        self.assertTrue(union['shape'].isInside((-35,-35,25),1e-7))
        self.assertFalse(bore['shape'].isInside((-35,-35,25),1e-7))
        self.assertEqual(len(bore['hole_wall_edges']),3)

    def test_single_entry_unequal_cylinders_is_not_equal_radius_or_double_pass(self):
        c=self.case('fig-4-36')
        self.assertEqual(len(c['intersection_components']),1)
        for n in c['result_points']:
            x,y,z=c['points'][n]
            self.assertAlmostEqual((z-25)**2-(x+35)**2,400-144,7)
            self.assertGreater(z,25)


if __name__=='__main__':
    unittest.main()
