"""Make a local French starter corpus. Each voice variant stays in one split."""
import argparse
import io
import subprocess
import wave
from pathlib import Path

import numpy as np


def say(text, voice, rate, pitch):
    cmd = ["espeak-ng", "-v", voice, "-s", str(rate), "-p", str(pitch),
           "-z", "--stdout", "--", text]
    with wave.open(io.BytesIO(subprocess.check_output(cmd))) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2")
        return np.interp(np.arange(0, len(x), w.getframerate() / 16000),
                         np.arange(len(x)), x).astype("<i2")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--phrase", default="Caca colombe")
    p.add_argument("--voice", default="fr")
    p.add_argument("--confusers", type=Path, default=Path("negatives.txt"))
    p.add_argument("--out", type=Path, default=Path("clips"))
    a = p.parse_args()
    negatives = [t.strip() for t in a.confusers.read_text("utf8").splitlines() if t.strip()]
    if not negatives or any(a.phrase.casefold() in n.casefold() for n in negatives):
        p.error("Supply negatives without the target phrase")
    a.out.mkdir(parents=True, exist_ok=False)
    groups = {"train": "m1 m2 m4 m5 m6 f1 f2 f4 croak adam Alex Andrea Alicia",
              "val": "m7 f5", "test": "m3 f3 m8 whisper"}
    for split, voices in groups.items():
        for variant in voices.split():
            for label, texts in (("yes", [a.phrase] * 6), ("no", negatives)):
                folder = a.out / split / label
                folder.mkdir(parents=True, exist_ok=True)
                for i, text in enumerate(texts):
                    for j, rate in enumerate([150, 178, 204]):
                        pcm = say(text, a.voice + "+" + variant, rate, 34 + (i * 7 + j * 3) % 35)
                        with wave.open(str(folder / f"{variant}-{i}-{j}.wav"), "wb") as w:
                            w.setparams((1, 2, 16000, 0, "NONE", "PCM"))
                            w.writeframes(pcm.tobytes())
        print(split, len(list((a.out / split).glob("*/*.wav"))), "clips")


if __name__ == "__main__":
    main()
