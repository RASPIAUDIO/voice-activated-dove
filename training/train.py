"""Train from short WAV clips, export streaming int8 and score the exported model."""
import argparse
import hashlib
from importlib.metadata import version
import json
import tempfile
import wave
from pathlib import Path

import numpy as np
import tensorflow as tf
from pymicro_features import MicroFrontend
from microwakeword import mixednet, utils
from microwakeword.layers.modes import Modes

N = 156
SAMPLES = (N + 2) * 160
rng = np.random.default_rng(42)


def load(root):
    data = {}
    seen = {}
    for split in ("train", "val", "test"):
        data[split] = []
        for label in ("no", "yes"):
            paths = sorted((root / split / label).glob("*.wav"))
            if not paths:
                raise ValueError(f"No WAV files in {root / split / label}")
            for path in paths:
                with wave.open(str(path)) as w:
                    if w.getparams()[:3] != (1, 2, 16000):
                        raise ValueError(f"{path} must be 16 kHz, mono, signed PCM16")
                    raw = w.readframes(w.getnframes())
                if seen.setdefault(hashlib.sha256(raw).digest(), (split, label)) != (split, label):
                    raise ValueError(f"Duplicate across splits or labels: {path}")
                x = np.frombuffer(raw, "<i2").astype(float)
                if not x.size or len(x) > 16000 * 4:
                    raise ValueError(f"Expected a short nonempty clip: {path}")
                x /= max(1, abs(x).max())
                if label == "yes":
                    voiced = np.flatnonzero(abs(x) > .025)
                    if len(voiced) < 100:
                        raise ValueError(f"Silent target: {path}")
                    x = x[max(0, voiced[0]-300):voiced[-1]+301]
                    if len(x) > SAMPLES - 1600:
                        raise ValueError(f"Say the full phrase in under 1.45 seconds: {path}")
                data[split].append((x, int(label == "yes")))
    return data


def features(x):
    front = MicroFrontend()
    b = np.clip(x, -32767, 32767).astype("<i2").tobytes()
    f = [front.process_samples(b[i:i+320]).features for i in range(0, len(b)-319, 320)]
    return np.clip(np.rint(np.array(f[2:]) * 256 / 26), 0, 255).astype(np.uint8)


def window(x, label, augment):
    if augment:
        if not label and rng.random() < .12:
            x = np.zeros(16000)
        speed = max(len(x) / (SAMPLES - 1600) if label else 0, rng.uniform(.86, 1.18))
        x = np.interp(np.arange(0, len(x), speed), np.arange(len(x)), x)
    tail = int(rng.integers(0, 4800)) if augment else 960
    end = max(SAMPLES - tail, min(len(x), SAMPLES))
    a = np.zeros(SAMPLES)
    if len(x) > end:
        start = rng.integers(len(x) - end + 1) if augment else 0
        x = x[start:start+end]
    a[end-len(x):end] = x
    if augment:
        lag = rng.integers(100, 2400)
        a[lag:] += a[:-lag] * rng.uniform(0, .45)
        a *= 10 ** rng.uniform(3.2, 4.45)
        a += rng.normal(0, max(5, a.std() * 10 ** rng.uniform(-1.7, -.45)), SAMPLES)
    else:
        a *= 12000
    return features(a).astype(np.float32) * (26 / 256)


def dataset(rows, copies):
    pairs = [(window(x, y, bool(copies)), y) for x, y in rows
             for _ in range((copies * (2 if y else 1)) or 1)]
    a, b = zip(*pairs)
    return np.stack(a), np.array(b, np.float32)


def training_features(rows, copies, cache):
    if cache is not None:
        digest = hashlib.sha256(Path(__file__).read_bytes())
        digest.update(f"{copies}:{np.__version__}:{version('pymicro-features')}".encode())
        for split in ("train", "val"):
            digest.update(split.encode())
            for samples, label in rows[split]:
                digest.update(len(samples).to_bytes(4, "little"))
                digest.update(bytes([label]))
                digest.update(samples.astype("<f8", copy=False).tobytes())
        key = digest.hexdigest()
        if cache.is_file():
            try:
                with np.load(cache, allow_pickle=False) as packed:
                    if packed["key"].item() == key:
                        features = tuple(packed[name] for name in ("X", "y", "V", "z"))
                        rng.bit_generator.state = json.loads(packed["rng_state"].item())
                        print(f"Loaded feature cache {cache}", flush=True)
                        return features
            except (OSError, KeyError, ValueError):
                pass

    X, y = dataset(rows["train"], copies)
    V, z = dataset(rows["val"], 0)
    if cache is not None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=cache.parent) as temp:
            staged = Path(temp) / "features.npz"
            np.savez(staged, key=key, X=X, y=y, V=V, z=z, rng_state=json.dumps(rng.bit_generator.state))
            staged.replace(cache)
        print(f"Saved feature cache {cache}", flush=True)
    return X, y, V, z


