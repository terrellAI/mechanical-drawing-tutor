#!/usr/bin/env python3
"""Keep seven fixed offline resources available after suffix-based filtering.

The JSON contains lossless data, original paths and SHA-256 checksums. It does
not contain executable test scripts. Native resources take priority; missing
resources can be read directly from the bundle or restored without overwriting
existing user files. All operations use only the Python standard library.
"""
from __future__ import annotations

# BEGIN OFFLINE COURSE SOURCE
if __package__:
    from .release_support import source_path as _course_source_path
else:
    from release_support import source_path as _course_source_path
__file__ = _course_source_path(__file__)
# END OFFLINE COURSE SOURCE

import argparse
import base64
import binascii
from contextlib import contextmanager
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import tempfile

if __package__:
    from .size_budget import MAX_FILE_BYTES, MAX_PROJECT_BYTES, check_project_budget, validate_planned_writes
else:
    try:
        from size_budget import MAX_FILE_BYTES, MAX_PROJECT_BYTES, check_project_budget, validate_planned_writes
    except ModuleNotFoundError as error:
        if error.name != "size_budget":
            raise
        # -I / -P intentionally omit the script directory from sys.path. Load
        # this one known sibling without weakening the interpreter's flags.
        _spec = importlib.util.spec_from_file_location("drawing_portable_size_budget", Path(__file__).with_name("size_budget.py"))
        _budget_module = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(_budget_module)
        MAX_FILE_BYTES = _budget_module.MAX_FILE_BYTES
        MAX_PROJECT_BYTES = _budget_module.MAX_PROJECT_BYTES
        check_project_budget = _budget_module.check_project_budget
        validate_planned_writes = _budget_module.validate_planned_writes


ROOT = Path(__file__).resolve().parent.parent
BUNDLE_PATH = "assets/portable-resources.json"
ACCEPTED_SUFFIXES = frozenset({".md", ".py", ".js", ".json", ".html", ".txt"})
RESOURCE_PATHS = (
    ".gitignore", "VERSION", "agents/openai.yaml", "assets/icon.svg",
    "assets/projection-layout-reference.webp", "assets/vendor/pako.LICENSE",
    "examples/three-rib-bracket.step",
)


class PortableResourceError(ValueError):
    """A required resource or its lossless representation is invalid."""


def _root_path(root):
    value = Path(ROOT if root is None else root).expanduser().absolute()
    if value.is_symlink() or not value.is_dir():
        raise PortableResourceError("资源根目录必须是实际存在的文件夹，不能是符号链接：" + str(value))
    return value


def _resource_name(relative_path):
    name = relative_path.as_posix() if isinstance(relative_path, Path) else relative_path
    if not isinstance(name, str) or name not in RESOURCE_PATHS:
        raise PortableResourceError("只允许读取或恢复预先声明的7个资源路径：" + repr(relative_path))
    return name


def _checked_path(root, name):
    # Callers use a fixed internal path or a relative path from the tree scan.
    current = root
    parts = name.split("/")
    for index, part in enumerate(parts):
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode):
            raise PortableResourceError("资源路径不能经过符号链接：" + name)
        expected = stat.S_ISREG if index == len(parts) - 1 else stat.S_ISDIR
        if not expected(info.st_mode):
            raise PortableResourceError("资源必须是普通文件，父路径必须是文件夹：" + name)
    return current


def _bounded_bytes(path, label):
    if path.stat().st_size >= MAX_FILE_BYTES:
        raise PortableResourceError(label + " 达到或超过10,000,000字节，请先优化或拆分")
    with path.open("rb") as stream:
        raw = stream.read(MAX_FILE_BYTES)
    if len(raw) >= MAX_FILE_BYTES:
        raise PortableResourceError(label + " 达到或超过10,000,000字节，请先优化或拆分")
    return raw


def _native_bytes(root, name):
    path = _checked_path(root, name)
    return _bounded_bytes(path, name) if path.exists() else None


def _unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise PortableResourceError("资源包JSON包含重复字段：" + str(key))
        value[key] = item
    return value


