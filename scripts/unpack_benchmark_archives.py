#!/usr/bin/env python
"""解开基准压缩包到同目录下的 <包名>/，支持包中包（逐层解到底）。

幂等：目标目录已存在且非空则跳过。跳过 __MACOSX 与 .DS_Store。
不删除任何原始压缩包——它们是下载原件，是出处。
"""
from __future__ import annotations
import argparse, json, sys, time, zipfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JUNK = ("__MACOSX/", ".DS_Store")


def _rel(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def _extract(zpath: Path, dest: Path, depth: int = 0) -> dict:
    zpath, dest = zpath.resolve(), dest.resolve()
    rec = {"zip": _rel(zpath), "dest": _rel(dest),
           "depth": depth, "files": 0, "bytes": 0, "inner": []}
    if dest.exists() and any(dest.iterdir()):
        rec["skipped"] = "已存在"
        inner_zips = sorted(dest.rglob("*.zip"))
    else:
        dest.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zpath) as zf:
            for info in zf.infolist():
                if any(j in info.filename for j in JUNK) or info.is_dir():
                    continue
                zf.extract(info, dest)
                rec["files"] += 1
                rec["bytes"] += info.file_size
        inner_zips = sorted(dest.rglob("*.zip"))
    # 包中包：逐层解到底
    for iz in inner_zips:
        sub = iz.with_suffix("")
        if sub.exists() and any(sub.iterdir()):
            rec["inner"].append({"zip": _rel(iz), "skipped": "已存在"})
            continue
        try:
            rec["inner"].append(_extract(iz, sub, depth + 1))
        except zipfile.BadZipFile as e:
            rec["inner"].append({"zip": _rel(iz), "error": f"BadZip: {e}"})
    return rec


def work(z: str) -> dict:
    zp = Path(z)
    t = time.time()
    try:
        r = _extract(zp, zp.with_suffix(""))
        r["seconds"] = round(time.time() - t, 1)
        return r
    except Exception as e:
        return {"zip": z, "error": f"{type(e).__name__}: {e}"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("zips", nargs="+")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--log", required=True)
    a = ap.parse_args()
    out = []
    with ProcessPoolExecutor(max_workers=a.jobs) as ex:
        futs = {ex.submit(work, z): z for z in a.zips}
        for f in as_completed(futs):
            r = f.result(); out.append(r)
            tag = "✗" if "error" in r else ("=" if r.get("skipped") else "✓")
            n = r.get("files", 0) + sum(i.get("files", 0) for i in r.get("inner", []))
            print(f"  {tag} {Path(futs[f]).name[:56]:<58} {n:>6} 文件  {r.get('seconds','')}s", flush=True)
    Path(a.log).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    bad = [r for r in out if "error" in r or any("error" in i for i in r.get("inner", []))]
    print(f"\n  完成 {len(out)} 个，出错 {len(bad)} 个 -> {a.log}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
