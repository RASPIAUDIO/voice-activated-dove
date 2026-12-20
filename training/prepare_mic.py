"""Turn MIC+ sessions into MixedNet clips and simulate recorded noise conditions."""

import argparse
import csv
import json
from pathlib import Path
import tempfile
import wave

import numpy as np


RATE = 16000
WINDOW = 25280
POSITIVE_WINDOW = 22400
SPLITS = ("train", "val", "test")


def read_wav(path):
    with wave.open(str(path), "rb") as audio:
        if audio.getparams()[:3] != (1, 2, RATE):
            raise ValueError(f"Expected 16 kHz mono PCM16: {path}")
        return np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2")


def write_wav(path, samples):
    with wave.open(str(path), "wb") as audio:
        audio.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        audio.writeframes(np.rint(samples).clip(-32768, 32767).astype("<i2").tobytes())


def crop_phrase(samples):
    if len(samples) <= POSITIVE_WINDOW:
        return samples
    # Keep the highest-energy 1.4 s, searching on the same 10 ms grid as the device.
    power = np.cumsum(np.r_[0.0, samples.astype(float) ** 2])
    begins = np.arange(0, len(samples) - POSITIVE_WINDOW + 1, 160)
    start = begins[np.argmax(power[begins + POSITIVE_WINDOW] - power[begins])]
    return samples[start:start + POSITIVE_WINDOW]


def ambient_windows(session, samples):
    # Offsets refer to samples physically present in the WAV. Split at every USB gap.
    with (session / "scores.csv").open(newline="", encoding="utf-8") as source:
        edges = [0, *(int(row["sample"]) for row in csv.DictReader(source) if int(row["missing_before"])),
                 len(samples)]
    for left, right in zip(edges, edges[1:]):
        for offset in range(left, right - WINDOW + 1, WINDOW):
            yield offset, samples[offset:offset + WINDOW]


def mix_at_snr(phrase, noise, snr):
    target = np.zeros(POSITIVE_WINDOW, dtype=float)
    start = (POSITIVE_WINDOW - len(phrase)) // 2
    target[start:start + len(phrase)] = phrase
    background = noise[:POSITIVE_WINDOW].astype(float)
    background -= np.mean(background)
    voice = phrase.astype(float)
    voice_rms = np.sqrt(np.mean(voice ** 2))
    noise_rms = np.sqrt(np.mean(background[start:start + len(voice)] ** 2))
    if voice_rms < 1 or noise_rms < 1:
        return None
    result = target + background * (voice_rms / noise_rms) * 10 ** (-snr / 20)
    return result * min(1.0, 32000 / max(1.0, np.max(np.abs(result))))


def prepare(groups, output, snrs):
    rng = np.random.default_rng(42)
    selected = set()
    counts = {split: {"no": 0, "yes": 0} for split in SPLITS}
    sources, clips, backgrounds, phrases = [], [], [], []
    output = output.resolve()
    if output.exists():
        raise FileExistsError(f"Output already exists: {output}")
    if not any(groups.values()):
        raise ValueError("Select at least one collection session")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="mic-clips-", dir=output.parent) as temp:
        corpus = Path(temp) / "corpus"
        for split in SPLITS:
            for label in ("no", "yes"):
                (corpus / split / label).mkdir(parents=True)

        def save(split, label, kind, samples, origin, **fields):
            counts[split][label] += 1
            path = Path(split) / label / f"mic-{counts[split][label]:05d}-{kind}.wav"
            write_wav(corpus / path, samples)
            clips.append({"file": path.as_posix(), "kind": kind, "source": origin, **fields})

        for split, folders in groups.items():
            for folder in folders:
                session = folder.resolve()
                if session in selected:
                    raise ValueError(f"Session assigned more than once: {session}")
                selected.add(session)
                manifest = json.loads((session / "session.json").read_text(encoding="utf-8"))
                origin = str(session)
                note = manifest.get("note", "")
                sources.append({"session": origin, "split": split, "mode": manifest["mode"], "note": note})
                if manifest["mode"] == "ambient":
                    recorded = read_wav(session / "audio.wav")
                    for offset, noise in ambient_windows(session, recorded):
                        save(split, "no", "ambient", noise, origin, sample=offset, condition=note)
                        if split == "train" and float(np.std(noise)) >= 1:
                            backgrounds.append((noise, origin, note, offset))
                    for event in manifest["clips"]:
                        if not event.get("complete"):
                            continue
                        samples = read_wav(session / event["file"])
                        end = min(len(samples), event["before_ms"] * (RATE // 1000) + RATE // 5)
                        if end >= WINDOW:
                            save(split, "no", "trigger", samples[end - WINDOW:end], origin,
                                 trigger=event["file"], condition=note)
                elif manifest["mode"] == "guided":
                    for item in manifest["clips"]:
                        if item.get("complete"):
                            if item.get("accepted") is False:
                                continue
                            phrase = crop_phrase(read_wav(session / item["file"]))
                            if phrase.size:
                                save(split, "yes", "phrase", phrase, origin, trial=item["file"], condition=note)
                                if split == "train":
                                    phrases.append((phrase, origin, item["file"]))
                else:
                    raise ValueError(f"Unknown collection mode: {session}")

        if backgrounds:
            for phrase, origin, trial in phrases:
                for snr in snrs:
                    noise, noise_origin, condition, offset = backgrounds[rng.integers(len(backgrounds))]
                    mixed = mix_at_snr(phrase, noise, snr)
                    if mixed is not None:
                        save("train", "yes", "mix", mixed, origin, trial=trial, noise_session=noise_origin,
                             condition=condition, noise_sample=offset, snr_db=snr)
        (corpus / "mic-corpus.json").write_text(json.dumps({"sources": sources, "counts": counts, "clips": clips},
                                                           indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        corpus.rename(output)
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for split in SPLITS:
        parser.add_argument(f"--{split}", nargs="+", default=[], type=Path, help=f"collection folders for {split}")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--snr", type=float, nargs="*", default=[-3, 3, 9], help="training mixes in dB")
    args = parser.parse_args()
    try:
        counts = prepare({split: getattr(args, split) for split in SPLITS}, args.out, args.snr)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")
    for split, labels in counts.items():
        print(f"{split}: {labels['yes']} positive, {labels['no']} negative")
    if any(not count for labels in counts.values() for count in labels.values()):
        print("Collection intermédiaire. L’entraînement complet requiert les deux classes dans chaque split.")


if __name__ == "__main__":
    main()
