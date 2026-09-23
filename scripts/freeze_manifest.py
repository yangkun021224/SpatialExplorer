#!/usr/bin/env python3
"""Record exactly which code produced a run, without committing anything.

A tag would be the usual way, but commits are the user's call, not mine. The
purpose of a freeze is provenance: months later, when the numbers are in a
paper, someone must be able to answer "which code produced this?" A manifest of
HEAD plus the sha256 of every file that differs from HEAD answers it exactly,
and is a file rather than a history rewrite.

Written into the run's own output directory, so the evidence travels with the
numbers instead of living somewhere that can drift.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _git(*args: str, strip: bool = True) -> str:
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                         text=True).stdout
    # porcelain status encodes the state in the first two columns, so the leading
    # space of a ' M path' line is load-bearing. Stripping the whole blob ate it
    # on the first line only and the manifest recorded 'ocs/tier2/...' -- a
    # provenance file with a wrong path proves nothing, so status opts out.
    return out.strip() if strip else out


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build() -> dict:
    head = _git("rev-parse", "HEAD")
    status = [l for l in _git("status", "--porcelain", strip=False).splitlines()
              if l.strip()]
    dirty = {}
    for line in status:
        rel = line[3:].strip().strip('"')
        p = ROOT / rel
        dirty[rel] = _sha(p) if p.is_file() else "(not a regular file)"
    # The whole source tree too: a file that matches HEAD is pinned by the commit,
    # but hashing it costs nothing and removes the "was HEAD itself rewritten?"
    # question from the audit.
    tree = {}
    for p in sorted((ROOT / "src").rglob("*.py")):
        tree[str(p.relative_to(ROOT))] = _sha(p)
    for name in ("run_agent.py",):
        p = ROOT / name
        if p.is_file():
            tree[name] = _sha(p)
    return {
        "schema_version": "spatial-explorer.freeze-manifest.v1",
        "git_head": head,
        "git_head_subject": _git("log", "-1", "--pretty=%s"),
        "uncommitted_files": dirty,
        "source_tree_sha256": tree,
        "n_source_files": len(tree),
        "python": sys.version.split()[0],
        "interpreter": sys.executable,
    }


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else (ROOT / "outputs/freeze_manifest.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    m = build()
    out.write_text(json.dumps(m, indent=2, sort_keys=True))
    print(f"HEAD          {m['git_head'][:12]}  {m['git_head_subject']}")
    print(f"uncommitted   {len(m['uncommitted_files'])} files")
    for k in sorted(m["uncommitted_files"]):
        print(f"                {m['uncommitted_files'][k][:12]}  {k}")
    print(f"source files  {m['n_source_files']} hashed")
    print(f"written       {out}")
