import json

import pandas as pd

from scripts.build_deconvolution_adapter_evidence import main


def test_build_deconvolution_adapter_evidence_cli(tmp_path, monkeypatch):
    result_dir = tmp_path / "results"
    result_dir.mkdir()
    pd.DataFrame({"spot": ["s1"], "A": [0.3], "B": [0.7]}).to_csv(result_dir / "ToolA.csv", index=False)
    out_json = tmp_path / "evidence.json"

    monkeypatch.setattr(
        "sys.argv",
        [
            "build_deconvolution_adapter_evidence.py",
            "--result-dir",
            result_dir.as_posix(),
            "--out-json",
            out_json.as_posix(),
        ],
    )
    main()

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "deconvolution_adapter_evidence.v1"
    assert payload["n_tools"] == 1
