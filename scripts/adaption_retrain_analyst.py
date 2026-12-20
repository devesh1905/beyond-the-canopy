"""A5 v2: retrain the Canopy Analyst on the SFT set + field_context rows via Adaption AutoScientist (raw upload).
  python scripts/adaption_retrain_analyst.py start | poll | download
State in data/adaption/a5_v2_state.json. Same settings as v1 (run dfe8ed9a): Qwen/Qwen3.5-2B, instruction/instruction.
"""
import json, sys, time, tarfile, io
from pathlib import Path
from adaption import Adaption

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data/adaption"
ST = D / "a5_v2_state.json"
st = json.loads(ST.read_text()) if ST.exists() else {}
save = lambda: ST.write_text(json.dumps(st, indent=1, default=str))
c = Adaption(timeout=120, max_retries=5)


def start():
    if "dataset_id" not in st:
        d = c.datasets.upload_file(str(D / "canopy_analyst_train.csv"), name="canopy-analyst-train-v2", processing_mode="raw",
                                   column_mapping={"prompt": "prompt", "completion": "completion"})
        st["dataset_id"] = getattr(d, "dataset_id", None) or d.id; save()
    for _ in range(120):
        s = c.datasets.get_status(st["dataset_id"]); print("upload", s.status, s.row_count, flush=True)
        if s.status in ("succeeded", "awaiting_input", "failed"):
            break
        time.sleep(10)
    bal = None
    r = c.autoscientist.create(dataset_id=st["dataset_id"], model="Qwen/Qwen3.5-2B", training_method="instruction",
                               data_format="instruction", idempotency_key="canopy-analyst-v2-2026-12-20")
    st["run_id"] = r.id; save(); print("run", r.id, r.status)


def poll():
    t0 = time.time()
    while True:
        r = c.autoscientist.get(st["run_id"])
        line = f"{time.strftime('%H:%M:%S')} {r.status} it={r.iterations_completed}/{r.max_iterations} best_win={r.best_win_rate}"
        print(line, flush=True)
        st["last"] = line; save()
        if r.status in ("succeeded", "failed", "cancelled"):
            return
        time.sleep(150)


def download():
    import compression.zstd as z
    b = c.autoscientist.download(st["run_id"]).read()
    out = ROOT / "models/canopy_analyst_v2"; out.mkdir(parents=True, exist_ok=True)
    (out.parent / "v2.tar.zst").write_bytes(b)
    tarfile.open(fileobj=io.BytesIO(z.decompress(b))).extractall(out, filter="data")
    print("extracted", out, [p.name for p in out.rglob("*")][:20])


{"start": start, "poll": poll, "download": download}[sys.argv[1]]()
