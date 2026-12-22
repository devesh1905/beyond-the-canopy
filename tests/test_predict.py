from pathlib import Path

import numpy as np

import predict
from canopy.audio_model import AudioModel

ROOT = Path(__file__).resolve().parent.parent


def test_shipped_audio_model():
    m = AudioModel.load(ROOT / "weights/audio_model.npz")
    X = m.w["bank"][::500].astype(np.float32)
    r = m.predict(X)
    assert np.allclose(r["probs"].sum(1), 1) and np.isfinite(r["unfamiliarity"]).all()
    assert set(r["bucket"]) <= {"known", "uncertain", "possibly_new", "noise"}
    junk = m.predict(np.random.default_rng(0).normal(size=(20, X.shape[1])).astype(np.float32))
    assert not (junk["bucket"] == "known").any()


def test_image_failure_still_returns_every_file(monkeypatch):
    monkeypatch.setattr(predict.subprocess, "run", lambda *a, **k: type("R", (), dict(returncode=1, stderr="boom"))())
    rows = predict.predict_images("x", ["a.jpg", "b.jpg"], "labels.csv")
    assert [r["bucket"] for r in rows] == ["error", "error"] and rows[0]["error"] == "boom"


def test_photo_buckets():
    b = predict.photo_bucket
    assert [b(.95, "animal"), b(.6, "animal"), b(.2, "animal")] == ["known", "uncertain", "possibly_new"]
    assert [b(.3, "none"), b(.9, "none"), b(.7, "person")] == ["noise", "uncertain", "noise"]
