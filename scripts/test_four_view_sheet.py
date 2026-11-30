import tempfile
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET

from four_view_sheet import compose_four_views
from render_scene import render


def fixture():
    rectangles = {
        'front': [(-2,0),(3,0),(3,4),(-2,4),(-2,0)],
        'top': [(-2,-6),(3,-6),(3,0),(-2,0),(-2,-6)],
        'left': [(0,0),(6,0),(6,4),(0,4),(0,0)],
        'iso': [(-3,0),(0,-2),(4,1),(1,5),(-3,0)],
    }
    result = {}
    for key, pts in rectangles.items():
        xs, ys = zip(*pts)
        result[key] = dict(visible=[pts], hidden=[[(0,1),(1,1)]],
                           bounds=(min(xs),min(ys),max(xs),max(ys)))
    return result


class FourViewTests(unittest.TestCase):
    def test_orthographic_alignment_and_equal_scale(self):
        scene = compose_four_views(fixture())
        elements = {e['id']: e for e in scene['elements']}
        f = elements['front-visible-0']['points']
        t = elements['top-visible-0']['points']
        l = elements['left-visible-0']['points']
        self.assertAlmostEqual(f[0][0],t[0][0])
        self.assertAlmostEqual(f[1][0],t[1][0])
        self.assertAlmostEqual(f[0][1],l[0][1])
        self.assertAlmostEqual(f[2][1],l[2][1])
        sx=(f[1][0]-f[0][0])/5
        self.assertAlmostEqual((t[0][1]-t[3][1])/6,sx)
        self.assertAlmostEqual((l[1][0]-l[0][0])/6,sx)
        iso=elements['iso-visible-0']['points']
        self.assertGreater(min(p[0] for p in iso),scene['width']/2)
        self.assertGreater(min(p[1] for p in iso),max(p[1] for p in f))

    def test_plain_black_sheet_retains_2d_hidden_but_omits_iso_hidden(self):
        scene=compose_four_views(fixture())
        by_id={e['id']:e for e in scene['elements']}
        self.assertFalse(any(e['type']=='text' for e in scene['elements']))
        self.assertTrue(all(e['color']=='#000000' for e in scene['elements']))
        self.assertIn('front-hidden-0',by_id)
        self.assertNotIn('iso-hidden-0',by_id)
        self.assertGreater(by_id['front-visible-0']['width'],by_id['front-hidden-0']['width'])

    def test_new_iso_and_target_are_removed_in_no_answer_modes(self):
        scene=compose_four_views(fixture(),given_views=('front','top'))
        with tempfile.TemporaryDirectory() as temp:
            for mode in ['construction','exercise']:
                path=render(scene,Path(temp)/mode,mode=mode,formats=('svg',))[0]
                ids={e.get('id','') for e in ET.parse(path).getroot().iter()}
                self.assertIn('front-visible-0',ids)
                self.assertFalse(any(i.startswith(('left-','iso-')) for i in ids))


if __name__=='__main__':
    unittest.main()
