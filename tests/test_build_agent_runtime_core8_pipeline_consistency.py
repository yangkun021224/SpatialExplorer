from __future__ import annotations

import json
import subprocess
from pathlib import Path


PYTHON = "/home/indulge/envs/spatial-explorer/bin/python"
SCRIPT = Path("scripts/build_agent_runtime_core8_pipeline_consistency.py")


def test_build_agent_runtime_core8_pipeline_consistency_script(tmp_path: Path):
    blueprint = tmp_path / "blueprint.v1.json"
    audit = tmp_path / "consistency.v1.json"

    subprocess.run(
        [
            PYTHON,
            "scripts/build_agent_runtime_core8_pipeline_blueprint.py",
            "--out",
            str(blueprint),
            "--top-n",
            "3",
            "--with-reference",
            "--with-lr-resource",
            "--with-pathway-gmt",
            "--with-tf-list",
        ],
        check=True,
        text=True,
        capture_output=True,
    )
    result = subprocess.run(
        [
            PYTHON,
            str(SCRIPT),
            "--blueprint",
            str(blueprint),
            "--out",
            str(audit),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    assert "status=passed" in result.stdout
    payload = json.loads(audit.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_runtime_core8_pipeline_consistency.v1"
    assert payload["audit_status"] == "passed"
    assert payload["function_count"] == 8
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