def model():
    parser = argparse.ArgumentParser()
    mixednet.model_parameters(parser)
    flags = parser.parse_args([
        "--pooled", "1", "--stride", "3", "--first_conv_filters", "64",
        "--first_conv_kernel_size", "6", "--pointwise_filters", "64,64,80,80",
        "--repeat_in_block", "1,1,1,1", "--mixconv_kernel_sizes", "[5],[9],[11],[15]",
        "--residual_connection", "0,0,0,0"])
    return mixednet.model(flags, (N, 40), None)


def evaluate(path, rows, cutoff=244):
    """Reset stream per clip. Count score crossings, without the device's RMS gate."""
    blob = path.read_bytes()
    counts = np.zeros((2, 2), int)
    for x, y in rows:
        t = tf.lite.Interpreter(model_content=blob, num_threads=1)
        t.allocate_tensors()
        i, o = t.get_input_details()[0], t.get_output_details()[0]
        assert list(i["shape"]) == [1, 3, 40] and i["dtype"] == np.int8
        assert np.isclose(i["quantization"][0], 26 / 256, rtol=.01) and i["quantization"][1] == -128
        assert o["dtype"] == np.uint8 and o["quantization"] == (1 / 256, 0)
        f = features(np.pad(x * 12000, (16000, 8000)))
        history = [0] * 5
        peak = 0
        for j in range(0, len(f)-2, 3):
            block = (f[j:j+3].astype(int) - 128).astype(np.int8)
            t.set_tensor(i["index"], block[None])
            t.invoke()
            history = history[1:] + [int(t.get_tensor(o["index"]).item())]
            peak = max(peak, sum(history))
        counts[y, int(peak >= 5 * cutoff)] += 1
    print(f"Test at {cutoff}/256, 5 scores, no RMS gate")
    print("Target hits", counts[1, 1], "/", counts[1].sum())
    print("False triggers", counts[0, 1], "/", counts[0].sum())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=Path("clips"))
    p.add_argument("--out", type=Path, default=Path("run"))
    p.add_argument("--epochs", type=int, default=16)
    p.add_argument("--copies", type=int, default=6)
    p.add_argument("--evaluate", type=Path)
    p.add_argument("--feature-cache", type=Path, help="reusable cache of the CPU frontend features")
    p.add_argument("--cutoff", type=int, default=244, help="score threshold for offline evaluation")
    args = p.parse_args()
    if not 0 <= args.cutoff <= 255:
        p.error("Cutoff must be between 0 and 255")
    tf.keras.utils.set_random_seed(42)
    rows = load(args.data)
    if args.evaluate:
        return evaluate(args.evaluate, rows["test"], args.cutoff)
    if args.copies < 1 or args.epochs < 1:
        p.error("Use positive epochs and copies")
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    X, y, V, z = training_features(rows, args.copies, args.feature_cache)
    net = model()
    net.compile(optimizer=tf.keras.optimizers.AdamW(.002), loss="binary_crossentropy",
                jit_compile=False)
    print("Windows", len(X), "positive", int(y.sum()), "parameters", net.count_params())
    groups = [np.flatnonzero(y == label) for label in (0, 1)]
    best = float("inf")
    for e in range(args.epochs):
        net.reset_metrics()
        for _ in range(max(30, len(X) // 96)):
            ix = np.r_[rng.choice(groups[0], 64), rng.choice(groups[1], 32)]
            net.train_on_batch(X[ix], y[ix])
        scores = np.concatenate([net(v, training=False).numpy().ravel()
                                 for v in np.array_split(V, max(1, len(V)//64))])
        loss = np.mean(tf.keras.losses.binary_crossentropy(z[:, None], scores[:, None]).numpy())
        print(f"Epoch {e+1} validation loss {loss:.5f}", flush=True)
        if loss < best:
            best = loss
            net.save_weights(out / "best.weights.h5")
    net.load_weights(out / "best.weights.h5")
    cfg = {"stride": 3, "spectrogram_length": N, "train_dir": str(out)}
    utils.convert_model_saved(net, cfg, "stream", Modes.STREAM_INTERNAL_STATE_INFERENCE)

    class Calibration:
        def get_data(self, *args, **kwargs):
            return X[rng.choice(len(X), 160)].copy(), None, None

    utils.convert_saved_model_to_tflite(cfg, Calibration(), str(out / "stream"),
                                        str(out), "wake.tflite", True)
    evaluate(out / "wake.tflite", rows["test"], args.cutoff)


if __name__ == "__main__":
    main()
