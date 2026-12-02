"""Exact restoration and corruption boundaries for compressed lesson storage."""
import base64
import gzip
import hashlib
import unittest

from lesson_codec import ENCODING, MAX_DOCUMENT_BYTES, encode_case_document, decode_case_document


DOCUMENT = '<!doctype html>\n<title>正投影</title><script>const label="</script> & 三维";</script>\n'


class LessonCodecTests(unittest.TestCase):
    def test_exact_unicode_newlines_and_script_text_round_trip(self):
        record = encode_case_document(DOCUMENT)
        self.assertEqual(record["document_encoding"], ENCODING)
        self.assertEqual(record["document_bytes"], len(DOCUMENT.encode("utf-8")))
        self.assertEqual(decode_case_document(record), DOCUMENT)
        self.assertEqual(encode_case_document(DOCUMENT), record)

    def test_legacy_plain_document_stays_supported(self):
        self.assertEqual(decode_case_document(dict(document=DOCUMENT)), DOCUMENT)

    def test_corrupt_encoding_data_length_digest_are_rejected(self):
        mutations = [dict(document_encoding="unknown"), dict(document="bad!base64"),
                     dict(document_bytes=1), dict(document_bytes=MAX_DOCUMENT_BYTES),
                     dict(document_bytes=True), dict(document_sha256="0" * 64),
                     dict(document_sha256="bad")]
        for fields in mutations:
            record = encode_case_document(DOCUMENT)
            record.update(fields)
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                decode_case_document(record)

    def test_crc_truncation_trailing_data_and_extra_members_are_rejected(self):
        record = encode_case_document(DOCUMENT)
        packed = base64.b64decode(record["document"])
        for bad in (packed[:-1], packed[:-8] + bytes([packed[-8] ^ 1]) + packed[-7:],
                    packed + b"junk", packed + packed):
            damaged = dict(record, document=base64.b64encode(bad).decode("ascii"))
            with self.subTest(size=len(bad)), self.assertRaises(ValueError):
                decode_case_document(damaged)

    def test_expansion_is_bounded_by_declared_bytes(self):
        record = encode_case_document("x" * 2_000_000)
        record["document_bytes"] = 20
        with self.assertRaises(ValueError):
            decode_case_document(record)

    def test_non_utf8_payload_cannot_be_loaded(self):
        raw = b"\xff\xfe"
        record = dict(document_encoding=ENCODING, document_bytes=len(raw),
                      document_sha256=hashlib.sha256(raw).hexdigest(),
                      document=base64.b64encode(gzip.compress(raw, mtime=0)).decode("ascii"))
        with self.assertRaisesRegex(ValueError, "UTF-8"):
            decode_case_document(record)

    def test_raw_document_at_limit_requires_staged_lessons(self):
        with self.assertRaisesRegex(ValueError, "拆分"):
            encode_case_document("x" * MAX_DOCUMENT_BYTES)


if __name__ == "__main__":
    unittest.main()
