#!/usr/bin/env python3
"""Fully unpack the current four benchmark archive packages.

The extraction target is a derived workspace:
    data/derived/unpacked_benchmarks/

The original benchmark archives under data/datasets/ are never modified.
Nested archives created inside the derived workspace are recursively extracted
and then removed from the derived copy, so the output tree is genuinely
decompressed.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import os
import re
import shutil
import tarfile
import time
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_INVENTORY = ROOT / "data" / "derived" / "_audits" / "benchmark_index" / "archive_inventory.csv"
OUT = ROOT / "data" / "derived" / "unpacked_benchmarks"
REPORT_DIR = OUT / "_reports"

ARCHIVE_SUFFIXES = (".zip", ".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tar.xz")
COUNT_EXTS = {
    ".h5ad": "h5ad_count",
    ".h5": "h5_count",
    ".csv": "csv_count",
    ".tsv": "tsv_count",
    ".mtx": "mtx_count",
    ".json": "json_count",
    ".parquet": "parquet_count",
    ".rds": "rds_count",
    ".rdata": "rdata_count",
    ".png": "png_count",
    ".jpg": "image_count",
    ".jpeg": "image_count",
    ".tif": "image_count",
    ".tiff": "image_count",
    ".pdf": "pdf_count",
    ".txt": "txt_count",
    ".md": "md_count",
    ".py": "py_count",
    ".r": "r_count",
    ".xlsx": "xlsx_count",
}


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def read_csv_dicts(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    keys: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in row:
            if key not in seen:
                seen.add(key)
                keys.append(key)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)


def is_archive(path: Path) -> bool:
    name = path.name.casefold()
    return name.endswith(ARCHIVE_SUFFIXES)


def archive_stem(path: Path) -> str:
    name = path.name
    lower = name.casefold()
    for suffix in [".tar.gz", ".tar.bz2", ".tar.xz", ".tgz", ".zip", ".tar"]:
        if lower.endswith(suffix):
            return name[: -len(suffix)]
    return path.stem


def slugify(value: str, max_len: int = 70) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("._-")
    if not slug:
        slug = "archive"
    if len(slug) > max_len:
        slug = slug[:max_len].rstrip("._-")
    return slug


def archive_id(index: int, benchmark: str, archive_path: str) -> str:
    digest = hashlib.sha1(archive_path.encode("utf-8")).hexdigest()[:10]
    stem = slugify(archive_stem(Path(archive_path)))
    return f"{index:03d}_{slugify(benchmark, 24)}_{stem}_{digest}"


def safe_member_name(name: str) -> str:
    clean = name.replace("\\", "/").lstrip("/")
    parts = [p for p in clean.split("/") if p not in {"", "."}]
    if any(p == ".." for p in parts):
        raise ValueError(f"unsafe member path: {name}")
    return "/".join(parts)


def safe_target(base: Path, member_name: str) -> Path:
    clean = safe_member_name(member_name)
    target = (base / clean).resolve()
    base_resolved = base.resolve()
    if target != base_resolved and base_resolved not in target.parents:
        raise ValueError(f"member escapes target directory: {member_name}")
    return target


def ensure_unique_dir(path: Path) -> Path:
    if not path.exists():
        return path
    for idx in range(2, 1000):
        candidate = path.with_name(f"{path.name}_{idx}")
        if not candidate.exists():
            return candidate
    raise RuntimeError(f"could not create unique extraction directory for {path}")


def copy_stream(src: Any, dst: Path) -> int:
    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("wb") as out:
        return shutil.copyfileobj(src, out) or dst.stat().st_size


def extract_zip(path: Path, target_dir: Path) -> dict[str, Any]:
    files = 0
    dirs = 0
    bytes_written = 0
    skipped = 0
    with zipfile.ZipFile(path) as zf:
        infos = zf.infolist()
        member_count = len(infos)
        for info in infos:
            if not info.filename:
                continue
            try:
                dest = safe_target(target_dir, info.filename)
            except ValueError:
                skipped += 1
                continue
            if info.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
                dirs += 1
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src:
                copy_stream(src, dest)
            files += 1
            bytes_written += dest.stat().st_size
    return {
        "member_count": member_count,
        "files_extracted": files,
        "dirs_extracted": dirs,
        "bytes_written": bytes_written,
        "unsafe_members_skipped": skipped,
    }


def extract_tar(path: Path, target_dir: Path) -> dict[str, Any]:
    files = 0
    dirs = 0
    bytes_written = 0
    skipped = 0
    member_count = 0
    with tarfile.open(path) as tf:
        for member in tf.getmembers():
            member_count += 1
            try:
                dest = safe_target(target_dir, member.name)
            except ValueError:
                skipped += 1
                continue
            if member.isdir():
                dest.mkdir(parents=True, exist_ok=True)
                dirs += 1
            elif member.isfile():
                src = tf.extractfile(member)
                if src is None:
                    skipped += 1
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                with src:
                    copy_stream(src, dest)
                files += 1
                bytes_written += dest.stat().st_size
            else:
                skipped += 1
    return {
        "member_count": member_count,
        "files_extracted": files,
        "dirs_extracted": dirs,
        "bytes_written": bytes_written,
        "unsafe_members_skipped": skipped,
    }


def extract_archive(path: Path, target_dir: Path) -> dict[str, Any]:
    start = time.time()
    target_dir.mkdir(parents=True, exist_ok=True)
    lower = path.name.casefold()
    try:
        if lower.endswith(".zip"):
            result = extract_zip(path, target_dir)
        elif lower.endswith((".tar", ".tar.gz", ".tgz", ".tar.bz2", ".tar.xz")):
            result = extract_tar(path, target_dir)
        else:
            return {"status": "unsupported_archive", "elapsed_sec": round(time.time() - start, 3)}
        result["status"] = "ok"
    except Exception as exc:
        result = {"status": f"failed:{type(exc).__name__}:{exc}"}
    result["elapsed_sec"] = round(time.time() - start, 3)
    return result


def dir_stats(path: Path) -> dict[str, Any]:
    total_dirs = 0
    total_files = 0
    total_bytes = 0
    archive_files = 0
    counts: Counter[str] = Counter()
    for current_root, dirs, files in os.walk(path):
        total_dirs += len(dirs)
        for filename in files:
            fp = Path(current_root) / filename
            total_files += 1
            try:
                total_bytes += fp.stat().st_size
            except OSError:
                pass
            if is_archive(fp):
                archive_files += 1
            lower = filename.casefold()
            for ext, column in COUNT_EXTS.items():
                if lower.endswith(ext):
                    counts[column] += 1
                    break
    return {
        "total_dirs": total_dirs,
        "total_files": total_files,
        "total_bytes": total_bytes,
        "archive_files_remaining": archive_files,
        **{column: counts[column] for column in sorted(set(COUNT_EXTS.values()))},
    }


def extract_nested_archives(root: Path, parent_archive_id: str) -> list[dict[str, Any]]:
    nested_rows: list[dict[str, Any]] = []
    failed: set[Path] = set()
    extracted_count = 0
    while True:
        candidates = [
            path
            for path in sorted(root.rglob("*"))
            if path.is_file() and is_archive(path) and path not in failed
        ]
        if not candidates:
            break
        for nested_archive in candidates:
            extracted_count += 1
            nested_rel = str(nested_archive.relative_to(root))
            digest = hashlib.sha1(nested_rel.encode("utf-8")).hexdigest()[:10]
            nested_target = ensure_unique_dir(
                nested_archive.with_name(f"{slugify(archive_stem(nested_archive), 60)}__extracted_{digest}")
            )
            print(f"  nested {parent_archive_id}: {nested_rel}", flush=True)
            result = extract_archive(nested_archive, nested_target)
            removed = False
            if result.get("status") == "ok":
                try:
                    nested_archive.unlink()
                    removed = True
                except OSError:
                    removed = False
            else:
                failed.add(nested_archive)
            nested_rows.append(
                {
                    "parent_archive_id": parent_archive_id,
                    "nested_index": extracted_count,
                    "nested_archive_rel": nested_rel,
                    "nested_target_dir": rel(nested_target),
                    "nested_archive_removed_from_derived_tree": removed,
                    **result,
                }
            )
    return nested_rows


def build_tree_summary(out_dir: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for benchmark_dir in sorted(p for p in out_dir.iterdir() if p.is_dir() and p.name != "_reports"):
        rows.append({"benchmark": benchmark_dir.name, "path": rel(benchmark_dir), **dir_stats(benchmark_dir)})
    rows.append({"benchmark": "__ALL__", "path": rel(out_dir), **dir_stats(out_dir)})
    return rows


def extract_all(force: bool) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    if not ARCHIVE_INVENTORY.exists():
        raise FileNotFoundError(f"missing archive inventory: {ARCHIVE_INVENTORY}")
    if OUT.exists() and any(OUT.iterdir()):
        if not force:
            raise RuntimeError(f"{rel(OUT)} already exists and is not empty; rerun with --force to rebuild it")
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)

    inventory = read_csv_dicts(ARCHIVE_INVENTORY)
    top_rows: list[dict[str, Any]] = []
    nested_rows: list[dict[str, Any]] = []

    for index, row in enumerate(inventory, start=1):
        benchmark = row["benchmark"]
        source_rel = row["archive_path"]
        source = ROOT / source_rel
        aid = archive_id(index, benchmark, source_rel)
        target = OUT / slugify(benchmark) / aid
        print(f"[{index}/{len(inventory)}] extracting {benchmark}: {source_rel}", flush=True)
        result = extract_archive(source, target)
        nested_for_archive: list[dict[str, Any]] = []
        if result.get("status") == "ok":
            nested_for_archive = extract_nested_archives(target, aid)
            nested_rows.extend(nested_for_archive)
        stats = dir_stats(target) if target.exists() else {}
        top_rows.append(
            {
                "archive_id": aid,
                "benchmark": benchmark,
                "source_archive_path": source_rel,
                "source_archive_exists": source.exists(),
                "source_archive_size_bytes": source.stat().st_size if source.exists() else "",
                "target_dir": rel(target),
                "nested_archive_count": len(nested_for_archive),
                **result,
                **{f"target_{k}": v for k, v in stats.items()},
            }
        )

    tree_rows = build_tree_summary(OUT)
    messages = validate(top_rows, nested_rows, tree_rows, expected_archive_count=len(inventory))
    return top_rows, nested_rows, tree_rows, messages


def validate(
    top_rows: list[dict[str, Any]],
    nested_rows: list[dict[str, Any]],
    tree_rows: list[dict[str, Any]],
    expected_archive_count: int,
) -> list[str]:
    messages: list[str] = []
    if len(top_rows) != expected_archive_count:
        raise AssertionError(f"top-level archive extraction count mismatch: {len(top_rows)} != {expected_archive_count}")
    messages.append(f"Top-level archive extraction rows passed: {expected_archive_count}.")

    failed_top = [row["archive_id"] for row in top_rows if row.get("status") != "ok"]
    if failed_top:
        raise AssertionError("top-level archive extraction failures: " + ";".join(failed_top))
    messages.append("All top-level archives extracted successfully.")

    failed_nested = [row["nested_archive_rel"] for row in nested_rows if row.get("status") != "ok"]
    if failed_nested:
        raise AssertionError("nested archive extraction failures: " + ";".join(failed_nested[:20]))
    messages.append(f"Nested archives extracted successfully: {len(nested_rows)}.")

    all_row = next((row for row in tree_rows if row["benchmark"] == "__ALL__"), None)
    if not all_row:
        raise AssertionError("missing __ALL__ tree summary row")
    if int(all_row["archive_files_remaining"]) != 0:
        raise AssertionError(f"archives remain in unpacked tree: {all_row['archive_files_remaining']}")
    messages.append("No archive files remain inside the unpacked derived tree.")

    if int(all_row["total_files"]) == 0:
        raise AssertionError("unpacked tree contains no files")
    messages.append(f"Unpacked tree contains {all_row['total_files']} files and {all_row['total_dirs']} directories.")

    return messages


def write_readme(messages: list[str]) -> None:
    lines = [
        "# Full Benchmark Archive Extraction",
        "",
        "All archive packages from the current four benchmark roots were extracted into this derived workspace.",
        "Original files under `data/datasets/` were not modified.",
        "",
        "## Files",
        "",
        "- `archive_extraction_manifest.csv`: one row per top-level source archive.",
        "- `nested_archive_manifest.csv`: recursively extracted nested archives created inside this derived tree.",
        "- `tree_summary.csv`: extracted-file counts by benchmark plus an `__ALL__` row.",
        "- `validation_report.md`: self-check summary.",
        "",
        "## Rules",
        "",
        "- This directory is derived data and can be rebuilt from `scripts/extract_benchmark_archives.py`.",
        "- Nested archives in the derived tree are extracted recursively and then removed from the derived copy.",
        "- Do not edit original benchmark packages to clean this workspace.",
        "",
        "## Self-Checks",
        "",
    ]
    lines.extend(f"- {msg}" for msg in messages)
    (REPORT_DIR / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_validation_report(messages: list[str]) -> None:
    lines = [
        "# Full Benchmark Archive Extraction Validation",
        "",
        f"Generated at: {datetime.now(tz=timezone.utc).isoformat()}",
        "",
        "## Passed Checks",
        "",
    ]
    lines.extend(f"- {msg}" for msg in messages)
    lines += [
        "",
        "## Next Checks",
        "",
        "- Build a file-level dataset locator from the extracted tree.",
        "- Read representative extracted H5AD/H5/CSV objects and record matrix, coordinate, and GT fields.",
        "- Keep original benchmark archives immutable; use this derived workspace for adapter development.",
    ]
    (REPORT_DIR / "validation_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="Delete and rebuild the derived extraction workspace.")
    args = parser.parse_args()

    top_rows: list[dict[str, Any]] = []
    nested_rows: list[dict[str, Any]] = []
    tree_rows: list[dict[str, Any]] = []
    messages: list[str] = []
    status = 0
    try:
        top_rows, nested_rows, tree_rows, messages = extract_all(force=args.force)
    except Exception as exc:
        status = 1
        messages = [f"FAILED: {type(exc).__name__}: {exc}"]
        if OUT.exists():
            tree_rows = build_tree_summary(OUT)
        print(messages[0], flush=True)
    finally:
        REPORT_DIR.mkdir(parents=True, exist_ok=True)
        write_csv(REPORT_DIR / "archive_extraction_manifest.csv", top_rows)
        write_csv(REPORT_DIR / "nested_archive_manifest.csv", nested_rows)
        write_csv(REPORT_DIR / "tree_summary.csv", tree_rows)
        write_readme(messages)
        write_validation_report(messages)
        print(f"Wrote {rel(REPORT_DIR / 'archive_extraction_manifest.csv')}", flush=True)
        print(f"Wrote {rel(REPORT_DIR / 'nested_archive_manifest.csv')}", flush=True)
        print(f"Wrote {rel(REPORT_DIR / 'tree_summary.csv')}", flush=True)
        print(f"Wrote {rel(REPORT_DIR / 'README.md')}", flush=True)
        print(f"Wrote {rel(REPORT_DIR / 'validation_report.md')}", flush=True)
        for msg in messages:
            print(f"CHECK: {msg}", flush=True)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
