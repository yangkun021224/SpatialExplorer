"""Several verify_dataset_matrix lanes can share one dataset list (--lock)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import verify_dataset_matrix as vdm  # noqa: E402


def test_a_dataset_is_claimed_once_and_stale_locks_are_taken_over(tmp_path, monkeypatch):
    monkeypatch.setattr(vdm.vtm, "OUT", tmp_path)
    lock = vdm._try_lock("deconvolution", "ds1")
    assert lock is not None and lock.read_text() == str(__import__("os").getpid())
    assert vdm._try_lock("deconvolution", "ds1") is None          # held by a live process (this one)
    assert vdm._try_lock("deconvolution", "ds2") is not None      # other datasets are free
    lock.write_text("999999999")                                   # its process is gone -> stale
    assert vdm._try_lock("deconvolution", "ds1") is not None


def test_the_lock_survives_the_dataset_directory_being_wiped(tmp_path, monkeypatch):
    import shutil

    monkeypatch.setattr(vdm.vtm, "OUT", tmp_path)
    lock = vdm._try_lock("deconvolution", "ds1")
    (tmp_path / "deconvolution" / "ds1").mkdir(parents=True)
    shutil.rmtree(tmp_path / "deconvolution" / "ds1")               # what run_function does before a run
    assert lock.exists() and vdm._try_lock("deconvolution", "ds1") is None
