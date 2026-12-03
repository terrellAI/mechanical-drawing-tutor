"""Projection prerequisites are geometric, independent of a textbook case ID.

Synthetic fixtures vary the supplied views and body placement.  The real
plane-change fixture checks that its appended ordinary side view observes the
same contract without changing the new-plane construction.
"""
import math
import unittest

import cadquery as cq

from projection_geometry import project_point
from projection_textbook_ch4 import build_textbook_ch4_case
from projection_textbook_render import (build_primitive_textbook_lesson,
    build_solid_textbook_lesson, build_solid_plane_change_lesson)


def primitive_fixture(given_views, offset=(0, 0, 0), factor=1):
    points = {name: [offset[i] + factor * p[i] for i in range(3)]
              for name, p in {'A': (-36, -25, 11), 'B': (-12, -9, 29)}.items()}
    return dict(id='parameterized-line', title='由实际已知投影构造第三投影',
                goal='补全缺失投影', views=['front', 'top', 'left'],
                given_views=list(given_views), points=points,
                given_points=list(points), result_points=[],
                lines=[dict(id='edge', points=list(points.values()), role='given')],
                faces=[], source_pages=[], source_figures=['synthetic'],
                known=['两个已知投影中的对应端点'], answer_summary='两端点分别定位后连线',
                parameter_note='参数化测试几何', checks=[dict(name='finite', passed=True)])


def solid_fixture(offset):
    lengths=(18, 26, 34)
    points = {str(i): [offset[j] + lengths[j] * ((i >> j) & 1) for j in range(3)]
              for i in range(8)}
    shape = cq.Solid.makeBox(*lengths, pnt=tuple(offset))
    return dict(id='parameterized-prism', title='参数化棱柱第三投影', goal='作侧投影',
                shape=shape, original_shape=shape, source_mode='dimensioned',
                given_views=['front', 'top'], points=points, given_points=list(points),
                initial_point_views={name: ['V', 'H'] for name in points},
                result_points=[], lines=[], sequence=[], solution_steps=[],
                source_pages=[], known=['正面和水平投影'], answer_summary='完整棱柱侧投影',
                parameter_note='参数化测试几何', checks=[dict(name='finite', passed=True)])


def tetrahedron_fixture():
    vertices={'S':[-35,-35,34], 'A':[-55,-51,4], 'B':[-17,-47,4], 'C':[-35,-15,4]}
    faces=[cq.Face.makeFromWires(cq.Wire.makePolygon([cq.Vector(*vertices[n]) for n in names],close=True))
           for names in [('A','C','B'),('A','B','S'),('B','C','S'),('C','A','S')]]
    shape=cq.Solid.makeSolid(cq.Shell.makeShell(faces))
    point=[.55*a+.45*b for a,b in zip(vertices['S'],vertices['B'])]
    case=solid_fixture((-43,-51,7))
    case.update(id='independent-tetrahedron', title='已知顶点构造原棱后定位棱上点',
                shape=shape,original_shape=shape,given_views=['front'],
                points={**vertices,'M':point},given_points=list(vertices),result_points=['M'],
                initial_point_views={**{name:['V','H','W'] for name in vertices},'M':['V']})
    return case


def cylinder_generator_fixture():
    center=(-35,-35,4);radius=20;height=30;angle=.37
    shape=cq.Solid.makeCylinder(radius,height,center,(0,0,1))
    x=center[0]+radius*math.cos(angle);y=center[1]+radius*math.sin(angle)
    case=solid_fixture((-43,-51,7))
    case.update(id='independent-cylinder',title='素线积聚成点仍保留空间来源',
                shape=shape,original_shape=shape,given_views=['front','top','left'],
                points={},given_points=[],result_points=[],initial_point_views={},
                lines=[dict(id='generator',points=[[x,y,4],[x,y,34]],role='construction',
                            method='cylinder_generator',title='柱面素线',point_names=[])])
    return case


