"""Extract the clips that the capture firmware saved to flash.

Read the board over USB, or decode an image made earlier:

    python tools/dump_captures.py --port COM15
    python tools/dump_captures.py --image capture.bin
"""

import argparse
import csv
from datetime import datetime
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import wave
import zlib

OFFSET = 0x310000
SIZE = 0xC00000
SLOT_BYTES = 0x18000
SAMPLES = 48000
AUDIO_BYTES = SAMPLES * 2
MAGIC = b"DOVECAP1"
# Matches capture_header_t in firmware/main/capture.h.
HEADER = struct.Struct("<8s6IH6Bf100s2I")
KINDS = {1: "detected", 2: "rejected"}
assert HEADER.size == 152 and AUDIO_BYTES + HEADER.size <= SLOT_BYTES


def parse(image):
    """Yield (metadata, pcm bytes) for every valid slot, oldest first."""
    clips = []
    for slot in range(len(image) // SLOT_BYTES):
        base = slot * SLOT_BYTES
        raw = image[base + AUDIO_BYTES:base + AUDIO_BYTES + HEADER.size]
        (magic, sequence, boot_id, uptime_s, model_tag, rate, samples, score_sum, window, cutoff,
         activity, min_active, kind, flags, noise, scores, audio_crc, crc) = HEADER.unpack(raw)
        if magic != MAGIC or crc != zlib.crc32(raw[:-4]):
            continue
        audio = image[base:base + AUDIO_BYTES]
        clips.append(({
            "sequence": sequence,
            "kind": KINDS.get(kind, str(kind)),
            "boot_id": f"{boot_id:08x}",
            "uptime_s": uptime_s,
            "model": f"{model_tag:08x}",
            "mean_score": round(score_sum / max(1, window), 1),
            "cutoff": cutoff,
            "active_frames": activity,
            "min_active": min_active,
            "noise_rms": round(noise, 1),
            "noisy_background": flags & 1,
            "audio_ok": int(samples == SAMPLES and audio_crc == zlib.crc32(audio)),
            "slot": slot,
            "sample_rate": rate,
            # One score per 30 ms, oldest first. The last one is the trigger.
            "scores": " ".join(map(str, scores)),
        }, audio))
    return sorted(clips, key=lambda clip: clip[0]["sequence"])


def esptool(port, *command):
    subprocess.run([sys.executable, "-m", "esptool", "--chip", "esp32s3", "--port", port, *command], check=True)


def export(image, folder):
    clips = parse(image)
    if not clips:
        return 0
    folder.mkdir(parents=True, exist_ok=False)
    fields = ["file", *(key for key in clips[0][0] if key != "sample_rate"), "label"]
    with (folder / "captures.csv").open("w", newline="", encoding="utf-8") as table:
        writer = csv.DictWriter(table, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for meta, audio in clips:
            name = f"cap-{meta['sequence']:05d}-{meta['kind']}.wav"
            with wave.open(str(folder / name), "wb") as out:
                out.setparams((1, 2, meta["sample_rate"], 0, "NONE", "not compressed"))
                out.writeframes(audio)
            # Fill the label column by ear: yes, no or unsure.
            writer.writerow({"file": name, "label": "", **meta})
    return len(clips)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--port", help="serial port of the CoreZero S3. Close any serial monitor first")
    source.add_argument("--image", type=Path, help="raw copy of the capture partition")
    parser.add_argument("--out", type=Path, help="output folder. Default captures/flash-DATE-TIME")
    parser.add_argument("--erase", action="store_true", help="with --port, clear the partition after a successful export")
    args = parser.parse_args()
    if args.erase and not args.port:
        parser.error("--erase requires --port")
    folder = args.out or Path("captures") / datetime.now().strftime("flash-%Y%m%d-%H%M%S")
    if args.image:
        image = args.image.read_bytes()
    else:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "capture.bin"
            esptool(args.port, "read_flash", hex(OFFSET), hex(SIZE), str(path))
            image = path.read_bytes()
    count = export(image, folder)
    if not count:
        print("No capture found. Check that the firmware was built with DOVE_CAPTURE=ON.")
        return
    print(f"{count} clips in {folder}")
    if args.erase:
        esptool(args.port, "erase_region", hex(OFFSET), hex(SIZE))


if __name__ == "__main__":
    main()
