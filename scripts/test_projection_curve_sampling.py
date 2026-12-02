"""Regression for under-sampled exact-HLR curves in the textbook solids."""
import math
import unittest

from cad_projection import project_shape
from projection_textbook_ch4 import build_textbook_ch4_case


def _distance(point, paths):
    values=[]
    for path in paths:
        for a,b in zip(path,path[1:]):
            d=[b[i]-a[i] for i in range(2)]
            length2=sum(v*v for v in d)
            t=max(0.,min(1.,sum((point[i]-a[i])*d[i] for i in range(2))/length2)) if length2 else 0.
            values.append(math.dist(point,[a[i]+t*d[i] for i in range(2)]))
    return min(values,default=math.inf)


class ActualCurveDeflection(unittest.TestCase):
    def test_cut_cone_ellipse_meets_the_requested_projection_tolerance(self):
        self.check_curve('ch4-ex-4-7','cone-ellipse','top')

    def test_torus_cut_is_not_a_three_point_approximation(self):
        self.check_curve('ch4-ex-4-11','front-torus-curve','front')

    def check_curve(self,identifier,line_id,view):
        case=build_textbook_ch4_case(identifier)
        curve=next(line for line in case['solution_lines'] if line['id']==line_id)
        tolerance=.12
        result=project_shape(case['shape'],view,deflection=tolerance)
        paths=result['visible']+result['hidden']
        points=[[p[0],p[1] if view=='top' else p[2]] for p in curve['points']]
        error=max(_distance(point,paths) for point in points)
        self.assertLessEqual(error,tolerance+1e-6,(identifier,view,error))


if __name__=='__main__':unittest.main()
