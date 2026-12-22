from pathlib import Path

import numpy as np

import predict
from canopy.audio_model import AudioModel

ROOT = Path(__file__).resolve().parent.parent


def scores(m, X, species=None, value=12.0):
    """Perch label scores that agree with the species, or with nothing on our list."""
    Z = np.zeros((len(X), len(m.w["perch_names"])), np.float32)
    if species is not None:
        Z[np.arange(len(X)), m.w["perch_idx"][species]] = value
    return Z


def test_shipped_audio_model():
    m = AudioModel.load(ROOT / "weights/audio_model.npz")
    X = m.w["bank"][::500].astype(np.float32)
    r = m.predict(X, scores(m, X, m.head(X).argmax(1)))
    assert np.allclose(r["probs"].sum(1), 1) and np.isfinite(r["unfamiliarity"]).all()
    assert set(r["bucket"]) <= {"known", "uncertain", "possibly_new", "noise"} and (r["bucket"] == "known").any()
    junk = np.random.default_rng(0).normal(size=(20, X.shape[1])).astype(np.float32)
    assert not (m.predict(junk, scores(m, junk))["bucket"] == "known").any()


def test_better_match_outside_our_list_is_not_known():
    m = AudioModel.load(ROOT / "weights/audio_model.npz")
    X = m.w["bank"][::500].astype(np.float32)
    Z = scores(m, X)
    Z[:, m.w["perch_out"][0]] = 15
    assert not (m.predict(X, Z)["bucket"] == "known").any()


def test_one_call_in_a_long_recording_is_not_averaged_away():
    m = AudioModel.load(ROOT / "weights/audio_model.npz")
    call = m.w["bank"][:1].astype(np.float32)
    k = m.head(call).argmax(1)
    X = np.vstack([np.random.default_rng(0).normal(size=(40, call.shape[1])).astype(np.float32), call])
    row, _ = m.recording(X, np.vstack([scores(m, X[:40]), scores(m, call, k)]), np.arange(41) * 5.0)
    assert row["species"] == m.w["classes"][k[0]] and row["bucket"] != "noise"


def test_windows_cover_the_whole_file(tmp_path):
    import soundfile as sf
    f = tmp_path / "x.wav"
    for seconds, sr in ((2, 32000), (12.5, 44100), (93, 16000)):
        sf.write(f, np.random.default_rng(0).normal(size=int(seconds * sr)) * 0.1, sr)
        starts = [t for t, w in predict.windows_of(f, 7200) if len(w) == predict.WIN]
        assert starts[0] == 0 and max(starts) + 5 >= seconds - 0.01
        assert np.diff(starts).max(initial=0) <= 5 and len(list(predict.windows_of(f, 7200))) == len(starts)
    x = np.sin(np.arange(64000) / 20) * 0.5
    sf.write(f, np.c_[x, -x], 32000)  # opposite channels cancel if simply averaged
    assert np.abs(next(iter(predict.windows_of(f, 60)))[1]).max() > 0.3


def test_image_failure_still_returns_every_file(monkeypatch):
    monkeypatch.setattr(predict.subprocess, "run", lambda *a, **k: type("R", (), dict(returncode=1, stderr="boom"))())
    rows = predict.predict_images("x", ["a.jpg", "b.jpg"], "labels.csv")
    assert [r["bucket"] for r in rows] == ["error", "error"] and rows[0]["error"] == "boom"


def test_photo_buckets():
    b = predict.photo_bucket
    assert [b(.95, "animal"), b(.6, "animal"), b(.2, "animal")] == ["known", "uncertain", "possibly_new"]
    assert [b(.3, "none"), b(.9, "none"), b(.7, "person")] == ["noise", "uncertain", "noise"]


def test_shipped_species_names_match_the_photo_label_list():
    import hashlib
    import json

    import pandas as pd

    from canopy.image import prompt_sets
    prompts = prompt_sets(pd.read_csv(ROOT / "weights/image_labels.csv"))
    key = hashlib.sha256(json.dumps(["hf-hub:imageomics/bioclip-2", prompts], ensure_ascii=False).encode()).hexdigest()
    with np.load(ROOT / "weights/image_text.npz") as z:  # else rerun embed_images.py --robust --save-text
        assert str(z["key"]) == key and len(z["text"]) == len(prompts[0])
