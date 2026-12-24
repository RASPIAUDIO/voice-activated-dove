"""Check a V11 image offline or install it on a CoreZero S3 with esptool."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
APP = 0x10000
CAPTURE = 0x310000
SIZE = 0xC00000
BACKUPS = HERE.parents[2] / "captures"


def backup(port):
    """Preserve even partially written slots before the capture ring resumes."""
    directory = BACKUPS / datetime.now().strftime("before-v11-%Y%m%d-%H%M%S-%f")
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    partial = directory / "capture.partial"
    print(f"Backing up the 12 MiB capture ring locally in {directory}", flush=True)
    subprocess.run([sys.executable, "-m", "esptool", "--chip", "esp32s3",
                    "--port", port, "--after", "no_reset", "read_flash",
                    hex(CAPTURE), hex(SIZE), str(partial)], check=True)
    if partial.stat().st_size != SIZE:
        raise ValueError("Incomplete backup. Flash cancelled.")
    digest = hashlib.sha256(partial.read_bytes()).hexdigest()
    partial.rename(directory / "capture.bin")
    (directory / "SHA256SUMS").write_text(f"{digest}  capture.bin\n", encoding="ascii")
    print(f"Saved capture.bin  SHA256 {digest}", flush=True)


def verify(variant):
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    item = manifest["images"][variant]
    image = HERE / item["file"]
    blob = image.read_bytes()
    if len(blob) != item["bytes"] or hashlib.sha256(blob).hexdigest() != item["sha256"]:
        raise ValueError(f"{image.name} failed SHA-256 or length check")
    app = blob[APP:]
    if not (blob.startswith(b"\xe9") and app.startswith(b"\xe9") and len(blob) < CAPTURE
            and blob[0x9000:APP] == b"\xff" * (APP - 0x9000)
            and item["app_version"].encode() in app
            and hashlib.sha256(app[:-32]).digest() == app[-32:]):
        raise ValueError("Unexpected merged image or application digest")
    if item["pump"] != (variant == "service") or item["capture"] != item["pump"]:
        raise ValueError("Unexpected pump or capture configuration")
    print(f"Verified {image.name}  SHA256 {item['sha256']}", flush=True)
    return blob


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=("service", "test"), required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-only", action="store_true", help="No serial access")
    mode.add_argument("--port", help="Write to this serial port. Disconnect the motor first.")
    args = parser.parse_args()
    data = verify(args.variant)
    if args.check_only:
        return
    if args.variant == "service":
        print("SERVICE enables GPIO1 and records triggers and rejected candidates.", flush=True)
        backup(args.port)
    # The merged file contains padding over NVS and PHY. Skip that region.
    with tempfile.TemporaryDirectory() as tmp:
        boot = Path(tmp) / "boot-and-table.bin"
        app = Path(tmp) / "application.bin"
        boot.write_bytes(data[:0x9000])
        app.write_bytes(data[APP:])
        subprocess.run([sys.executable, "-m", "esptool", "--chip", "esp32s3",
                        "--port", args.port, "write_flash", "0x0", str(boot),
                        hex(APP), str(app)], check=True)


if __name__ == "__main__":
    main()
