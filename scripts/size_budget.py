#!/usr/bin/env python3
"""Check exact delivered-file sizes without changing or deleting any files.

Each file must be strictly smaller than 10,000,000 bytes. The complete
installation/export folder must total at most 30,000,000 bytes. Only explicit
version-control, dependency-environment and development-cache directories are
excluded; course HTML, assets, examples, source and unknown user files count.
Measurements use file bytes, not allocated blocks or a compressed ZIP's size.
Symlinked deliverables are rejected, never followed.
"""
from __future__ import annotations

import argparse
from collections.abc import Mapping
import json
import os
from pathlib import Path
import re
import stat


MAX_FILE_BYTES = 10_000_000  # Exclusive: an exactly 10 MB file is rejected.
MAX_PROJECT_BYTES = 30_000_000  # Inclusive: an exactly 30 MB folder is accepted.
IGNORED_DIRS = frozenset({
    ".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".venv", "node_modules",
})


class SizeBudgetError(ValueError):
    """A planned export violates a size or path constraint; nothing was written."""

    def __init__(self, report):
        self.report = report
        super().__init__(report["message"] + "\n" + "\n".join(report["errors"]))


def _root_path(root):
    # Do not resolve symlinks here: their presence must remain detectable.
    return Path(root).expanduser().absolute()


def _scan_files(root):
    files, errors, ignored = {}, [], []
    if root.is_symlink():
        return files, ["项目根目录不能是符号链接：" + str(root)], ignored
    if not root.exists():
        return files, errors, ignored
    if not root.is_dir():
        return files, ["项目根路径必须是文件夹：" + str(root)], ignored
    pending = [root]
    while pending:
        folder = pending.pop()
        try:
            with os.scandir(folder) as scan:
                entries = sorted(scan, key=lambda item: item.name)
        except OSError as error:
            errors.append("无法读取目录 " + str(folder) + "：" + str(error))
            continue
        for entry in entries:
            path = Path(entry.path)
            relative = path.relative_to(root).as_posix()
            try:
                info = entry.stat(follow_symlinks=False)
            except OSError as error:
                errors.append("无法读取文件信息 " + relative + "：" + str(error))
                continue
            # .git can also be a worktree metadata file. Other exclusions are
            # directory-only so an unrelated file named node_modules counts.
            if entry.name == ".git" or (entry.name in IGNORED_DIRS and stat.S_ISDIR(info.st_mode)):
                ignored.append(relative)
            elif stat.S_ISLNK(info.st_mode):
                errors.append("交付目录不允许符号链接，未跟随或计入目标：" + relative)
            elif stat.S_ISDIR(info.st_mode):
                pending.append(path)
            elif stat.S_ISREG(info.st_mode):
                files[relative] = info.st_size
            else:
                errors.append("交付目录只允许普通文件和文件夹：" + relative)
    return files, errors, sorted(ignored)


def _report(root, files, filesystem_errors, ignored, *, planned=False, current_total_bytes=None):
    total = sum(files.values())
    oversized = []
    errors = list(filesystem_errors)
    for name, size in sorted(files.items()):
        if size >= MAX_FILE_BYTES:
            message = (f"检测到 {name} 为 {size:,} 字节（{size / 1_000_000:.6f}MB），"
                       "达到或超过10MB。请按章节、完整案例或连贯教学阶段拆分为多个严格小于10MB的文件。")
            oversized.append(dict(path=name, bytes=size, message=message))
            errors.append(message)
    over_project = total > MAX_PROJECT_BYTES
    if over_project:
        errors.append(f"项目总文件夹为 {total:,} 字节（{total / 1_000_000:.6f}MB），"
                      f"超过30MB（30,000,000字节），超出 {total - MAX_PROJECT_BYTES:,} 字节。请先无损压缩HTML、复用重复资源或去除不属于交付的冗余副本；"
                      "仅拆分文件不能减少项目总量，不得删减案例、三维精度或教学步骤。")
    ready = not errors
    report = dict(
        ready=ready, status="ready" if ready else "invalid", root=str(root),
        exists=root.exists(), planned=planned,
        total_bytes=total, file_count=len(files),
        max_file_bytes=MAX_FILE_BYTES, file_size_rule="bytes < 10000000",
        max_project_bytes=MAX_PROJECT_BYTES, project_size_rule="total_bytes <= 30000000",
        scope="All installation/export files; explicit development metadata and cache directories excluded",
        ignored_dirs=sorted(IGNORED_DIRS), ignored_paths=ignored,
        files=[dict(path=name, bytes=size) for name, size in sorted(files.items())],
        oversized_files=oversized, project_over_budget=over_project,
        project_over_by_bytes=max(0, total - MAX_PROJECT_BYTES),
        filesystem_errors=list(filesystem_errors), errors=errors,
        message="文件及项目总量均符合体积约束。" if ready else "文件或项目总量未通过体积约束，请先优化后再交付。",
    )
    if current_total_bytes is not None:
        report["current_total_bytes"] = current_total_bytes
        report["delta_bytes"] = total - current_total_bytes
    return report


