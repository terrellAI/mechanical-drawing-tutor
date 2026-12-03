"""Generic construction contracts, not a list of known textbook case IDs."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest

from interactive_lesson import validate_lesson, _prepare_lesson


def specimen(target='left', shift=(0, 0), scale=1):
    origins={'front':[100+shift[0],200+shift[1]],
             'top':[100+shift[0],600+shift[1]],
             'left':[700+shift[0],200+shift[1]]}
    def project(p,v):
        x,y,z=p;u,w={'front':(x,z),'top':(x,y),'left':(-y,z)}[v]
        return [origins[v][0]+scale*u,origins[v][1]-scale*w]
    vertices=[(10,20,30),(60,45,80)]
    elements=[]
    for view in origins:
        elements.append(dict(id=view+'-edge',type='polyline',points=[project(p,view) for p in vertices],
                             layer='solution' if view==target else 'given',view=view,stage=1 if view==target else 0))
    lesson=dict(version=1,title='Two supplied views',subtitle='',scene=dict(version=1,title='Two supplied views',width=1300,height=1000,elements=elements),
                views={v:dict(label=v,bounds=[0,0,1300,1000]) for v in [*origins,'guide']},
                steps=[dict(id='answer',title='Draw missing view',description='',stage=1,disclosure='solution')],
                timeline=dict(version=1,actions=[dict(id='answer',stage=1,kind='draw',targets=[target+'-edge'],sources=[],
                   title='Join endpoints',description='',duration_ms=1000,hold_ms=300,disclosure='solution')]))
    return lesson,origins


class ProjectionContractTests(unittest.TestCase):
    def build(self,target='left',shift=(0,0),scale=1):
        from projection_constraints import constrain_projection_lesson, validate_projection_contract
        lesson,origins=specimen(target,shift,scale)
        constrain_projection_lesson(lesson,origins,scale,given_views=[v for v in origins if v!=target])
        validate_lesson(lesson)
        validate_projection_contract(lesson,require=True)
        return lesson

    def test_missing_views_choose_forward_reverse_or_direct_coordinate_transfer(self):
        for target,want in [('left','top-to-left'),('top','left-to-top'),('front','top-and-left')]:
            with self.subTest(target=target):
                lesson=self.build(target)
                transfers=[r for r in lesson['projection_contract']['points'] if r['method']=='transfer']
                self.assertEqual({r['direction'] for r in transfers},{want})
                self.assertEqual(len(transfers),2)
                action=next(a for a in lesson['timeline']['actions'] if a['id']=='answer')
                points={e['id']:e for e in lesson['scene']['elements'] if e['type']=='point'}
                self.assertEqual(len([p for p in action['sources'] if p in points]),2)

    def test_translated_scaled_layout_still_draws_finite_45_degree_turns(self):
        for shift,scale in [((37,-83),.4),((-250,150),2.3)]:
            lesson=self.build('left',shift,scale)
            elements={e['id']:e for e in lesson['scene']['elements']}
            for record in lesson['projection_contract']['points']:
                if record['method']!='transfer':continue
                a,b=elements[record['miter']]['points']
                self.assertAlmostEqual(b[0]-a[0],b[1]-a[1],places=7)
                self.assertGreater(abs(b[0]-a[0]),0)
                self.assertEqual(len(record['legs']),3)
                self.assertIn(record['turn'],elements)

    def test_validator_rejects_removed_baseline_wrong_turn_and_empty_dependencies(self):
        from projection_constraints import validate_projection_contract
        original=self.build()
        record=next(r for r in original['projection_contract']['points'] if r['method']=='transfer')
        bad=deepcopy(original)
        bad['scene']['elements']=[e for e in bad['scene']['elements'] if e['id']!=record['miter']]
        with self.assertRaises(ValueError):validate_projection_contract(bad,require=True)
        bad=deepcopy(original)
        next(e for e in bad['scene']['elements'] if e['id']==record['turn'])['at'][0]+=3
        with self.assertRaises(ValueError):validate_projection_contract(bad,require=True)
        bad=deepcopy(original)
        next(a for a in bad['timeline']['actions'] if a['id']=='answer')['sources']=[]
        with self.assertRaises(ValueError):validate_projection_contract(bad,require=True)

    def test_validator_rejects_unrelated_existing_sources_and_late_construction(self):
        from projection_constraints import validate_projection_contract
        lesson=self.build()
        bad=deepcopy(lesson)
        next(a for a in bad['timeline']['actions'] if a['id']=='answer')['sources']=['front-edge','top-edge']
        with self.assertRaises(ValueError):validate_projection_contract(bad,require=True)
        bad=deepcopy(lesson)
        actions=bad['timeline']['actions'];answer=actions.pop(next(i for i,a in enumerate(actions) if a['id']=='answer'))
        actions.insert(0,answer)
        with self.assertRaises(ValueError):validate_projection_contract(bad,require=True)

    def test_source_outside_finite_geometry_is_rejected_without_fake_givens(self):
        from projection_constraints import constrain_projection_lesson
        lesson,origins=specimen()
        lesson['scene']['elements'][-1]['points'][1][1]-=500
        before={e['id'] for e in lesson['scene']['elements'] if e['layer']=='given'}
        with self.assertRaises(ValueError):constrain_projection_lesson(lesson,origins,1,given_views=['front','top'])
        self.assertEqual(before,{e['id'] for e in lesson['scene']['elements'] if e['layer']=='given'})

    def test_certificate_survives_full_export_and_never_leaks_restricted_modes(self):
        lesson=self.build()
        self.assertIn('projection_contract',_prepare_lesson(lesson,'full'))
        for mode in ['answer','construction','exercise']:
            self.assertNotIn('projection_contract',_prepare_lesson(lesson,mode))
        for mode in ['construction','exercise']:
            self.assertFalse(any(e['id'].startswith('constraint-') for e in _prepare_lesson(lesson,mode)['scene']['elements']))

    def test_required_guides_must_be_visible_and_actually_drawn(self):
        from projection_constraints import validate_projection_contract
        original=self.build()
        record=next(r for r in original['projection_contract']['points'] if r['method']=='transfer')
        lesson=deepcopy(original)
        next(e for e in lesson['scene']['elements'] if e['id']==record['miter'])['opacity']=0
        with self.assertRaises(ValueError):validate_projection_contract(lesson,require=True)
        lesson=deepcopy(original)
        next(a for a in lesson['timeline']['actions'] if record['legs'][1] in a['targets'])['kind']='observe'
        with self.assertRaises(ValueError):validate_projection_contract(lesson,require=True)

    def test_source_curve_identity_rejects_a_moved_answer_even_with_plausible_levels(self):
        from projection_constraints import constrain_projection_lesson
        lesson,origins=specimen()
        lesson['scene']['elements'][-1]['points']=[[665,130],[675,160]]
        with self.assertRaises(ValueError):
            constrain_projection_lesson(lesson,origins,1,given_views=['front','top'],source_paths={
                'left-edge':{'points':[[10,20,30],[60,45,80]],'curve_type':'line'}})

    def test_joining_already_given_endpoints_creates_a_valid_finite_source(self):
        from projection_constraints import constrain_projection_lesson,validate_projection_contract
        lesson,origins=specimen()
        front=lesson['scene']['elements'][0];front.update(layer='construction',stage=1)
        lesson['scene']['elements'][-1]['points']=[[673.75,157.5],[661.25,132.5]]
        for i,p in enumerate(front['points']):
            lesson['scene']['elements'].append(dict(id='known-'+str(i),type='point',at=p,layer='given',stage=0,view='front'))
        lesson['timeline']['actions'].insert(0,dict(id='join-known',stage=1,kind='draw',targets=['front-edge'],sources=['known-0','known-1'],
            title='Join known edge',description='',duration_ms=1000,hold_ms=100,disclosure='construction'))
        constrain_projection_lesson(lesson,origins,1,given_views=['front','top'])
        self.assertIn('front-edge',{r['target'] for r in lesson['projection_contract']['strokes']})
        validate_projection_contract(lesson,require=True)

    def test_source_identity_is_checked_for_on_path_and_coincident_points(self):
        from projection_constraints import constrain_projection_lesson
        for use_existing_point in (False,True):
            with self.subTest(coincident=use_existing_point):
                lesson,origins=specimen()
                if use_existing_point:
                    lesson['scene']['elements'].append(dict(id='original-point',type='point',at=[110,580],view='top',layer='given',stage=0))
                lesson['scene']['elements'].append(dict(id='misbound-point',type='point',at=[110,580],view='top',layer='construction',stage=1))
                lesson['timeline']['actions'].insert(0,dict(id='mark-misbound',stage=1,kind='mark',targets=['misbound-point'],sources=['top-edge'],
                    title='Locate point',description='',duration_ms=200,hold_ms=100,disclosure='construction'))
                with self.assertRaises(ValueError):
                    constrain_projection_lesson(lesson,origins,1,given_views=['front','top'],point_sources={'misbound-point':[60,45,80]})

    def test_invisible_supplied_geometry_cannot_locate_an_answer(self):
        from projection_constraints import constrain_projection_lesson,validate_projection_contract
        for field in ('opacity','width'):
            with self.subTest(field=field):
                lesson,origins=specimen()
                lesson['scene']['elements'][0][field]=0
                lesson['scene']['elements'][1][field]=0
                with self.assertRaises(ValueError):constrain_projection_lesson(lesson,origins,1,given_views=['front','top'])
                lesson=self.build()
                next(e for e in lesson['scene']['elements'] if e['id']=='top-edge')[field]=0
                with self.assertRaises(ValueError):validate_projection_contract(lesson,require=True)

    def test_package_entry_point_validates_the_same_full_contract(self):
        lesson=self.build()
        result=subprocess.run([sys.executable,'-B','-c',
            'import json,sys; from scripts.interactive_lesson import validate_lesson; validate_lesson(json.load(sys.stdin))'],
            input=json.dumps(lesson),text=True,capture_output=True,cwd=Path(__file__).resolve().parent.parent)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_closed_curve_cannot_pass_with_one_coincident_endpoint(self):
        from projection_constraints import constrain_projection_lesson,validate_projection_contract
        lesson,origins=specimen()
        # Independent square outline with all coordinate levels visible in sources.
        side=lesson['scene']['elements'][-1]
        lesson['scene']['elements'][0]['points']=[[110,170],[110,120]]
        lesson['scene']['elements'][1]['points']=[[110,580],[110,555]]
        side['points']=[[680,170],[655,170],[655,120],[680,120],[680,170]]
        constrain_projection_lesson(lesson,origins,1,given_views=['front','top'])
        record=lesson['projection_contract']['strokes'][0]
        self.assertGreaterEqual(len(set(record['supports'])),4)
        record['supports']=record['supports'][:1]
        with self.assertRaises(ValueError):validate_projection_contract(lesson,require=True)


if __name__=='__main__':unittest.main()
