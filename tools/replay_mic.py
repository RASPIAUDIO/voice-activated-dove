import argparse
import asyncio
from collections import deque
import csv
from datetime import datetime
import json
from pathlib import Path
import shutil
import subprocess
import time
import wave
import winsound

import numpy as np

from collect_mic import UsbCapture, open_wav, RATE, SAMPLES


CASES = [
    ("Caca Colombe", True, "Denise", "+0%"),
    ("Coucou Colombe", False, "Denise", "+0%"),
    ("Coca-Cola", False, "Henri", "+0%"),
    ("Caca Colombe", True, "Henri", "+0%"),
    ("Caca", False, "Denise", "+0%"),
    ("Colombe", False, "Henri", "+0%"),
    ("Caca Colombe", True, "Denise", "+15%"),
    ("Coucou Colombe", False, "Henri", "+10%"),
    ("Caca Colombe", True, "Henri", "-15%"),
]


async def prepare(root):
    import edge_tts

    semaphore = asyncio.Semaphore(3)
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg introuvable")

    async def one(i, phrase, target, voice, rate):
        filename = root / "stimuli" / f"{i:02}.wav"
        async with semaphore:
            compressed = filename.with_suffix(".mp3")
            await edge_tts.Communicate(phrase, f"fr-FR-{voice}Neural", rate=rate).save(str(compressed))
        waveform = subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(compressed),
                                   "-f", "s16le", "-ac", "1", "-ar", str(RATE), "pipe:1"],
                                  check=True, stdout=subprocess.PIPE).stdout
        samples = np.frombuffer(waveform, "<i2").astype(float)
        peak = np.max(np.abs(samples))
        if peak == 0:
            raise RuntimeError(f"Stimulus silencieux: {phrase}")
        samples = np.rint(samples * (21000 / peak)).astype("<i2")
        with open_wav(filename) as wav:
            wav.writeframes(samples.tobytes())
        compressed.unlink()
        return {"number": i, "text": phrase, "target": target, "voice": voice, "rate": rate,
                "stimulus": str(filename.relative_to(root)), "playback_seconds": len(samples) / RATE}

    return await asyncio.gather(*(one(i, *case) for i, case in enumerate(CASES, 1)))


def signal_check(played, recorded, preroll):
    """Find the played waveform in the acoustic recording within the expected start region."""
    with wave.open(str(played), "rb") as wav:
        reference = np.frombuffer(wav.readframes(wav.getnframes()), "<i2").astype(float)
    x = np.frombuffer(recorded, "<i2").astype(float)
    baseline = x[:preroll]
    n = len(reference)
    reference -= reference.mean()
    extent = 1 << (len(x) + n - 2).bit_length()
    corr = np.fft.irfft(np.fft.rfft(x, extent) * np.fft.rfft(reference, extent).conj(), extent)
    right = min(len(x) - n + 1, preroll + int(.65 * RATE))
    left = max(0, preroll - int(.25 * RATE))
    if right <= left:
        return 0.0, 0.0
    offsets = np.arange(left, right)
    cumulative = np.cumsum(np.r_[0.0, x * x])
    energy = cumulative[offsets + n] - cumulative[offsets]
    normalized = np.abs(corr[offsets]) / np.maximum(1, np.sqrt(energy) * np.linalg.norm(reference))
    best = int(np.argmax(normalized))
    rms_db_change = 20 * np.log10(max(1, np.sqrt(energy[best] / n)) / max(1, np.sqrt(np.mean(baseline ** 2))))
    return float(normalized[best]), float(rms_db_change)


MODELS = {0x2B036DA1: "V5", 0x9CAACC5F: "V8"}


def check_profile(frame, previous):
    if frame.cutoff != 248 or frame.model_tag not in MODELS:
        raise RuntimeError(f"Expected V5 or V8 at 248/256, got {frame.model_tag:08x} at {frame.cutoff}/256")
    if previous is not None and frame.model_tag != previous:
        raise RuntimeError("The model changed during replay")
    return frame.model_tag


