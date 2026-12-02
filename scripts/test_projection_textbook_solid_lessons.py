"""Independent integration regressions for chapter-four teaching lessons.

Checks the rendered input/answer boundary, real projected geometry and timeline
bindings. Browser smoke checks are kept outside this deterministic unit suite.
"""
import base64
import hashlib
import math
from pathlib import Path
import tempfile
import unittest

import cadquery as cq

from cad_projection import project_shape
from projection_geometry import project_point
from projection_plane_change import ProjectionSystem
from projection_textbook_cases import textbook_specs
from projection_textbook_ch4 import CASE_IDS, build_textbook_ch4_case
from projection_textbook_render import build_solid_textbook_lesson, build_solid_plane_change_lesson
from step_export import read_step


def distance_to_path(point, path):
    distances=[]
    for a,b in zip(path,path[1:]):
        d=[b[i]-a[i] for i in range(2)];length2=sum(x*x for x in d)
        t=max(0.,min(1.,sum((point[i]-a[i])*d[i] for i in range(2))/length2)) if length2 else 0.
        distances.append(math.dist(point,[a[i]+t*d[i] for i in range(2)]))
    return min(distances,default=math.inf)


class SolidTextbookLessonIntegration(unittest.TestCase):
    TARGETS=('ex-4-1','ex-4-2','ex-4-4','ex-4-6','ex-4-7','ex-4-10','ex-4-11',
             'ex-4-12','ex-4-13','ex-4-14','ex-4-15','ex-4-16','ex-4-17',
             'fig-4-16','fig-4-17','fig-4-20')

    @classmethod
    def setUpClass(cls):
        cls.cases={};cls.lessons={};cls.checks={}
        for suffix in cls.TARGETS:
            case=build_textbook_ch4_case('ch4-'+suffix)
            builder=build_solid_plane_change_lesson if case.get('plane_changes') else build_solid_textbook_lesson
            lesson,checks=builder(case)
            cls.cases[suffix]=case;cls.lessons[suffix]=lesson;cls.checks[suffix]=checks

    def elements(self,suffix):
        return {e['id']:e for e in self.lessons[suffix]['scene']['elements']}

    def page(self,suffix,point,view):
        lesson=self.lessons[suffix];metadata=lesson['teaching_metadata']
        if not self.cases[suffix].get('plane_changes'):
            return list(project_point(point,view,metadata['page_origins'][view],metadata['page_scale']))
        origin=metadata['page_origin'];scale=metadata['page_scale']
        if view=='left':
            box=self.cases[suffix]['original_shape'].BoundingBox()
            side_x=1260+(430-scale*box.ylen)/2+scale*box.ymax
            return [side_x-scale*point[1],origin[1]-scale*point[2]]
        plane={'front':'V','top':'H'}[view]
        system=ProjectionSystem.from_dict(self.cases[suffix]['plane_changes'][0]['previous_system'])
        return [a+scale*b for a,b in zip(origin,system.project(plane,point))]

    def paths_at(self,suffix,point,view,layers=('given','solution'),tolerance_mm=.23):
        target=self.page(suffix,point,view);scale=self.lessons[suffix]['teaching_metadata']['page_scale']
        aliases={view,{'front':'V','top':'H','left':'W'}[view]}
        return [e for e in self.elements(suffix).values() if e.get('type')=='polyline'
                and e.get('view') in aliases and e['layer'] in layers
                and distance_to_path(target,e['points'])<=tolerance_mm*scale]

    def action_order(self,suffix):
        return {a['id']:i for i,a in enumerate(self.lessons[suffix]['timeline']['actions'])}

    def action_targets(self,suffix):
        return {target:a['id'] for a in self.lessons[suffix]['timeline']['actions'] for target in a['targets']}

    def test_registry_retains_all_29_solid_task_families_and_real_targets(self):
        specs=[s for s in textbook_specs() if s['id'].startswith('ch4-')]
        self.assertEqual({s['id'] for s in specs},set(CASE_IDS))
        self.assertEqual(sum(s['example_number'] is not None for s in specs),17)
        self.assertTrue(all(s['kind']=='solid' for s in specs))
        for suffix,lesson in self.lessons.items():
            self.assertEqual(lesson['subtitle'],self.cases[suffix]['goal'])
            self.assertTrue(all(c['passed'] for c in self.checks[suffix]))

    def test_original_source_views_use_that_body_in_the_existing_coordinate_system(self):
        for suffix,case in self.cases.items():
            lesson=self.lessons[suffix];scale=lesson['teaching_metadata']['page_scale']
            for view,source in case['given_shape_by_view'].items():
                if source!='original':continue
                elements=[e for e in self.elements(suffix).values() if e['id'].startswith(
                    ('given-outline-'+view+'-','body-source-'+view+'-')) and e['type']=='polyline']
                self.assertTrue(elements,(suffix,view))
                hlr=project_shape(case['original_shape'],view,deflection=.12)
                # Compare local input paths after recovering the actual page
                # transform, not just source labels or element counts.
                if case.get('plane_changes'):
                    origin=lesson['teaching_metadata']['page_origin']
                    if view=='left':
                        box=case['original_shape'].BoundingBox()
                        x0=1260+(430-scale*box.ylen)/2+scale*box.ymax
                        native=lambda p:[x0+scale*p[0],origin[1]-scale*p[1]]
                    else:native=lambda p:[origin[0]+scale*p[0],origin[1]-scale*p[1]]
                else:
                    origin=lesson['teaching_metadata']['page_origins'][view]
                    native=lambda p:[origin[0]+scale*p[0],origin[1]-scale*p[1]]
                for kind in ('visible','hidden'):
                    for path in hlr[kind]:
                        for p in path[::max(1,len(path)//5)]:
                            self.assertLess(min(distance_to_path(native(p),e['points']) for e in elements),1e-6,(suffix,view,kind))

    def test_known_traces_and_surface_marks_are_given_only_in_the_supplied_views(self):
        for suffix in ['ex-4-6','ex-4-10','fig-4-16']:
            case=self.cases[suffix]
            for line in case['given_lines']:
                for view in line['views']:
                    matches=[e for e in self.elements(suffix).values() if line['id'] in e['id'] and e['layer']=='given' and e['type']=='polyline']
                    self.assertTrue(matches,(suffix,line['id']))
                    expected=[self.page(suffix,p,view) for p in line['points']]
                    self.assertTrue(any(len(e['points'])==len(expected) and max(math.dist(a,b) for a,b in zip(e['points'],expected))<1e-6 for e in matches))
        for suffix,names in [('ex-4-1',['PQ','QR']),('ex-4-2',['ABC','AG','CD','GF','DE','FE'])]:
            for name in names:
                initial=[e for e in self.elements(suffix).values() if e['id'].startswith('given-mark-'+name+'-')]
                self.assertTrue(initial,(suffix,name))
                self.assertEqual({e['view'] for e in initial},{'front'})

    def test_partial_connector_inputs_hide_only_the_asked_end(self):
        left_slot=[-54,-41,28+math.sqrt(448)]
        right_tongue=[-15,-35-math.sqrt(384),38]
        self.assertFalse(self.paths_at('ex-4-4',left_slot,'front',('given',)))
        self.assertTrue(self.paths_at('ex-4-4',left_slot,'top',('given',)))
        self.assertTrue(self.paths_at('ex-4-4',right_tongue,'front',('given',)))
        self.assertFalse(self.paths_at('ex-4-4',right_tongue,'top',('given',)))

    def test_asked_intersection_curves_are_absent_from_initial_given_hlr(self):
        # Pick interiors that do not coincide with known turning contours or
        # end circles; checking endpoints would misclassify legitimate givens.
        probes=[('ex-4-14','G','front'),('ex-4-15','E','front'),('ex-4-15','E','top'),
                ('ex-4-16','E','front'),('ex-4-17','B','front')]
        for suffix,name,view in probes:
            with self.subTest(suffix=suffix,point=name,view=view):
                self.assertFalse(self.paths_at(suffix,self.cases[suffix]['points'][name],view,('given',)),(suffix,name,view))
        # The lower two-cylinder curve already coincides with a supplied H
        # accumulation circle in 4-17, and must survive the partial mask.
        self.assertTrue(self.paths_at('ex-4-17',self.cases['ex-4-17']['points']['A'],'top',('given',)))

    def test_short_curved_hlr_fragments_do_not_leak_near_tangent_splits(self):
        line=next(l for l in self.cases['ex-4-15']['solution_lines'] if l['id']=='frustum-sphere-intersection')
        probes=[p for p in line['points'] if -41.7<p[0]<-39.5 and p[1]<-35]
        self.assertTrue(probes)
        for p in probes:
            self.assertFalse(self.paths_at('ex-4-15',p,'front',('given',)),p)
        # Original native HLR endpoints from the visual regression, including
        # the 0.346-mm visible fragment between two hidden fragments. These
        # are 2-D chord-interior probes, not invented world-surface points.
        fragments=[
            [(-39.32585190131668,49.68547249281633),(-40.2089533173734,49.168234518463066)],
            [(-40.2089533173734,49.168234518463066),(-40.50635922713407,48.99100318912933)],
            [(-40.50635922713407,48.99100318912933),(-42.00000000000001,48.075790967035566)]]
        metadata=self.lessons['ex-4-15']['teaching_metadata']
        origin=metadata['page_origins']['front'];scale=metadata['page_scale']
        paths=[e for e in self.elements('ex-4-15').values() if e['layer']=='given'
               and e.get('view')=='front' and e['type']=='polyline']
        for a,b in fragments:
            q=[(a[i]+b[i])/2 for i in range(2)];target=[origin[0]+scale*q[0],origin[1]-scale*q[1]]
            self.assertFalse([e['id'] for e in paths if distance_to_path(target,e['points'])<.02*scale],q)

    def test_QR_is_hidden_for_its_entire_top_and_left_projection(self):
        for view in ['top','left']:
            lines=[e for e in self.elements('ex-4-1').values() if e['id'].startswith('line-QR-'+view+'-')]
            self.assertTrue(lines)
            self.assertTrue(all(e['line_type']=='hidden' for e in lines))
            q,r=(self.cases['ex-4-1']['points'][n] for n in 'QR')
            for fraction in [.01,.3,.7,.99]:
                p=[q[i]+fraction*(r[i]-q[i]) for i in range(3)]
                target=self.page('ex-4-1',p,view)
                self.assertLess(min(distance_to_path(target,e['points']) for e in lines),1e-8)

    def test_curve_visibility_remains_hidden_after_final_hlr_is_added(self):
        for suffix,name in [('ex-4-12','E'),('ex-4-17','A')]:
            with self.subTest(suffix=suffix,point=name):
                paths=self.paths_at(suffix,self.cases[suffix]['points'][name],'top')
                self.assertTrue(paths,suffix)
                self.assertTrue(all(e['line_type']=='hidden' for e in paths),[(e['id'],e['line_type']) for e in paths])

    def test_completed_view_restores_every_final_hlr_fragment_after_partial_mask(self):
        for suffix in ['ex-4-4','ex-4-14','ex-4-15','ex-4-16','ex-4-17']:
            for view in ('front','top','left'):
                with self.subTest(suffix=suffix,view=view):
                    hlr=project_shape(self.cases[suffix]['shape'],view,deflection=.12)
                    aliases={view,{'front':'V','top':'H','left':'W'}[view]}
                    paths=[e['points'] for e in self.elements(suffix).values() if e['type']=='polyline'
                           and e.get('view') in aliases and e['layer'] in ('given','solution')
                           and 'hide_after_action_id' not in e]
                    self.assertTrue(paths)
                    scale=self.lessons[suffix]['teaching_metadata']['page_scale']
                    for kind in ('visible','hidden'):
                        for path in hlr[kind]:
                            samples=[[sum(values)/2 for values in zip(a,b)] for a,b in zip(path,path[1:])]
                            for p in samples[::max(1,len(samples)//5)]:
                                world={'front':[p[0],0,p[1]],'top':[p[0],p[1],0],'left':[0,-p[0],p[1]]}[view]
                                target=self.page(suffix,world,view)
                                self.assertLess(min(distance_to_path(target,q) for q in paths),.23*scale,(suffix,view,kind,p))

    def test_each_boundary_drawing_step_covers_its_curve_before_final_outline(self):
        probes=[('ex-4-7','cone-ellipse','top'),('ex-4-11','front-torus-curve','front'),
                ('ex-4-11','back-torus-curve','front'),('ex-4-13','upper-hole-rim','left'),
                ('ex-4-14','cone-cylinder-intersection','front'),
                ('ex-4-15','frustum-sphere-intersection','top'),('ex-4-17','lower-cylinder-curve','front')]
        for suffix,line_id,view in probes:
            with self.subTest(suffix=suffix,line=line_id,view=view):
                line=next(l for l in self.cases[suffix]['solution_lines'] if l['id']==line_id)
                plane={'front':'V','top':'H','left':'W'}[view]
                prefixes=('line-'+line_id+'-'+view+'-','event-'+line_id+'-'+plane)
                paths=[e for e in self.elements(suffix).values() if e['type']=='polyline' and e['id'].startswith(prefixes)]
                self.assertTrue(paths,(suffix,line_id,view))
                scale=self.lessons[suffix]['teaching_metadata']['page_scale']
                for p in line['points']:
                    self.assertLess(min(distance_to_path(self.page(suffix,p,view),e['points']) for e in paths),.23*scale,
                                    (suffix,line_id,view,p))
                actions=self.action_targets(suffix);order=self.action_order(suffix)
                final=[order[a['id']] for a in self.lessons[suffix]['timeline']['actions']
                       if a['id'].startswith(('draw-final-outline-'+view+'-','draw-final-solid-'+view+'-'))]
                if final:self.assertLess(max(order[actions[e['id']]] for e in paths),min(final))

    def test_unknown_world_points_wait_for_a_real_construction_action(self):
        for suffix,case in self.cases.items():
            lesson=self.lessons[suffix];overlay=lesson['model3d']['teaching_primitives'];order=self.action_order(suffix)
            for name in case['result_points']:
                candidates=[p for p in overlay['points'] if p['id'] in ['world-'+name,'object-'+name]]
                self.assertEqual(len(candidates),1,(suffix,name))
                p=candidates[0]
                self.assertIn(p.get('action_id'),order)
                self.assertGreater(order[p['action_id']],0)
                self.assertLess(math.dist(p['at'],case['points'][name]),1e-9)
            given_ids=set(case['given_points'])
            for point in overlay['points']:
                if point['id'].startswith(('world-','object-')) and 'action_id' not in point:
                    self.assertIn(point['id'].split('-',1)[1],given_ids)

    def test_surface_construction_precedes_point_and_solution_curve(self):
        for suffix,case in self.cases.items():
            lesson=self.lessons[suffix];order=self.action_order(suffix);overlay=lesson['model3d']['teaching_primitives']
            model_lines={line['id']:line for line in overlay['lines']}
            result_actions=[p['action_id'] for p in overlay['points'] if p['id'] in
                            {prefix+name for prefix in ('world-','object-') for name in case['result_points']}]
            for line in case['solution_lines']:
                rendered=next((model_lines[prefix+line['id']] for prefix in ['world-','event-world-'] if prefix+line['id'] in model_lines),None)
                if rendered is None:continue # May be omitted only when every requested view is already given.
                self.assertTrue(all(order[a]<order[rendered['action_id']] for a in result_actions),(suffix,line['id']))
            located=set(case['given_points'])
            for event in case['sequence']:
                helpers=[i for i in event['line_ids'] if any(l['id']==i and l['role']=='construction' for l in case['lines'])]
                for helper in helpers:
                    primitive=next((model_lines[prefix+helper] for prefix in ['world-','event-world-'] if prefix+helper in model_lines),None)
                    if primitive is None:continue
                    for name in event['point_ids']:
                        if name not in case['result_points'] or name in located:continue
                        point=next(p for p in overlay['points'] if p['id'] in ['world-'+name,'object-'+name])
                        self.assertLess(order[primitive['action_id']],order[point['action_id']],(suffix,helper,name))
                # Alternate methods may revisit an already solved point.
                located.update(event['point_ids'])

    def test_true_shape_is_complete_isometric_curve_on_the_actual_new_plane(self):
        for suffix in ['ex-4-7','fig-4-16','fig-4-17']:
            case=self.cases[suffix];lesson=self.lessons[suffix];metadata=lesson['teaching_metadata']
            scale=metadata['page_scale'];origin=metadata['page_origin']
            system=ProjectionSystem.from_dict(case['plane_changes'][-1]['system'])
            new_name=case['plane_changes'][-1]['new_name']
            overlay=lesson['model3d']['teaching_primitives'];model_lines={l['id']:l for l in overlay['lines']}
            for curve in case['true_shape']['curves']:
                identifier='paper-true-shape-'+curve['id'];element=self.elements(suffix)[identifier]
                self.assertEqual(len(element['points']),len(curve['points_3d']))
                self.assertLess(math.dist(element['points'][0],element['points'][-1]),1e-8)
                projected=model_lines[identifier+'-3d']['points']
                for p,xy,p3 in zip(curve['points_3d'],element['points'],projected):
                    expected=[origin[i]+scale*system.project(new_name,p)[i] for i in range(2)]
                    self.assertLess(math.dist(xy,expected),1e-7)
                    self.assertLess(math.dist(p3,system.project_3d(new_name,p)),1e-7)
                for i in range(1,len(projected),max(1,len(projected)//9)):
                    self.assertAlmostEqual(math.dist(element['points'][0],element['points'][i])/scale,
                                           math.dist(curve['points_3d'][0],curve['points_3d'][i]),7)
            if suffix=='ex-4-7':
                self.assertEqual(len(self.elements(suffix)['paper-true-shape-cone-ellipse']['points']),97)
            face=next(f for f in overlay['faces'] if f['id']=='plane-'+new_name)
            self.assertEqual(face['motion']['kind'],'erect_plane')
            for p in face['points']:
                self.assertAlmostEqual(system.planes[new_name].signed_distance(p),0,7)

    def test_original_outlines_retire_only_when_the_correct_final_view_is_drawn(self):
        for suffix,case in self.cases.items():
            elements=self.elements(suffix);actions={a['id']:a for a in self.lessons[suffix]['timeline']['actions']}
            for view,source in case['given_shape_by_view'].items():
                prefix=('body-source-' if case.get('plane_changes') else 'given-outline-')+view+'-'
                originals=[e for e in elements.values() if e['id'].startswith(prefix)]
                if source=='final':
                    self.assertTrue(all('hide_after_action_id' not in e for e in originals))
                    continue
                self.assertTrue(originals,(suffix,view))
                for e in originals:
                    action=actions[e['hide_after_action_id']]
                    self.assertTrue(action['targets'])
                    self.assertTrue(all(elements[t]['id'].startswith(('final-outline-'+view+'-','final-solid-'+view+'-')) for t in action['targets']))

    def test_attached_step_and_display_mesh_share_the_actual_final_brep(self):
        for suffix in ['ex-4-1','ex-4-7','ex-4-15']:
            case=self.cases[suffix];model=self.lessons[suffix]['model3d'];attachment=model['step_attachment']
            data=base64.b64decode(attachment['base64'])
            self.assertEqual(hashlib.sha256(data).hexdigest(),attachment['sha256'])
            self.assertEqual(len(data),attachment['byte_count'])
            with tempfile.TemporaryDirectory(prefix='solid-lesson-regression-') as folder:
                path=Path(folder)/attachment['filename'];path.write_bytes(data)
                shape=read_step(path,backend='ocp')
                if isinstance(shape,tuple):shape=shape[0]
                if not isinstance(shape,cq.Shape):shape=cq.Shape.cast(shape)
            self.assertEqual(len(shape.Solids()),1);self.assertTrue(shape.isValid())
            self.assertAlmostEqual(shape.Volume(tol=1e-9),case['shape'].Volume(tol=1e-9),delta=case['shape'].Volume(tol=1e-9)*2e-7)
            positions=model['positions'];count=len(positions)//3
            for index in range(0,count,max(1,count//20)):
                vertex=cq.Vertex.makeVertex(*positions[3*index:3*index+3])
                self.assertLess(min(vertex.distance(f) for f in case['shape'].Faces()),1e-5)


if __name__=='__main__':
    unittest.main()
