"""Private local worker. The only input channel is a bounded binary pipe."""
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1] / "assets" / "ecg"
MODEL = "99f152099a66aabdbeb36370def4c8c31f478f5ee1b2a188b1c9939ee89da334"
METADATA = "3561d2a6ac146a11179f7bb59043b72f14da0eaf866e76971bd5db330039eb51"


def verify_assets(root=ROOT):
    path = root / "final_ecg_model.keras"
    metadata = (root / "model_metadata.json").read_bytes()
    if hashlib.sha256(metadata).hexdigest() != METADATA:
        raise ValueError("Invalid metadata")
    contract = json.loads(metadata)
    if contract["sha256"] != MODEL or hashlib.sha256(path.read_bytes()).hexdigest() != MODEL:
        raise ValueError("Invalid model")
    return path


def signature(model):
    if (model.input_shape != (None,224,224,3) or model.output_shape != (None,1)
            or model.inputs[0].dtype != "float32" or model.outputs[0].dtype != "float32"
            or model.layers[-1].activation.__name__ != "sigmoid" or model.count_params() != 2422081):
        raise ValueError("Incompatible classifier")


def load():
    path = verify_assets()
    import tensorflow as tf
    import keras
    if (tf.__version__,keras.__version__) != ("2.19.1","3.10.0"):
        raise RuntimeError("Incompatible runtime")
    model = keras.models.load_model(path, compile=False, safe_mode=True)
    signature(model)
    return model


def preprocess(data):
    import tensorflow as tf
    from keras.applications.mobilenet_v2 import preprocess_input
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        rgb = tf.io.decode_png(data, channels=3)
    else:
        rgb = tf.io.decode_jpeg(data, channels=3, dct_method="INTEGER_ACCURATE")
    pixels = tf.image.resize(tf.cast(rgb,tf.float32), (224,224), method="bilinear", antialias=True)
    return tf.ensure_shape(preprocess_input(pixels)[None,...], (1,224,224,3))


def infer(model, data):
    start = perf_counter()
    tensor = preprocess(data)
    ready = perf_counter()
    output = model(tensor,training=False).numpy()
    if output.shape != (1,1):
        raise ValueError("Invalid output")
    return dict(score=float(output[0,0]), preprocess_ms=1000*(ready-start),
                inference_ms=1000*(perf_counter()-ready))


def main():
    start = perf_counter()
    model = load()
    loading = 1000*(perf_counter()-start)
    while header := sys.stdin.buffer.read(4):
        size, = struct.unpack(">I",header)
        if not 0 < size <= 8*1024*1024:
            return
        data = sys.stdin.buffer.read(size)
        if len(data) != size:
            return
        result = infer(model,data)
        del data
        print(json.dumps(dict(result,load_ms=loading,pid=os.getpid()),allow_nan=False),flush=True)
        del result
        loading = 0


if __name__ == "__main__":
    main()