def capture(root, cases, port, short=False):
    model_tag = None
    usb = UsbCapture(port)
    history = deque(maxlen=40)
    last_hit = float("-inf")
    previous_seq = None
    missing = 0
    sample_count = 0
    current = None
    results = []
    all_hits = []
    skipped = []
    series_started = None
    stop_at = float("inf")
    try:
        with open_wav(root / "audio.wav") as continuous, (root / "scores.csv").open("w", encoding="utf-8", newline="") as out:
            writer = csv.writer(out)
            writer.writerow(("sample", "sequence", "score", "mean_score", "active_frames", "listening", "detected",
                             "noisy_background"))

            def receive():
                nonlocal model_tag, last_hit, previous_seq, missing, sample_count, series_started, stop_at
                for frame in usb.poll():
                    if series_started is None:
                        series_started = time.monotonic()
                        if short:
                            stop_at = series_started + 19.2
                    if short and (time.monotonic() >= stop_at or sample_count >= 19.2 * RATE):
                        break
                    if model_tag is None:
                        model_tag = check_profile(frame, None)
                        print(f"MIC+ {MODELS[model_tag]} · {model_tag:08x} · 248/256", flush=True)
                    else:
                        check_profile(frame, model_tag)
                    if previous_seq is not None:
                        step = (frame.sequence - previous_seq) & 0xFFFFFFFF
                        if step == 0 or step >= 0x80000000:
                            raise RuntimeError("Le flux USB a redémarré pendant l’essai")
                        missing += step - 1
                    previous_seq = frame.sequence
                    continuous.writeframesraw(frame.pcm)
                    writer.writerow((sample_count, frame.sequence, frame.score, frame.score_sum / 5,
                                     frame.activity, int(bool(frame.flags & 2)), int(frame.detected),
                                     int(frame.noisy_background)))
                    sample_count += SAMPLES
                    history.append(frame)
                    if current is not None:
                        current.append(frame)
                    if frame.detected:
                        last_hit = time.monotonic()
                        all_hits.append(frame.sequence)
                time.sleep(.015)

            while sample_count < RATE * (1 if short else 2):
                receive()
            previous_start = float("-inf")
            for index, case in enumerate(cases):
                wait_began = time.monotonic()
                scheduled = series_started + (1.3, 3.55, 13.25, 15.65)[index] if short else previous_start + 9.0
                latest_start = stop_at - case["playback_seconds"] - 0.55
                while time.monotonic() < max(scheduled, last_hit + 8.35) and time.monotonic() < latest_start:
                    if time.monotonic() - wait_began > 25:
                        raise RuntimeError("Les déclenchements au repos empêchent le réarmement du détecteur")
                    receive()
                if time.monotonic() >= latest_start:
                    skipped.append({**case, "reason": "temps restant insuffisant après le réarmement"})
                    continue
                prefix = list(history)
                current = []
                stim = root / case["stimulus"]
                print(f"Lecture {case['number']}/{len(cases)} · {case['text']} · {case['voice']}", flush=True)
                previous_start = time.monotonic()
                winsound.PlaySound(str(stim), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
                postroll = 0.55 if short else 1.65
                end = min(stop_at, previous_start + case["playback_seconds"] + postroll)
                while time.monotonic() < end:
                    receive()
                observed = current
                current = None
                if not observed:
                    raise RuntimeError("Le MIC+ n’a livré aucune trame pendant la lecture")
                name = f"mic/{case['number']:02}.wav"
                pcm = b"".join(frame.pcm for frame in prefix + observed)
                with open_wav(root / name) as wav:
                    wav.writeframes(pcm)
                correlation, rise_db = signal_check(stim, pcm, len(prefix) * SAMPLES)
                most_confident = max(observed, key=lambda frame: frame.score_sum)
                qualifying = [frame.activity for frame in observed
                              if frame.score >= 0 and frame.score_sum >= 248 * 5 and frame.flags & 2]
                hits = [frame.sequence for frame in observed if frame.detected]
                result = {**case, "captured": name, "from_sequence": observed[0].sequence,
                          "through_sequence": observed[-1].sequence, "hits": hits,
                          "peak_mean": most_confident.score_sum / 5, "activity_at_peak": most_confident.activity,
                          "max_activity_when_score_passes": max(qualifying, default=None),
                          "noisy_frames": sum(frame.noisy_background for frame in observed),
                          "received_correlation": round(correlation, 3), "received_rms_change_db": round(rise_db, 1)}
                results.append(result)
                print(f"  {'Déclenché' if hits else 'Aucun déclenchement'}, pic {result['peak_mean']}/256, "
                      f"niveau reçu {result['received_rms_change_db']:+.1f} dB au-dessus du fond", flush=True)
            rest = stop_at if short else time.monotonic() + 1
            while time.monotonic() < rest:
                receive()
    finally:
        winsound.PlaySound(None, 0)
        usb.close()
        attributed = {seq for item in results for seq in item["hits"]}
        condition = "robinet ouvert, machine à laver éteinte" if short else "robinet fermé, machine à laver éteinte"
        report = {"condition": condition, "cutoff": 248, "audio_seconds": sample_count / RATE,
                  "model_sha256_prefix": f"{model_tag:08x}" if model_tag is not None else None,
                  "model": MODELS.get(model_tag), "sample_rate": RATE,
                  "lost_frames": missing, "crc_errors": usb.decoder.corrupt,
                  "background_hits": [seq for seq in all_hits if seq not in attributed], "trials": results,
                  "skipped": skipped}
        (root / "rejeu.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", default="COM15")
    parser.add_argument("--short-from", type=Path, help="réutiliser quatre stimuli d’une séance précédente")
    args = parser.parse_args()
    root = Path("captures") / datetime.now().strftime("%Y%m%d-%H%M%S-%f-rejeu")
    (root / "stimuli").mkdir(parents=True)
    (root / "mic").mkdir()
    if args.short_from is not None:
        previous = json.loads(args.short_from.read_text(encoding="utf-8"))["trials"]
        cases = []
        for number, old_number in enumerate((2, 1, 3, 4), 1):
            trial = next(item for item in previous if item["number"] == old_number)
            filename = root / "stimuli" / f"{number:02}.wav"
            shutil.copyfile(args.short_from.parent / trial["stimulus"], filename)
            case = {key: trial[key] for key in ("text", "target", "voice", "rate", "playback_seconds")}
            cases.append({**case, "number": number, "original_trial": old_number,
                          "stimulus": str(filename.relative_to(root))})
    else:
        cases = asyncio.run(prepare(root))
    print(f"Stimuli français prêts · {root}", flush=True)
    capture(root, cases, args.port, short=args.short_from is not None)
    print(f"Rejeu terminé · {root.resolve()}", flush=True)


if __name__ == "__main__":
    main()
