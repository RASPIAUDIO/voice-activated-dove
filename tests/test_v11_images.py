"""Verify both release images and mock the serial writer. No hardware needed."""
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "firmware/prebuilt/V11"
spec = importlib.util.spec_from_file_location("flash_v11", DIST / "flash.py")
flash = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flash)


class V11(unittest.TestCase):
    def test_release(self):
        manifest = json.loads((DIST / "manifest.json").read_text())
        model = (ROOT / "experiments/micplus-v11/wake.tflite").read_bytes()
        self.assertEqual(hashlib.sha256(model).hexdigest(), manifest["model_sha256"])
        for variant in ["service", "test"]:
            data = flash.verify(variant)
            app = data[flash.APP:]
            self.assertEqual(app.count(model), 1)
            self.assertIn(b"V11 | model=", app)
            self.assertEqual(b"near_misses=" in app, variant == "service")
            self.assertEqual(b"DRY RUN\0" in app, variant == "test")
            parts = {}
            for off in range(0x8000, 0x9000, 32):
                magic, _, _, start, size, name = struct.unpack_from("<HBBII16s", data, off)
                if magic != 0x50AA:
                    break
                parts[name.rstrip(b"\0")] = (start, size)
            self.assertEqual(parts[b"factory"], (0x10000, 0x300000))
            self.assertEqual(parts[b"capture"], (0x310000, 0xC00000))

    def test_write_ranges(self):
        for variant in ["test", "service"]:
            blob = flash.verify(variant)

            def inspect(cmd, check):
                self.assertTrue(check)
                if "read_flash" in cmd:
                    self.assertEqual(cmd[-3:-1], ["0x310000", "0xc00000"])
                    Path(cmd[-1]).write_bytes(b"\xff" * flash.SIZE)
                    return
                self.assertEqual(cmd[3:9], ["--chip", "esp32s3", "--port", "mock", "write_flash", "0x0"])
                self.assertEqual(Path(cmd[9]).read_bytes(), blob[:0x9000])
                self.assertEqual(cmd[10], "0x10000")
                self.assertEqual(Path(cmd[11]).read_bytes(), blob[0x10000:])
                self.assertEqual(len(cmd), 12)

            with tempfile.TemporaryDirectory() as tmp, patch.object(flash, "BACKUPS", Path(tmp)), \
                 patch("sys.argv", ["flash.py", "--variant", variant, "--port", "mock"]), \
                 patch.object(flash.subprocess, "run", side_effect=inspect) as process:
                flash.main()
                self.assertEqual(process.call_count, 2 if variant == "service" else 1)
                if variant == "service":
                    self.assertIn("read_flash", process.call_args_list[0].args[0])
                    self.assertEqual(next(Path(tmp).glob("*/capture.bin")).stat().st_size, flash.SIZE)
                self.assertIn("write_flash", process.call_args.args[0])

    def test_short_backup_aborts_before_flash(self):
        def partial(cmd, check):
            self.assertIn("read_flash", cmd)
            Path(cmd[-1]).write_bytes(b"short")

        with tempfile.TemporaryDirectory() as tmp, patch.object(flash, "BACKUPS", Path(tmp)), \
             patch("sys.argv", ["flash.py", "--variant", "service", "--port", "mock"]), \
             patch.object(flash.subprocess, "run", side_effect=partial) as process:
            with self.assertRaises(ValueError):
                flash.main()
            process.assert_called_once()

    def test_corruption(self):
        with patch.object(Path, "read_bytes", return_value=b"broken"):
            with self.assertRaises(ValueError):
                flash.verify("service")


if __name__ == "__main__":
    unittest.main()
