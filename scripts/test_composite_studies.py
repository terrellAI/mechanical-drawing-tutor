"""Check the nine pictorial tasks against independent feature and section witnesses."""
import math
import unittest
try:
    from composite_study_cases import STUDIES
except ModuleNotFoundError as error:
    if error.name not in ('cadquery','OCP'):raise
    STUDIES=()


@unittest.skipUnless(STUDIES,'CAD kernel required')
class CompositeStudies(unittest.TestCase):
    def test_blind_and_counterbored_axes(self):
        import base64
        import tempfile
        import cadquery as cq
        from pathlib import Path
        from composite_axes import study_features,projected_axes
        block=cq.Workplane('XY').box(40,30,20,centered=(True,True,False))
        for x,r,z in [(0,3,-1),(0,5,14),(10,2,12)]:
            tool=cq.Solid.makeCylinder(r,22-z,cq.Vector(x,0,z))
            block=block.cut(tool)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'bores.step'
            cq.exporters.export(block,str(path))
            features=study_features({'base64':base64.b64encode(path.read_bytes())})
        bores=[f for f in features if f['kind']=='bore']
        actual={(round(f['r']),tuple(sorted(round(p[2]) for p in [f['a'],f['b']]))) for f in bores}
        self.assertEqual(actual,{(3,(0,14)),(5,(14,20)),(2,(12,20))})
        for v in ('front','top','left'):
            lines,requirements=projected_axes(bores,v,[100,80],2)
            self.assertEqual(len(requirements),3)
            self.assertTrue(all(len(req['targets'])==(2 if v=='top' else 1) for req in requirements))
            self.assertTrue(all(line['line_type']=='center' for line in lines))
            if v=='front':
                blind=next(line for line in lines if line['points'][0][0]==120)
                self.assertEqual(sorted(p[1] for p in blind['points']),[36,60])

    def test_geometry_and_evidence(self):
        # Independent bounding extents or section probes distinguish the nominal features.
        witnesses={
            'fork-clamp':((27,-13,98),False,126),
            'stepped-boss':((10,46,37),True,38),
            'curved-arm':((0,75,51),False,72),
            'slotted-lug':((-4,44,30),True,33),
            'pipe-lug':((0,48,42),False,59.5),
            'stepped-saddle':((17,0,20),False,59),
            'fork-ring':((0,47,16),True,52),
            'overhung-ring':((0,126,88),False,106),
            'notched-ring':((0,72,39),True,40),
        }
        self.assertEqual(len(STUDIES),len(witnesses))
        for make in STUDIES:
            with self.subTest(make=make.__name__):
                s=make();p,occupied,height=witnesses[s.key]
                self.assertTrue(s.shape.isValid())
                self.assertEqual(len(s.shape.Solids()),1)
                self.assertEqual(s.shape.isInside(p),occupied)
                self.assertAlmostEqual(s.shape.BoundingBox().zmax,height,places=4)
                self.assertEqual(len({d['feature'] for d in s.dimensions}),len(s.dimensions))
                for d in s.dimensions:
                    self.assertTrue(math.isfinite(d['value']) and d['value']>0)
