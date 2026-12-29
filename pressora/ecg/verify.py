"""Offline research verification. Run from Pressora root with the original project available."""
import csv
import hashlib
import json
from pathlib import Path
import platform
import statistics
import subprocess
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT.parent / "ECG model/reproduction"
TEST = ROOT.parents[1] / "github model/heart-disease-ecg-main/test_binary"
OUT = ROOT / "docs/phase15"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reference():
    import keras
    import tensorflow as tf
    import numpy as np
    import worker
    original = keras.models.load_model(SOURCE/"models/final_ecg_model.keras",compile=False,safe_mode=True)
    tensors = []
    for path in sorted(TEST.rglob("*.jpg")):
        # Independent transcription of notebook cell 134.
        rgb = tf.io.decode_jpeg(tf.io.read_file(str(path)),channels=3,dct_method="INTEGER_ACCURATE")
        x = tf.image.resize(tf.cast(rgb,tf.float32),(224,224),method="bilinear",antialias=True)
        x = keras.applications.mobilenet_v2.preprocess_input(x)
        np.testing.assert_array_equal(x.numpy(),worker.preprocess(path.read_bytes())[0].numpy())
        tensors.append(x)
    scores = []
    for start in range(0,len(tensors),32):
        scores.extend(original(tf.stack(tensors[start:start+32]), training=False).numpy().flatten().tolist())
    print(json.dumps(scores))


def verify():
    from .classifier import Classifier, interpreter, classify_score
    from .images import validate
    from .worker import ROOT as ASSETS, verify_assets
    from pressora.synthetic_performance import peak
    paths = sorted(TEST.rglob("*.jpg"))
    assert len(paths) == 54
    before = list(map(digest,paths))
    hashes = {name:dict(original=digest(SOURCE/"models"/name),deployed=digest(ASSETS/name))
              for name in ("final_ecg_model.keras","model_metadata.json")}
    verify_assets()
    assert all(h["original"]==h["deployed"] for h in hashes.values())
    (OUT/"model_hashes.json").write_text(json.dumps(hashes,indent=2))
    ref = subprocess.check_output([str(SOURCE/".venv/Scripts/python.exe"),"-B",str(Path(__file__).resolve()),"reference"])
    scores = json.loads(ref)
    with (SOURCE/"reports/test_predictions.csv").open(encoding="utf-8-sig") as f:
        labels = list(csv.DictReader(f))
    rows, timings = [], []
    cm = [[0,0],[0,0]]
    engine = Classifier()
    try:
        for path,score,saved in zip(paths,scores,labels,strict=True):
            start = perf_counter()
            image = validate(path.name,path.read_bytes())
            result = engine.predict(image)
            timings.append(dict(total_ms=1000*(perf_counter()-start),load_ms=result.load_ms,
                                preprocess_ms=result.preprocess_ms,inference_ms=result.inference_ms))
            archived = float(saved["abnormal_score"])
            diff = max(abs(score-result.score),abs(archived-result.score))
            assert path.parent.name == saved["actual"]
            assert diff <= 1e-5 and classify_score(score) == (result.index,result.label)
            assert result.label == saved["predicted"] and result.index == int(saved["predicted_id"])
            cm[int(saved["actual_id"])][result.index] += 1
            rows.append(dict(id=saved["id"],actual=saved["actual"],archived=archived,reference=score,
                             integrated=result.score,index=result.index,label=result.label,max_error=diff))
        assert before == list(map(digest,paths))
        parity = dict(tensor_equality=len(rows),tolerance=1e-5,agreements=len(rows),confusion=cm,
                      max_error=max(r["max_error"] for r in rows),
                      nearest=min(rows,key=lambda r:abs(r["integrated"]-.5)),cases=rows)
        (OUT/"prediction_parity.json").write_text(json.dumps(parity,indent=2))
        perf = dict(os=platform.platform(),cpu=platform.processor(),python=platform.python_version(),
                    parent_peak_kib=peak(),first=timings[0],warm_median_ms={
                        k:statistics.median(t[k] for t in timings[1:]) for k in timings[0]})
        if sys.platform=="win32":
            perf["worker_peak_bytes"]=int(subprocess.check_output(["powershell","-NoProfile","-Command",
                f"(Get-Process -Id {engine.worker_pid}).PeakWorkingSet64"]))
        (OUT/"performance.json").write_text(json.dumps(perf,indent=2))
        print(cm,parity["max_error"],perf)
    finally:
        engine.close()


if __name__ == "__main__":
    if sys.argv[1:] == ["reference"]:
        reference()
    else:
        verify()