def _load_bundle(root):
    path = _checked_path(root, BUNDLE_PATH)
    if not path.exists():
        raise PortableResourceError("缺少 " + BUNDLE_PATH + "，请重新下载完整分发文件；维护者可用 --refresh 从原始资源重建")
    try:
        payload = json.loads(_bounded_bytes(path, BUNDLE_PATH).decode("utf-8"), object_pairs_hook=_unique_object)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise PortableResourceError("资源包不是有效的UTF-8 JSON") from error
    if not isinstance(payload, dict) or set(payload) != {"schema_version", "resources"}:
        raise PortableResourceError("资源包字段不符合固定格式")
    if type(payload["schema_version"]) is not int or payload["schema_version"] != 1:
        raise PortableResourceError("不支持此资源包schema_version")
    records = payload["resources"]
    if not isinstance(records, dict) or set(records) != set(RESOURCE_PATHS):
        raise PortableResourceError("资源包必须且只能包含预先声明的7个资源路径")
    decoded = {}
    for name in RESOURCE_PATHS:
        record = records[name]
        if not isinstance(record, dict) or set(record) != {"encoding", "bytes", "sha256", "data"}:
            raise PortableResourceError(name + " 的资源记录字段无效")
        size, digest, encoded = record["bytes"], record["sha256"], record["data"]
        if type(size) is not int or not 0 <= size < MAX_FILE_BYTES:
            raise PortableResourceError(name + " 的字节数必须是小于10,000,000的非负整数")
        if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
            raise PortableResourceError(name + " 的SHA-256格式无效")
        if record["encoding"] != "base64" or not isinstance(encoded, str) or len(encoded) != 4 * ((size + 2) // 3):
            raise PortableResourceError(name + " 的Base64编码或声明长度无效")
        try:
            raw = base64.b64decode(encoded.encode("ascii"), validate=True)
        except (UnicodeError, binascii.Error) as error:
            raise PortableResourceError(name + " 的Base64内容无效") from error
        if len(raw) != size or base64.b64encode(raw).decode("ascii") != encoded:
            raise PortableResourceError(name + " 的Base64内容不规范或字节数不符")
        if hashlib.sha256(raw).hexdigest() != digest:
            raise PortableResourceError(name + " 的SHA-256校验失败，请重新获取完整资源包")
        decoded[name] = raw
    if sum(map(len, decoded.values())) > MAX_PROJECT_BYTES:
        raise PortableResourceError("资源恢复后超过30,000,000字节，请先优化")
    return decoded


def _distribution_profile(root):
    """Enforce the observed, explicit six-suffix distribution contract."""
    budget = check_project_budget(root)
    included, excluded, unsupported = [], [], []
    errors = list(budget["errors"])
    for item in budget["files"]:
        name = item["path"]
        if Path(name).suffix in ACCEPTED_SUFFIXES:
            included.append(item)
        elif name in RESOURCE_PATHS:
            excluded.append(name)
        else:
            unsupported.append(name)
    if unsupported:
        errors.append("小红书分发格式不支持这些文件，不能静默丢弃：" + "、".join(unsupported))
    script_js = [item["path"] for item in included if item["path"].startswith("scripts/") and item["path"].endswith(".js")]
    if script_js:
        try:
            package_path = _checked_path(root, "scripts/package.json")
            package = json.loads(_bounded_bytes(package_path, "scripts/package.json").decode("utf-8"), object_pairs_hook=_unique_object)
            if not isinstance(package, dict) or package.get("type") != "commonjs":
                raise PortableResourceError("scripts/package.json 必须明确设置 type 为 commonjs")
        except (OSError, ValueError) as error:
            errors.append("scripts/下的.js测试需要CommonJS配置：" + str(error))
    profile = dict(
        ready=not errors, accepted_suffixes=sorted(ACCEPTED_SUFFIXES),
        included_files=included, excluded_native_resources=excluded,
        unsupported_files=unsupported, expected_file_count=len(included),
        expected_total_bytes=sum(item["bytes"] for item in included),
        errors=errors,
    )
    return profile, budget


def _require_distribution_profile(root):
    profile, _ = _distribution_profile(root)
    if not profile["ready"]:
        raise PortableResourceError("项目未通过小红书格式检查：\n" + "\n".join(profile["errors"]))
    return profile


def read_resource_bytes(relative_path, *, root=None):
    """Read an exact native resource, or its verified lossless JSON copy."""
    root, name = _root_path(root), _resource_name(relative_path)
    native = _native_bytes(root, name)
    return native if native is not None else _load_bundle(root)[name]


@contextmanager
def resource_path(relative_path, *, root=None):
    """Yield an original-suffix path for consumers such as a STEP importer.

    Temporary fallback files live outside the skill and are removed even when
    the consumer raises an error. Existing originals are never changed.
    """
    root, name = _root_path(root), _resource_name(relative_path)
    native = _native_bytes(root, name)
    if native is not None:
        yield root / name
        return
    raw = _load_bundle(root)[name]
    with tempfile.TemporaryDirectory(prefix="drawing-resource-") as directory:
        target = Path(directory) / Path(name).name
        target.write_bytes(raw)
        yield target


def verify_resources(*, root=None):
    """Check filtered-distribution readiness without writing files.

    A valid complete bundle is required. Customized existing originals are
    reported separately and preserved; they do not invalidate a sound bundle.
    """
    result = dict(ready=False, status="invalid", schema_version=1,
                  bundle=BUNDLE_PATH, resources=[], missing=[], native_missing=[],
                  native_differences=[], errors=[])
    try:
        root = _root_path(root)
    except (OSError, ValueError) as error:
        result["errors"].append(str(error))
        return result
    result["root"] = str(root)
    profile, budget = _distribution_profile(root)
    result["distribution_profile"] = profile
    result["project_size_budget"] = budget
    result["errors"].extend(profile["errors"])
    try:
        bundled = _load_bundle(root)
    except (OSError, ValueError) as error:
        result["errors"].append(str(error))
        bundled = {}
    for name in RESOURCE_PATHS:
        try:
            native = _native_bytes(root, name)
            if native is None:
                result["native_missing"].append(name)
            if native is not None and name in bundled and native != bundled[name]:
                result["native_differences"].append(name)
            raw = native if native is not None else bundled.get(name)
            source = "native" if native is not None else "bundle" if raw is not None else "missing"
            if raw is None:
                result["missing"].append(name)
            result["resources"].append(dict(path=name, source=source,
                bytes=len(raw) if raw is not None else None,
                sha256=hashlib.sha256(raw).hexdigest() if raw is not None else None))
        except (OSError, ValueError) as error:
            result["missing"].append(name)
            result["errors"].append(str(error))
    result["ready"] = not result["errors"] and not result["missing"]
    result["export_ready"] = result["ready"] and not result["native_differences"]
    result["status"] = "ready" if result["ready"] else "invalid"
    result["message"] = "7个资源均可读取；平台过滤的资源由JSON完整提供。" if result["ready"] else "资源包未通过检查，请重新获取完整分发文件。"
    return result


def refresh_bundle(*, root=None):
    """Build a deterministic bundle from all seven native originals."""
    root = _root_path(root)
    records = {}
    for name in RESOURCE_PATHS:
        raw = _native_bytes(root, name)
        if raw is None:
            raise PortableResourceError("刷新资源包需要原始文件：" + name)
        records[name] = dict(encoding="base64", bytes=len(raw),
            sha256=hashlib.sha256(raw).hexdigest(), data=base64.b64encode(raw).decode("ascii"))
    raw = (json.dumps(dict(schema_version=1, resources=records), ensure_ascii=False,
                      sort_keys=True, indent=2) + "\n").encode("utf-8")
    validate_planned_writes(root, {BUNDLE_PATH: raw})
    _require_distribution_profile(root)
    target = _checked_path(root, BUNDLE_PATH)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(prefix=".portable-", suffix=".tmp", dir=target.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(raw)
        _checked_path(root, BUNDLE_PATH)
        validate_planned_writes(root, {BUNDLE_PATH: raw}, removals=[temporary.relative_to(root)])
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    report = verify_resources(root=root)
    report.update(bundle_bytes=len(raw), bundle_sha256=hashlib.sha256(raw).hexdigest())
    return report


def restore_resources(*, root=None):
    """Restore only missing originals, preserving existing user files."""
    root = _root_path(root)
    bundled = _load_bundle(root)  # Verify every record before creating anything.
    pending = {name: raw for name, raw in bundled.items() if _native_bytes(root, name) is None}
    validate_planned_writes(root, pending)
    _require_distribution_profile(root)
    restored = []
    for name in list(pending):
        # Recheck after preflight: a user may have created an original meanwhile.
        remaining = {key: value for key, value in pending.items() if _native_bytes(root, key) is None}
        validate_planned_writes(root, remaining)
        if name not in remaining:
            continue
        target = _checked_path(root, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(prefix=".portable-", suffix=".tmp", dir=target.parent, delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(bundled[name])
            _checked_path(root, name)
            # A hard link publishes complete bytes without replacing a file that
            # appeared concurrently. Both paths are on the same filesystem.
            try:
                os.link(temporary, target)
            except FileExistsError:
                pass
            else:
                restored.append(name)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    report = verify_resources(root=root)
    report.update(restored=restored, preserved=[name for name in RESOURCE_PATHS if name not in restored])
    return report


def _export_destination(destination, root):
    target = Path(destination).expanduser().absolute()
    if target.resolve().is_relative_to(root.resolve()):
        raise PortableResourceError("小红书导出目录必须位于源项目之外，避免重复打包和累计体积")
    if any(path.is_symlink() for path in (target, *target.parents)):
        raise PortableResourceError("导出目录及父路径不能经过符号链接")
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise PortableResourceError("小红书导出目录必须不存在或为空，不覆盖已有文件：" + str(target))
    return target


def export_xiaohongshu(destination, *, root=None):
    """Copy an exact, size-checked six-suffix distribution outside the source.

    The seven excluded originals are already present, byte for byte, inside
    the JSON. Unknown unsupported files or a stale bundle stop the export.
    """
    root = _root_path(root)
    target = _export_destination(destination, root)
    source = verify_resources(root=root)
    if not source["ready"]:
        raise PortableResourceError("源项目未通过分发检查：\n" + "\n".join(source["errors"]))
    if source["native_differences"]:
        raise PortableResourceError("原始资源已有变更，请先用 --refresh 更新JSON，避免分发旧内容：" + "、".join(source["native_differences"]))
    profile = source["distribution_profile"]
    content = {item["path"]: _bounded_bytes(_checked_path(root, item["path"]), item["path"])
               for item in profile["included_files"]}
    planned = validate_planned_writes(target, content)
    # Validate the exact bytes selected for export before creating a destination.
    html = {name:raw for name,raw in content.items() if name.lower().endswith(".html")}
    if html:
        try:
            from .html_style import SOURCE_TEMPLATES, validate_deliverable
        except ImportError:
            spec=importlib.util.spec_from_file_location("drawing_export_html_style", Path(__file__).with_name("html_style.py"))
            style=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(style)
            SOURCE_TEMPLATES,validate_deliverable=style.SOURCE_TEMPLATES,style.validate_deliverable
        for name,raw in html.items():
            if name not in SOURCE_TEMPLATES:
                try:
                    validate_deliverable(raw.decode("utf-8"))
                except ValueError as error:
                    raise PortableResourceError(f"{name}: {error}") from error
    # No source or destination write happens before all validation above.
    _export_destination(target, root)
    target.mkdir(parents=True, exist_ok=True)
    expected = []
    for name, raw in content.items():
        path = _checked_path(target, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
        expected.append(dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
    verified = verify_resources(root=target)
    return dict(
        ready=verified["ready"], status="ready" if verified["ready"] else "invalid",
        destination=str(target), expected_files=expected, file_count=len(expected),
        total_bytes=planned["total_bytes"], accepted_suffixes=sorted(ACCEPTED_SUFFIXES),
        dropped_native_resources=profile["excluded_native_resources"],
        bundled_resource_paths=list(RESOURCE_PATHS),
        errors=verified["errors"],
        project_size_budget={key: verified["project_size_budget"][key] for key in
            ("ready", "file_count", "total_bytes", "max_file_bytes", "max_project_bytes")},
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--check", action="store_true", help="Verify the resource bundle and availability (default)")
    actions.add_argument("--restore", action="store_true", help="Restore missing original files without overwriting existing files")
    actions.add_argument("--refresh", action="store_true", help="Rebuild the JSON from all seven original files (maintainers)")
    actions.add_argument("--export-xiaohongshu", type=Path, metavar="OUT", help="Export supported files to an empty directory outside the source project")
    parser.add_argument("--root", type=Path, default=ROOT, help="Complete skill project folder")
    args = parser.parse_args(argv)
    try:
        if args.export_xiaohongshu is not None:
            report = export_xiaohongshu(args.export_xiaohongshu, root=args.root)
        else:
            operation = refresh_bundle if args.refresh else restore_resources if args.restore else verify_resources
            report = operation(root=args.root)
    except (OSError, ValueError) as error:
        report = dict(ready=False, status="invalid", errors=[str(error)],
                      message="资源操作失败；请检查文件完整性和项目体积。")
        if hasattr(error, "report"):
            report["size_budget"] = error.report
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ready"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
