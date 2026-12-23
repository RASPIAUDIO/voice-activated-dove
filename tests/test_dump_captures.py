"""Decode a simulated capture partition without a board."""
from pathlib import Path
import csv
import re
import struct
import sys
import tempfile
import unittest
import wave
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from dump_captures import AUDIO_BYTES, HEADER, MAGIC, OFFSET, SIZE, SLOT_BYTES, export, parse


def slot(sequence, kind=1, fill=1, magic=MAGIC):
    audio = struct.pack("<h", fill) * (AUDIO_BYTES // 2)
    scores = bytes(range(100))
    body = HEADER.pack(magic, sequence, 0xABCD1234, 77, 0x9CAACC5F, 16000, 48000, 1265, 5, 252,
                       41, 26, kind, 1, 13.5, scores, zlib.crc32(audio), 0)[:-4]
    data = audio + body + struct.pack("<I", zlib.crc32(body))
    return data + b"\xff" * (SLOT_BYTES - len(data))


class CaptureTests(unittest.TestCase):
    def test_parse_orders_and_skips_invalid(self):
        blank = b"\xff" * SLOT_BYTES
        torn = bytearray(slot(9))
        torn[AUDIO_BYTES + 20] ^= 1
        image = slot(130, kind=2) + blank + slot(3, fill=-5) + bytes(torn) + slot(4, magic=b"OTHERFMT")
        clips = parse(image)
        self.assertEqual([meta["sequence"] for meta, _ in clips], [3, 130])
        meta, audio = clips[0]
        self.assertEqual((meta["kind"], meta["slot"], meta["mean_score"], meta["model"]), ("detected", 2, 253.0, "9caacc5f"))
        self.assertEqual((meta["audio_ok"], meta["noisy_background"], meta["noise_rms"]), (1, 1, 13.5))
        self.assertEqual(meta["scores"].split()[-1], "99")
        self.assertEqual(struct.unpack("<h", audio[:2])[0], -5)
        self.assertEqual(clips[1][0]["kind"], "rejected")

    def test_corrupt_audio_is_flagged(self):
        image = bytearray(slot(1))
        image[10] ^= 0x40
        self.assertEqual(parse(bytes(image))[0][0]["audio_ok"], 0)

    def test_export_writes_wav_and_table(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / "out"
            self.assertEqual(export(slot(7) + slot(8, kind=2), folder), 2)
            with wave.open(str(folder / "cap-00007-detected.wav")) as audio:
                self.assertEqual((audio.getframerate(), audio.getnframes(), audio.getnchannels()), (16000, 48000, 1))
            with (folder / "captures.csv").open(encoding="utf-8") as table:
                rows = list(csv.DictReader(table))
            self.assertEqual([row["file"] for row in rows], ["cap-00007-detected.wav", "cap-00008-rejected.wav"])
            self.assertEqual(rows[0]["label"], "")
            self.assertEqual(export(b"\xff" * SLOT_BYTES, Path(temp) / "empty"), 0)

    def test_layout_matches_firmware(self):
        header = (ROOT / "firmware/main/capture.h").read_text(encoding="utf-8")
        self.assertIn(f'"{HEADER.format}"', header)
        self.assertEqual(int(re.search(r"CAPTURE_SLOT_BYTES (\w+)", header)[1], 0), SLOT_BYTES)
        self.assertEqual(int(re.search(r"CAPTURE_SAMPLES (\d+)", header)[1]) * 2, AUDIO_BYTES)
        row = next(line for line in (ROOT / "firmware/partitions.csv").read_text().splitlines()
                   if line.startswith("capture,"))
        self.assertEqual([int(value, 0) for value in row.split(",")[3:5]], [OFFSET, SIZE])
        self.assertEqual(SIZE % SLOT_BYTES, 0)


if __name__ == "__main__":
    unittest.main()
