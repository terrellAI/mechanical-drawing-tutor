"""User-facing HTML must not acquire a separate theme, including during export."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from course_packaging import write_course_bundle
from html_style import BASES, ROOT, validate_html
from test_course_packaging import TEMPLATE, course


class StyleContractTests(unittest.TestCase):
    def test_each_installed_page_family_uses_the_reference(self):
        for name in BASES:
            with self.subTest(name=name):
                doc=(ROOT/BASES[name][0]).read_text()
                self.assertEqual(validate_html(doc),name)

    def test_reject_a_recolored_template(self):
        with self.assertRaisesRegex(ValueError,"风格不合格"):
            validate_html(TEMPLATE.replace("#0071e3","#006d64"))

    def test_reject_extra_inline_external_or_mobile_only_theme(self):
        for bad in (
                TEMPLATE.replace("<main",'<main style="background: red"',1),
                TEMPLATE+'<link rel="stylesheet" href="custom.css">',
                TEMPLATE+"<style>body{font:30px serif}</style>",
                TEMPLATE.replace("<style>",'<style media="print">',1)):
            with self.subTest(),self.assertRaisesRegex(ValueError,"风格不合格"):
                validate_html(bad,"course")

    def test_reject_correct_styles_applied_to_the_wrong_shell(self):
        with self.assertRaisesRegex(ValueError,"风格不合格"):
            validate_html(TEMPLATE.replace('main class="course"','main class="alternative"'),"course")

    def test_nested_custom_theme_stops_export_before_writes(self):
        payload=course(2)
        payload["cases"][1]["document"]=payload["cases"][1]["document"].replace("#f5f5f7","#f3f6f4")
        with TemporaryDirectory() as tmp:
            target=Path(tmp)/"drawing.html"
            with self.assertRaisesRegex(ValueError,"风格不合格"):
                write_course_bundle(payload,target,template=TEMPLATE)
            self.assertFalse(target.exists())

    def test_course_packaging_rejects_a_custom_wrapper(self):
        with TemporaryDirectory() as tmp:
            target=Path(tmp)/"drawing.html"
            with self.assertRaisesRegex(ValueError,"风格不合格"):
                write_course_bundle(course(1),target,template=TEMPLATE.replace("#0071e3","#006d64"))
            self.assertFalse(target.exists())


if __name__=="__main__":
    unittest.main()
