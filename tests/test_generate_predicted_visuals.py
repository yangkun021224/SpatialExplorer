"""The later pass that draws prediction panels for finished runs: which runs it picks, that it keeps panels an
earlier pass drew, and that it sends the saved report to the Cartographer (no image request in these tests)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _mod():
    spec = importlib.util.spec_from_file_location("gpv", ROOT / "scripts/generate_predicted_visuals.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _run(tmp_path, name, manifest=None):
    d = tmp_path / name
    d.mkdir()
    (d / "analysis_report.json").write_text(json.dumps({"dataset_name": name, "functions": []}))
    if manifest is not None:
        (d / "predicted_visualizations").mkdir()
        (d / "predicted_visualizations" / "manifest.json").write_text(json.dumps(manifest))
    return d


def test_picks_runs_without_panels_or_with_failed_panels(tmp_path):
    m = _mod()
    _run(tmp_path, "no_panels")
    # the manifest shape Cartographer writes when some panels failed (seen on 151673, 2026-09-28)
    _run(tmp_path, "some_failed", {"panels": [{"key": "overview"}], "n_failed_panels": 3,
                                   "failed_panels": [{"key": "pathway"}]})
    _run(tmp_path, "complete", {"panels": [{"key": "overview"}, {"key": "domains"}], "n_panels": 2})
    (tmp_path / "not_a_run").mkdir()
    picked = sorted(d.name for d in m.run_dirs([str(tmp_path)]) if m.needs_panels(d))
    assert picked == ["no_panels", "some_failed"]


def test_passes_the_saved_report_and_logs_the_pass(tmp_path, monkeypatch):
    m = _mod()
    d = _run(tmp_path, "dlpfc151673_visium")
    seen = {}

    class FakeCartographer:
        def visualize(self, report, out_dir, *, tissue=""):
            seen.update(report=report, out_dir=Path(out_dir), tissue=tissue)
            return {"status": "ok", "n_panels": 4, "n_failed_panels": 1}

    import spatial_explorer.agent_runtime.core8_visualization as viz
    monkeypatch.setattr(viz, "Cartographer", FakeCartographer)
    monkeypatch.setattr(m, "tissue_for", lambda run_dir: "brain")
    import dotenv
    import os
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *a, **k: False)     # no real .env.local in this test
    monkeypatch.delenv("SE_IMAGE_PARALLEL", raising=False)
    monkeypatch.delenv("SE_PREDICT_SKIP_EXISTING", raising=False)
    for key in [k for k in os.environ if k.startswith("SE_IMAGE_API_")]:
        monkeypatch.delenv(key, raising=False)
    for i in (1, 2, 3):
        monkeypatch.setenv(f"SE_IMAGE_API_{i}_KEY", "placeholder")
    assert m.main([str(tmp_path)]) == 0
    assert seen["report"] == {"dataset_name": "dlpfc151673_visium", "functions": []}
    assert seen["out_dir"] == d and seen["tissue"] == "brain"
    # parallel across the configured keys by default (three here), and existing panels kept
    assert os.environ["SE_IMAGE_PARALLEL"] == "3" and os.environ["SE_PREDICT_SKIP_EXISTING"] == "1"
    assert "panels=4 failed=1" in (d / "predicted_visualizations_PASS.log").read_text()


def test_existing_panel_is_kept_without_an_image_request(tmp_path, monkeypatch):
    import spatial_explorer.agent_runtime.core8_visualization as viz
    import spatial_explorer.bridges.image_bridge as ib

    calls = []
    monkeypatch.setattr(ib, "generate_image", lambda *a, **k: calls.append(k) or {"status": "ok"})
    monkeypatch.setattr(viz, "_interpret_prediction", lambda *a, **k: "reused")
    monkeypatch.setenv("SE_PREDICT_SKIP_EXISTING", "1")
    view = next(v for v in viz.Cartographer().views if v.function is None)      # the overview view
    panel = tmp_path / "predicted_visualizations" / f"01_{view.key}.png"
    panel.parent.mkdir(parents=True)
    panel.write_bytes(b"png")
    res = viz.Cartographer()._gen_panel({}, tmp_path, view, {}, "brain", 1)
    assert res["status"] == "ok" and res["reused"] and res["interpretation"] == "reused"
    assert calls == []


def test_a_stop_is_kept_for_the_next_pass(tmp_path, monkeypatch):
    """A stop (e.g. a wrong-size image, rule 4) ends the pass and writes a marker; the next pass is a new process
    that would otherwise send again, so it reads the marker and sends nothing (2026-09-29)."""
    m = _mod()
    _run(tmp_path, "dlpfc151507_visium")
    _run(tmp_path, "dlpfc151508_visium")
    from spatial_explorer.bridges import image_bridge
    drawn = []

    class HaltingCartographer:
        def visualize(self, report, out_dir, *, tissue=""):
            drawn.append(Path(out_dir).name)
            image_bridge._halt("key 2: returned (2048, 1152), not 3840x2160")
            return {"status": "ok", "n_panels": 1, "n_failed_panels": 1}

    import dotenv
    import spatial_explorer.agent_runtime.core8_visualization as viz
    monkeypatch.setattr(viz, "Cartographer", HaltingCartographer)
    monkeypatch.setattr(m, "tissue_for", lambda run_dir: "brain")
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *a, **k: False)
    monkeypatch.setenv("SE_IMAGE_PARALLEL", "1")
    assert m.main([str(tmp_path)]) == 2 and drawn == ["dlpfc151507_visium"]
    assert "not 3840x2160" in (tmp_path / m.STOP_MARKER).read_text()
    image_bridge.reset_halt()                               # a new process starts un-halted
    assert m.main([str(tmp_path)]) == 2 and drawn == ["dlpfc151507_visium"]