def measure_project(root):
    """Return a read-only report for every non-cache file beneath ``root``.

    A missing root is an empty project; ``exists`` is false in that case.
    Invalid paths, symlinks and inaccessible entries make ``ready`` false so
    incomplete measurements cannot be mistaken for a passing size check.
    """
    root = _root_path(root)
    files, errors, ignored = _scan_files(root)
    return _report(root, files, errors, ignored)


def check_project_budget(root):
    """Return the measured budget status; no file is created or changed."""
    return measure_project(root)


def _relative_name(value):
    name = value.as_posix() if isinstance(value, Path) else value
    if (not isinstance(name, str) or not name or "\\" in name or "\x00" in name
            or name.startswith("/") or re.match(r"^[A-Za-z]:", name)
            or any(part in ("", ".", "..") for part in name.split("/"))):
        raise ValueError("计划路径必须是安全的项目内相对文件路径：" + repr(value))
    if any(part in IGNORED_DIRS for part in name.split("/")):
        raise ValueError("交付文件不能写入体积统计排除的开发目录：" + name)
    return name


def _check_target(root, name):
    current = root
    parts = name.split("/")
    for index, part in enumerate(parts):
        current = current / part
        if current.is_symlink():
            raise ValueError("计划路径不能经过符号链接：" + name)
        if current.exists():
            if index < len(parts) - 1 and not current.is_dir():
                raise ValueError("计划文件的父路径不是文件夹：" + name)
            if index == len(parts) - 1 and not current.is_file():
                raise ValueError("计划路径必须指定普通文件，不能覆盖文件夹：" + name)


def validate_planned_writes(root, writes, removals=()):
    """Check a complete write plan and return its projected budget report.

    ``writes`` maps safe relative filenames to encoded ``bytes`` or exact
    nonnegative byte counts. Existing files at those names are replaced in the
    calculation; ``removals`` names individual files the caller owns and will
    remove. This function does not authorize deletion or perform any mutations.
    All other existing files, including unrelated user files, still count.
    A failing plan raises :class:`SizeBudgetError` before creating directories.
    """
    root = _root_path(root)
    existing, scan_errors, ignored = _scan_files(root)
    current_total = sum(existing.values())
    errors = list(scan_errors)
    normalized, removed = {}, set()
    if not isinstance(writes, Mapping):
        errors.append("writes 必须是相对文件路径到bytes或整数大小的映射")
    else:
        for path, value in writes.items():
            try:
                name = _relative_name(path)
                _check_target(root, name)
                if name in normalized:
                    raise ValueError("计划写入路径重复：" + name)
                if isinstance(value, bytes):
                    size = len(value)
                elif type(value) is int and value >= 0:
                    size = value
                else:
                    raise ValueError("计划内容必须是已编码bytes或非负整数字节数：" + name)
                normalized[name] = size
            except ValueError as error:
                errors.append(str(error))
    if isinstance(removals, (str, bytes, Path)):
        errors.append("removals 必须是相对文件路径的集合，不能是单个字符串或路径")
    else:
        try:
            for path in removals:
                try:
                    name = _relative_name(path)
                    _check_target(root, name)
                    if name in normalized:
                        raise ValueError("同一路径不能同时写入和删除：" + name)
                    removed.add(name)
                except ValueError as error:
                    errors.append(str(error))
        except TypeError:
            errors.append("removals 必须是可遍历的相对文件路径集合")
    projected = {name: size for name, size in existing.items() if name not in removed}
    projected.update(normalized)
    for name in projected:
        pieces = name.split("/")
        for end in range(1, len(pieces)):
            parent = "/".join(pieces[:end])
            if parent in projected:
                errors.append("计划文件与父路径冲突：" + parent + " / " + name)
    report = _report(root, projected, errors, ignored, planned=True, current_total_bytes=current_total)
    report["planned_writes"] = [dict(path=name, bytes=size) for name, size in sorted(normalized.items())]
    report["planned_removals"] = sorted(removed)
    if not report["ready"]:
        raise SizeBudgetError(report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent,
                        help="Complete installation/export project folder")
    parser.add_argument("--json", action="store_true", help="Print the full machine-readable measurement")
    args = parser.parse_args(argv)
    report = check_project_budget(args.root)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(report["message"])
        print(f"项目：{report['root']}\n计入 {report['file_count']} 个文件，"
              f"合计 {report['total_bytes']:,} 字节（{report['total_bytes'] / 1_000_000:.6f}MB）。")
        print("约束：每文件 < 10,000,000 字节；项目总量 ≤ 30,000,000 字节。")
        for message in report["errors"]:
            print(message)
    return 0 if report["ready"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
