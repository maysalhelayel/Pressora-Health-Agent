"""Serialize local requests to a lazy, restartable inference-only interpreter."""
import atexit
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import threading
from time import perf_counter

from .images import ImageInput, MAX_BYTES
from .worker import MODEL


@dataclass(frozen=True)
class Result:
    score: float
    index: int
    label: str
    total_ms: float
    load_ms: float
    preprocess_ms: float
    inference_ms: float
    model: str = "ECG MobileNetV2 A2"
    sha256: str = MODEL
    threshold: float = 0.5
    status: str = "complete"


def classify_score(score):
    if type(score) not in (int,float) or not math.isfinite(score) or not 0 <= score <= 1:
        raise ValueError("Invalid model score")
    index = int(score > 0.5)
    return index, ("Normal","Abnormal")[index]


def interpreter():
    root = Path(__file__).resolve().parents[2]
    local = root / ".venv-ecg" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if local.is_file():
        return local
    return root.parent / "ECG model/reproduction/.venv/Scripts/python.exe"


class Classifier:
    def __init__(self):
        self.process = None
        self.lock = threading.Lock()

    def _stop(self):
        proc, self.process = self.process, None
        if proc:
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            proc.stdin.close()
            proc.stdout.close()

    def close(self):
        with self.lock:
            self._stop()

    def predict(self, image: ImageInput):
        if not isinstance(image,ImageInput) or not 0 < len(image.data) <= MAX_BYTES:
            raise ValueError("Select a validated image")
        start = perf_counter()
        with self.lock:
            if not self.process or self.process.poll() is not None:
                self._stop()
                self.process = subprocess.Popen(
                    [str(interpreter()), "-I", "-B", "-u", str(Path(__file__).with_name("worker.py"))],
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                    env=dict(os.environ,KERAS_BACKEND="tensorflow",TF_CPP_MIN_LOG_LEVEL="3",
                             TF_NUM_INTRAOP_THREADS="2", TF_NUM_INTEROP_THREADS="1"),
                    creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            proc = self.process
            timeout = threading.Timer(120,proc.kill)
            timeout.daemon = True
            timeout.start()
            try:
                proc.stdin.write(struct.pack(">I",len(image.data))+image.data)
                proc.stdin.flush()
                reply = json.loads(proc.stdout.readline(1024))
                self.worker_pid = int(reply["pid"])
                index,label = classify_score(reply["score"])
                return Result(reply["score"],index,label,1000*(perf_counter()-start),
                              reply["load_ms"],reply["preprocess_ms"],reply["inference_ms"])
            except Exception as exc:
                self._stop()
                raise RuntimeError("Local ECG processing failed") from exc
            finally:
                timeout.cancel()


classifier = Classifier()
atexit.register(classifier.close)

