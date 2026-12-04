"""File-size, offline catalog, and lossless course volume regression tests."""
from pathlib import Path
import hashlib
import tempfile
import unittest
from unittest.mock import patch

import course_packaging as api
from size_budget import SizeBudgetError
from html_style import base_style


def styled_fixture(role, body):
    shell = ('<main class="course"><header class="course-header"><p class="eyebrow">课程</p></header>'
             if role=="course" else '<main class="content"><div class="app shell drawing-card"></div>')
    return "<!doctype html><style>"+base_style(role)+"</style>"+shell+body+"</main>"


TEMPLATE = styled_fixture("course", '<script id="course-data" type="application/json">__COURSE_DATA__</script>')
PART_LIMIT = len(TEMPLATE.encode()) + 15000


def course(count=6):
    return dict(edition="textbook", title="离线课程", cases=[
        dict(id=f"ch{3 if i < count // 2 else 4}_case_{i}", title=f"案例{i}",
             document=styled_fixture("lesson","<p>立体投影&lt;&amp;&gt;" + "".join(hashlib.sha256(f"{i}-{n}".encode()).hexdigest() for n in range(100)) + f"{i}</p>"),
             checks=[dict(name="原始几何", passed=True, measured=i, expected=i)])
        for i in range(count)])


class CoursePackagingTests(unittest.TestCase):
    def test_small_course_keeps_one_file_and_case_documents_exactly(self):
        data = course(2)
        with tempfile.TemporaryDirectory() as folder:
            entry = Path(folder) / "course.html"
            files = api.write_course_bundle(data, entry, template=TEMPLATE)
            self.assertEqual(files, [entry])
            self.assertEqual(api.read_course_bundle(entry), data)
            self.assertEqual(api.read_course_payload(entry)["packaging"]["part_count"], 1)

    def test_split_uses_utf8_bytes_and_full_catalog_in_every_volume(self):
        data = course()
        limit = PART_LIMIT
        with tempfile.TemporaryDirectory() as folder:
            entry = Path(folder) / "course.html"
            files = api.write_course_bundle(data, entry, template=TEMPLATE, target_bytes=limit)
            self.assertGreater(len(files), 1)
            self.assertEqual(api.read_course_bundle(entry), data)
            seen = []
            for index, path in enumerate(files, 1):
                self.assertLessEqual(path.stat().st_size, limit)
                payload = api.read_course_payload(path)
                self.assertEqual([c["id"] for c in payload["cases"]], [c["id"] for c in data["cases"]])
                self.assertEqual(payload["packaging"]["part_index"], index)
                for record in payload["cases"]:
                    if "document" in record:
                        self.assertEqual(record["part_file"], path.name)
                        seen.append(record["id"])
                    else:
                        self.assertNotEqual(record["part_file"], path.name)
            self.assertEqual(seen, [c["id"] for c in data["cases"]])

    def test_repacking_removes_only_owned_stale_parts(self):
        data = course()
        with tempfile.TemporaryDirectory() as folder:
            entry = Path(folder) / "course.html"
            old = api.write_course_bundle(data, entry, template=TEMPLATE, target_bytes=PART_LIMIT)
            unrelated = Path(folder) / "other_part_02.html"
            unrelated.write_text("Keep this unrelated file")
            api.write_course_bundle(data, entry, template=TEMPLATE)
            self.assertEqual(api.read_course_bundle(entry), data)
            self.assertTrue(all(not path.exists() for path in old[1:]))
            self.assertTrue(unrelated.is_file())

    def test_oversized_single_lesson_fails_before_creating_output(self):
        data = course(1)
        data["cases"][0]["document"] = "图" * (api.MAX_FILE_BYTES // 3 + 1)
        with tempfile.TemporaryDirectory() as folder:
            entry = Path(folder) / "new" / "course.html"
            with self.assertRaisesRegex(ValueError, "达到或超过10,000,000"):
                api.write_course_bundle(data, entry, template=TEMPLATE)
            self.assertFalse(entry.parent.exists())

    def test_file_equal_to_limit_is_rejected(self):
        data = course(1)
        data["padding"] = ""
        actual_size = len(api.render_course_volumes(data, "course.html", template=TEMPLATE)[0][1])
        # The catalog stays readable outside compression. Pad that metadata so
        # the actual compressed HTML file is exactly at the exclusive limit.
        data["padding"] = "x" * (api.MAX_FILE_BYTES - actual_size)
        with self.assertRaisesRegex(ValueError, "达到或超过10,000,000"):
            api.render_course_volumes(data, "course.html", template=TEMPLATE)

    def test_existing_unrelated_part_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            entry = Path(folder) / "course.html"
            unrelated = Path(folder) / "course_part_02.html"
            unrelated.write_text("An unrelated user file", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                api.write_course_bundle(course(), entry, template=TEMPLATE, target_bytes=PART_LIMIT)
            self.assertEqual(unrelated.read_text(), "An unrelated user file")
            self.assertFalse(entry.exists())

    def test_old_catalog_does_not_authorize_deleting_an_unrelated_file(self):
        with tempfile.TemporaryDirectory() as folder:
            entry = Path(folder) / "course.html"
            parts = api.write_course_bundle(course(), entry, template=TEMPLATE, target_bytes=PART_LIMIT)
            parts[1].write_text("An unrelated replacement", encoding="utf-8")
            api.write_course_bundle(course(), entry, template=TEMPLATE)
            self.assertEqual(parts[1].read_text(), "An unrelated replacement")

    def test_concurrent_edit_of_old_part_is_preserved_before_publishing(self):
        with tempfile.TemporaryDirectory() as folder:
            entry = Path(folder) / "course.html"
            parts = api.write_course_bundle(course(), entry, template=TEMPLATE, target_bytes=PART_LIMIT)
            original_entry = entry.read_bytes()
            original_temporary = tempfile.NamedTemporaryFile
            triggered = False

            def editing_temporary(*args, **kwargs):
                nonlocal triggered
                if not triggered:
                    parts[1].write_text("USER EDITED CONTENT", encoding="utf-8")
                    triggered = True
                return original_temporary(*args, **kwargs)

            with patch("course_packaging.tempfile.NamedTemporaryFile", side_effect=editing_temporary):
                with self.assertRaises(FileExistsError):
                    api.write_course_bundle(course(), entry, template=TEMPLATE)
            self.assertEqual(parts[1].read_text(), "USER EDITED CONTENT")
            self.assertEqual(entry.read_bytes(), original_entry)

    def test_missing_volume_and_metadata_mismatch_are_not_silent(self):
        with tempfile.TemporaryDirectory() as folder:
            entry = Path(folder) / "course.html"
            files = api.write_course_bundle(course(), entry, template=TEMPLATE, target_bytes=PART_LIMIT)
            second = files[1]
            original = second.read_bytes()
            second.unlink()
            with self.assertRaises(FileNotFoundError):
                api.read_course_bundle(entry)
            second.write_bytes(original)
            payload = api.read_course_payload(second)
            payload["cases"][0]["title"] = "Different catalog"
            second.write_text(TEMPLATE.replace("__COURSE_DATA__", api._safe_json(payload)))
            with self.assertRaisesRegex(ValueError, "Mismatched volume catalog"):
                api.read_course_bundle(entry)

    def test_rejects_unsafe_volume_paths_before_reading_them(self):
        for name in ("../course.html", "https://example.test/a.html", "/tmp/a.html", "x\\a.html", "a.html#case=x"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                api.render_course_volumes(course(), name, template=TEMPLATE)

    def test_legacy_course_can_be_repacked_without_regenerating_documents(self):
        data = course()
        with tempfile.TemporaryDirectory() as folder:
            entry = Path(folder) / "course.html"
            entry.write_text(TEMPLATE.replace("__COURSE_DATA__", api._safe_json(data)), encoding="utf-8")
            original = api.read_course_bundle(entry)
            api.write_course_bundle(original, entry, template=TEMPLATE, target_bytes=PART_LIMIT)
            self.assertEqual(api.read_course_bundle(entry), original)

    def test_compressed_course_keeps_full_catalog_in_one_html_when_it_fits(self):
        data = course(20)
        with tempfile.TemporaryDirectory() as folder:
            entry = Path(folder) / "course.html"
            files = api.write_course_bundle(data, entry, template=TEMPLATE)
            self.assertEqual(files, [entry])
            stored = api.read_course_payload(entry)
            self.assertTrue(all(case["document_encoding"] == "gzip-base64" for case in stored["cases"]))
            self.assertEqual(api.read_course_bundle(entry), data)

    def test_default_prefers_one_html_even_between_9_5_and_10_mb(self):
        data = course(2)
        data["padding"] = ""
        start = len(api.render_course_volumes(data, "course.html", template=TEMPLATE)[0][1])
        data["padding"] = "x" * (9_700_000 - start)
        files = api.render_course_volumes(data, "course.html", template=TEMPLATE)
        self.assertEqual(len(files), 1)
        self.assertEqual(len(files[0][1]), 9_700_000)

    def test_course_export_checks_entire_destination_before_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            for index in range(3):
                with (Path(folder) / f"existing-{index}.bin").open("wb") as handle:
                    handle.truncate(9_999_999)
            (Path(folder) / "three-bytes.txt").write_bytes(b"123")
            entry = Path(folder) / "course.html"
            with self.assertRaises(SizeBudgetError):
                api.write_course_bundle(course(1), entry, template=TEMPLATE)
            self.assertFalse(entry.exists())
            self.assertEqual((Path(folder) / "three-bytes.txt").read_bytes(), b"123")


if __name__ == "__main__":
    unittest.main()
