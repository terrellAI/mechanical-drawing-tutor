"""Lossless, bounded gzip/base64 storage for embedded offline lesson HTML."""
from __future__ import annotations

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE

import base64
import binascii
import gzip
import hashlib
import io
import re
import zlib


ENCODING = "gzip-base64"
MAX_DOCUMENT_BYTES = 10_000_000  # Exclusive, matching standalone HTML exports.
ENCODING_FIELDS = ("document_encoding", "document_bytes", "document_sha256")


def encode_case_document(document, label="课件"):
    """Return compressed document plus integrity fields, with stable gzip headers."""
    if not isinstance(document, str) or not document.strip():
        raise ValueError(str(label) + " 缺少完整课件HTML")
    raw = document.encode("utf-8")
    if len(raw) >= MAX_DOCUMENT_BYTES:
        raise ValueError(f"{label} 解压后为 {len(raw):,} 字节，达到或超过10,000,000字节（10MB）。"
                         "请按连贯教学阶段拆分，保留全部三维与作图内容。")
    buffer = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", compresslevel=9, mtime=0, fileobj=buffer) as archive:
        archive.write(raw)
    return dict(document=base64.b64encode(buffer.getvalue()).decode("ascii"),
                document_encoding=ENCODING, document_bytes=len(raw),
                document_sha256=hashlib.sha256(raw).hexdigest())


def decode_case_document(case):
    """Restore the exact UTF-8 document, rejecting damage and over-expansion.

    Plain legacy documents remain readable. Compressed input is one complete
    gzip member: trailing data, truncated data, a wrong length/checksum, invalid
    UTF-8, and more than the declared output bytes are all rejected.
    """
    if not isinstance(case, dict):
        raise ValueError("课件案例必须是对象")
    label = str(case.get("id", "课件"))
    document = case.get("document")
    if not isinstance(document, str) or not document.strip():
        raise ValueError(label + " 缺少内嵌 document")
    encoding = case.get("document_encoding")
    if encoding is None or encoding == "utf-8":
        size = len(document.encode("utf-8"))
        if size >= MAX_DOCUMENT_BYTES:
            raise ValueError(f"{label} 原始HTML为 {size:,} 字节，达到或超过10,000,000字节（10MB），请按教学阶段拆分")
        return document
    if encoding != ENCODING:
        raise ValueError(label + " 使用未知的课件编码")
    expected = case.get("document_bytes")
    digest = case.get("document_sha256")
    if type(expected) is not int or not 0 < expected < MAX_DOCUMENT_BYTES:
        raise ValueError(label + " 的解压字节数必须严格小于10MB且为正整数")
    if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
        raise ValueError(label + " 的原始课件SHA-256无效")
    try:
        packed = base64.b64decode(document.encode("ascii"), validate=True)
        if base64.b64encode(packed).decode("ascii") != document:
            raise ValueError(label + " 的Base64编码不规范")
        inflater = zlib.decompressobj(wbits=31)
        raw = inflater.decompress(packed, expected + 1)
    except (UnicodeError, binascii.Error, zlib.error) as error:
        raise ValueError(label + " 的压缩课件无效或已损坏") from error
    if len(raw) != expected or not inflater.eof or inflater.unused_data or inflater.unconsumed_tail:
        raise ValueError(label + " 的压缩课件长度不符、不完整或含多余数据")
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(label + " 的原始课件SHA-256校验失败")
    try:
        return raw.decode("utf-8")
    except UnicodeError as error:
        raise ValueError(label + " 的原始课件不是有效UTF-8") from error


def decoded_case(case):
    result = {key: value for key, value in case.items() if key not in ENCODING_FIELDS}
    result["document"] = decode_case_document(case)
    return result
