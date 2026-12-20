"""Test the replay protocol without a connected board or speaker."""
from pathlib import Path
import hashlib
import sys
import unittest
from unittest.mock import Mock
import zlib

if sys.platform != "win32":
    sys.modules.setdefault("winsound", Mock())

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from collect_mic import CRC, Decoder, HEADER, MAGIC, PCM_BYTES
from replay_mic import check_profile


def frame(tag, cutoff=248):
    payload = HEADER.pack(MAGIC, 13, 253, 1253, 37, 7, cutoff, 0, tag) + bytes(PCM_BYTES)
    return next(Decoder().feed(payload + CRC.pack(zlib.crc32(payload))))


class ProfileTests(unittest.TestCase):
    def test_known_profiles(self):
        model = ROOT / "experiments/micplus-v8/wake.tflite"
        v8 = int(hashlib.sha256(model.read_bytes()).hexdigest()[:8], 16)
        self.assertEqual(v8, 0x9CAACC5F)
        for tag in (0x2B036DA1, v8):
            self.assertEqual(check_profile(frame(tag), None), tag)
            self.assertEqual(check_profile(frame(tag), tag), tag)

    def test_reject_unknown_mixed_and_wrong_threshold(self):
        for sample, previous in ((frame(0), None), (frame(0x9CAACC5F), 0x2B036DA1),
                                 (frame(0x9CAACC5F, 252), None)):
            with self.assertRaises(RuntimeError):
                check_profile(sample, previous)


if __name__ == "__main__":
    unittest.main()
