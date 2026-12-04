import json
import unittest
from copy import deepcopy
from pathlib import Path

from dimension_reasoning import section_schemes,validate_scheme
from drawing_capabilities import complex_family,graph,ordered,resolve_problem
from projection_constraints import validate_projection_contract

ROOT=Path(__file__).resolve().parents[1]


class ProblemRouting(unittest.TestCase):
    def test_projection_does_not_depend_on_book_or_exercise_number(self):
        p={"kind":"solid","from_views":True,"goals":["axonometric","complete"]}
        route=resolve_problem(p)
        self.assertEqual(route,resolve_problem({**p,"chapter":"新题","id":"任意编号"}))
        self.assertLess(route.index("transfer"),route.index("orthographic"))
        self.assertNotIn("dimension-audit",route)

    def test_simple_geometry_never_enters_complex_suite(self):
        features=[("add","竖板"),("cut","耳孔")]
        self.assertEqual(complex_family("primitive",features),"")
        self.assertEqual(complex_family("solid",[("cut","单一截面")]),"")
        self.assertEqual(complex_family("solid",[("cut","相同孔组")]*2),"")
        self.assertEqual(complex_family("solid",features),"综合型")
        with self.assertRaises(ValueError):resolve_problem({"kind":"primitive","goals":["dimension"]})

    def test_graph_integrity_and_section_coverage(self):
        g=graph()
        sections=json.loads((ROOT/"references/ch5-sections.json").read_text())
        self.assertEqual([r["section"] for r in sections],[f"5-{i}" for i in range(1,7)])
        for section in sections:ordered(g["nodes"],section["rules"])
        ids=[r[0] for r in json.loads((ROOT/"references/ch56_principles.json").read_text())]
        self.assertEqual(set(ids),set(g["legacy"]))
        with self.assertRaises(ValueError):ordered({"a":{"requires":["b"]},"b":{"requires":["a"]}},["a"])
        with self.assertRaises(ValueError):ordered(g["nodes"],["未登记规则"])

    def test_reference_and_justified_overall_dimensions(self):
        a,b=section_schemes()
        self.assertTrue(validate_scheme(a));self.assertTrue(validate_scheme(b))
        for change in ("missing","redundant","brackets","no-datum","double","wrong-length"):
            s=deepcopy(b)
            if change=="missing":s["dimensions"].pop(0)
            if change=="redundant":s["dimensions"][-1]["mode"]="drive"
            if change=="brackets":s["dimensions"][-1]["label"]="67"
            if change=="no-datum":s["datums"].pop("depth")
            if change=="double":s["dimensions"].append(s["dimensions"][0])
            if change=="wrong-length":s["dimensions"][-1]["value"]=68
            with self.subTest(change=change),self.assertRaises(ValueError):validate_scheme(s)
        a["dimensions"].append(dict(key="竖板高",value=22,mode="drive"))
        with self.assertRaises(ValueError):validate_scheme(a)

    def test_geometry_only_and_certificate_counterexamples(self):
        from builtin_projection import _embedded_json
        from ch56_projection import validate_variants
        import gzip,base64
        raw=(ROOT/"assets/builtin/projection_textbook_cases_ch5_ch6.html").read_text()
        rows=json.loads(gzip.decompress(base64.b64decode(_embedded_json(raw,"chapter-data")["payload"])))["cases"]
        for row in rows:
            m=row["model"];geometry=row["geometry"]
            bad=deepcopy(geometry);bad[0]["image"]="data:image/png;base64,..."
            with self.assertRaises(ValueError):validate_variants(m,bad)
            bad=deepcopy(geometry);v,doc=next(iter(bad[0]["construction"].items()))
            rec=doc["projection_contract"]["strokes"][0]
            src=next(e for e in doc["scene"]["elements"] if e["id"]==rec["target"])
            src["points"][0][0]+=2
            with self.assertRaises(ValueError):validate_variants(m,bad)
            bad=deepcopy(geometry);bad[1]=deepcopy(bad[0]);bad[1]["value"]=m["parameter"]["variant"]
            with self.assertRaises(ValueError):validate_variants(m,bad)


if __name__=="__main__":unittest.main()
