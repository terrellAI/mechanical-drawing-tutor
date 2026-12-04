"""Check the published four-mode exercises and reject forbidden evidence or dimensions."""
import unittest
from importlib.util import find_spec
from collections import Counter
from copy import deepcopy
from pathlib import Path

from builtin_projection import _embedded_json, decode_case_document
from composite_workflow import validate_workflow, VIEWS
from drawing_capabilities import resolve_problem
from interactive_lesson import write_lesson
from projection_constraints import validate_projection_contract

ROOT=Path(__file__).resolve().parents[1]


class TeachingSequence(unittest.TestCase):
    def test_input_drives_rules(self):
        def rules(views):
            return resolve_problem(dict(kind="solid",input_views=views,goals=["complete"]))
        self.assertIn("three-from-axon",rules(["iso"]))
        for target in VIEWS:
            route=rules([v for v in VIEWS if v!=target])
            self.assertIn("complete-from-two",route)
            self.assertNotIn("dimension-audit",route)
        with self.assertRaisesRegex(ValueError,"本版仅支持"):
            resolve_problem(dict(kind="solid",goals=["dimension"]))

    def test_export_refuses_annotations(self):
        for doc in ({"dimension_contract":{}},{"timeline":{"actions":[{"kind":"dimension"}]}},
                    {"scene":{"elements":[{"id":"size-diameter"}]}}):
            with self.assertRaisesRegex(ValueError,"无尺寸标注"):write_lesson(doc,"unused.html")

    @unittest.skipUnless(find_spec("cadquery"), "native solid-projection comparison")
    def test_ambiguity(self):
        import cadquery as cq
        from ch56_catalog import solid_view
        from completion_datums import check_candidates
        base=cq.Solid.makeBox(10,20,20,(-10,0,0))
        def candidate(zs):
            solid=base
            for y,z in zip((2,12),zs):solid=solid.fuse(cq.Solid.makeBox(7,4,4,(0,y,z)))
            return {v:solid_view(solid.clean(),v) for v in VIEWS}
        a,b=candidate([2,12]),candidate([12,2])
        check_candidates([a,a],["front","top"],"left")
        with self.assertRaisesRegex(ValueError,"前后深度与高度"):
            check_candidates([a,b],["front","top"],"left")

    def test_shipped_combination_course(self):
        path=ROOT/"examples/composite-study.html"
        cases=_embedded_json(path.read_text(),"course-data")["cases"]
        self.assertEqual(len(cases),44)
        self.assertEqual(list(Counter(r["section"] for r in cases).values()),[4]*11)
        for index,row in enumerate(cases):
            with self.subTest(case=row["id"]):
                doc=_embedded_json(decode_case_document(row),"lesson-data")
                validate_projection_contract(doc,require=True)
                validate_workflow(doc)
                f=doc["drawing_workflow"]
                target=(None,*VIEWS)[index%4]
                expected={target} if target else set(VIEWS)
                self.assertEqual(set(f["layout_frames"]),expected)
                self.assertEqual(set(f["given_views"]),set(VIEWS)-expected)
                es={e["id"]:e for e in doc["scene"]["elements"]}
                for v in expected:
                    self.assertTrue(f["centerlines"][v])
                    frame=es["layout-box-"+v]
                    self.assertEqual(frame["hide_after_action_id"],"finish-drawing")
                    if target:
                        self.assertEqual("box-"+v+"-guide-miter" in es,v!="front")
                self.assertNotIn("dimension_contract",doc)
                if index<4:self.reject_bad_constructions(doc,target)

    def reject_bad_constructions(self,doc,target):
        for change in ("frame","center","early","mix","source") if target else ("frame","center","early","mix"):
            bad=deepcopy(doc);es={e["id"]:e for e in bad["scene"]["elements"]}
            v=target or "front";box=es["layout-box-"+v]
            if change=="frame":box["points"][0][0]+=8
            elif change=="center":es[bad["drawing_workflow"]["centerlines"][v][0]["targets"][0]]["line_type"]="hidden"
            elif change=="early":box["hide_after_action_id"]="orient-"+v
            elif change=="mix":bad["timeline"]["actions"][-1]["kind"]="dimension"
            else:
                a=next(a for a in bad["timeline"]["actions"] if a["id"].startswith("make-box-"))
                a["sources"]=[box["id"]]
            with self.assertRaises(ValueError):validate_workflow(bad)


if __name__=="__main__":unittest.main()