class TextbookProjectionConstraintTests(unittest.TestCase):
    def elements(self, lesson):
        return {e['id']: e for e in lesson['scene']['elements']}

    def assert_endpoint_support(self, lesson, view):
        elements = self.elements(lesson)
        actions = lesson['timeline']['actions']
        completion = {target: index for index, action in enumerate(actions)
                      for target in action['targets']}
        strokes = []
        for index, action in enumerate(actions):
            if action['kind'] != 'draw' or action['disclosure'] != 'solution':
                continue
            for target in action['targets']:
                element = elements[target]
                if (element.get('view') != view or element['type'] != 'polyline'
                        or element.get('line_type') == 'center'):
                    continue
                strokes.append(target)
                sources = [elements[s] for s in action['sources']
                           if elements[s]['type'] == 'point'
                           and elements[s].get('view') == view]
                for endpoint in (element['points'][0], element['points'][-1]):
                    matches = [source for source in sources
                               if math.dist(source['at'], endpoint) < 1e-6]
                    self.assertTrue(matches, (target, endpoint, action['sources']))
                    self.assertTrue(all(completion.get(p['id'], -1) < index for p in matches))
        self.assertTrue(strokes)

    def assert_transfer(self, lesson, top, side, missing):
        """Require separate pen actions through a finite, visible 45-degree line."""
        elements = self.elements(lesson)
        actions = lesson['timeline']['actions']
        order = {target: index for index, action in enumerate(actions)
                 for target in action['targets']}
        turn = [side[0], top[1]]
        start, finish = (top, side) if missing == 'left' else (side, top)
        def same(a, b):
            return math.dist(a, b) < 1e-6
        def stroke(a, b):
            return [e for e in elements.values() if e['type'] == 'polyline'
                    and len(e['points']) == 2 and same(e['points'][0], a)
                    and same(e['points'][-1], b) and e['id'] in order]
        incoming, outgoing = stroke(start, turn), stroke(turn, finish)
        self.assertTrue(incoming, ('incoming', missing, start, turn))
        self.assertTrue(outgoing, ('outgoing', missing, turn, finish))
        turn_marks = [e for e in elements.values() if e['type'] == 'point'
                      and same(e['at'], turn) and e['id'] in order]
        self.assertTrue(turn_marks, ('turn mark', turn))
        self.assertTrue(any(order[a['id']] < order[m['id']] < order[b['id']]
                            for a in incoming for m in turn_marks for b in outgoing))
        diagonals = []
        for e in elements.values():
            if e['type'] != 'polyline' or len(e['points']) != 2:
                continue
            a, b = e['points']
            dx, dy = b[0]-a[0], b[1]-a[1]
            if abs(dx) < 1e-5 or abs(abs(dx)-abs(dy)) > 1e-6:
                continue
            t = (turn[0]-a[0])/dx
            if -1e-8 <= t <= 1+1e-8 and same([a[0]+t*dx, a[1]+t*dy], turn):
                diagonals.append(e)
        self.assertTrue(diagonals, ('finite 45-degree baseline', turn))
        self.assertTrue(any(order.get(e['id'], -1) < min(order[a['id']] for a in incoming)
                            for e in diagonals))

    def test_missing_view_changes_transfer_direction_for_transformed_geometry(self):
        for given, missing in [(('front','top'), 'left'), (('front','left'), 'top')]:
            for offset, factor in [((0,0,0),1), ((15,-37,9),2.3)]:
                with self.subTest(given=given, offset=offset, factor=factor):
                    case = primitive_fixture(given, offset, factor)
                    lesson, _ = build_primitive_textbook_lesson(case)
                    metadata = lesson['teaching_metadata']
                    origins, scale = metadata['page_origins'], metadata['page_scale']
                    self.assert_endpoint_support(lesson, missing)
                    for point in case['points'].values():
                        top = project_point(point, 'top', origins['top'], scale)
                        side = project_point(point, 'left', origins['left'], scale)
                        self.assert_transfer(lesson, top, side, missing)

    def test_known_world_vertex_does_not_skip_its_missing_projection(self):
        for offset in [(-43,-51,7), (12,-80,21)]:
            with self.subTest(offset=offset):
                case = solid_fixture(offset)
                lesson, _ = build_solid_textbook_lesson(case)
                metadata = lesson['teaching_metadata']
                elements = self.elements(lesson)
                bindings = metadata['scene_point_bindings']
                for name in case['points']:
                    identifier = bindings.get('left:'+name)
                    self.assertTrue(identifier in elements, ('missing per-view binding', name, identifier))
                    self.assertNotEqual(elements[identifier]['layer'], 'given')
                self.assert_endpoint_support(lesson, 'left')

    def test_appended_side_view_has_transfer_while_new_plane_keeps_its_own_axes(self):
        case = build_textbook_ch4_case('ch4-ex-4-7')
        lesson, _ = build_solid_plane_change_lesson(case)
        metadata = lesson['teaching_metadata']
        origin, scale = metadata['page_origin'], metadata['page_scale']
        bounds = case['original_shape'].BoundingBox()
        side_x = 1260+(430-scale*bounds.ylen)/2+scale*bounds.ymax
        for point in case['result_points']:
            x,y,z = case['points'][point]
            self.assert_transfer(lesson, [origin[0]+scale*x, origin[1]-scale*y],
                                 [side_x-scale*y, origin[1]-scale*z], 'left')
        self.assert_endpoint_support(lesson, 'left')
        elements = self.elements(lesson)
        for change in metadata['plane_changes']:
            bindings = change['scene_bindings']
            axis = elements[bindings['axis']]['points']
            dx, dy = axis[-1][0]-axis[0][0], axis[-1][1]-axis[0][1]
            for item in bindings['points'].values():
                before, after = elements[item['retained']]['at'], elements[item['new']]['at']
                self.assertAlmostEqual((after[0]-before[0])*dx+(after[1]-before[1])*dy, 0, places=5)

    def test_given_vertices_support_original_edges_before_locating_an_edge_point(self):
        case=tetrahedron_fixture()
        lesson,_=build_solid_textbook_lesson(case)
        metadata=lesson['teaching_metadata'];origins=metadata['page_origins'];scale=metadata['page_scale']
        point=case['points']['M']
        elements=self.elements(lesson);actions=lesson['timeline']['actions']
        target=metadata['scene_point_bindings']['top:M']
        owner={identifier:(index,action) for index,action in enumerate(actions) for identifier in action['targets']}
        position=project_point(point,'top',origins['top'],scale)
        target_index,action=owner[target]
        helpers=[elements[s] for s in action['sources'] if elements[s]['type']=='polyline'
                 and elements[s].get('view')=='top']
        self.assertTrue(helpers)
        for helper in helpers:
            a,b=helper['points'][0],helper['points'][-1]
            self.assertAlmostEqual(math.dist(a,position)+math.dist(position,b),math.dist(a,b),places=6)
            helper_index,draw=owner[helper['id']]
            self.assertLess(helper_index,target_index)
            given_points=[elements[s] for s in draw['sources'] if elements[s]['type']=='point'
                          and elements[s]['layer']=='given' and elements[s].get('view')=='top']
            self.assertTrue(all(any(math.dist(end,e['at'])<1e-6 for e in given_points) for end in (a,b)))
        self.assert_endpoint_support(lesson,'top')
        self.assert_endpoint_support(lesson,'left')

    def test_a_generator_collapsing_to_one_projection_point_keeps_its_world_basis(self):
        case=cylinder_generator_fixture()
        lesson,_=build_solid_textbook_lesson(case)
        elements=self.elements(lesson)
        target=elements['line-generator-top-0']
        self.assertEqual(target['type'],'point')
        action=next(a for a in lesson['timeline']['actions'] if target['id'] in a['targets'])
        self.assertTrue(action['sources'])
        source=lesson['projection_contract']['source_points'][target['id']]
        self.assertLess(math.dist(source,case['lines'][0]['points'][0]),1e-7)


if __name__ == '__main__':
    unittest.main()
