# Flash Colombe V11 on a CoreZero S3 + MIC+

For the **16 MB ESP32-S3** with octal PSRAM. Both images include the bootloader, partition table, V11 and the original [cacabribri.wav](../../../assets/cacabribri.wav) response. Both flash the LED three times. Built with ESP-IDF 5.5.3 and checked offline. Hardware validation is pending.

| Image | GPIO1 and audio capture |
|---|---|
| [**SERVICE · pump ON · voice · capture detections and rejects**](https://raw.githubusercontent.com/RASPIAUDIO/voice-activated-dove/main/firmware/prebuilt/V11/CoreZero-S3-MICplus-Colombe-V11-SERVICE-PUMP-ON-VOICE-CAPTURE-REJECTS-merged-0x0.bin) | Physical pin 11 drives the controller for 3 seconds, followed by 5 seconds off. Stores 3 seconds of microphone audio and 100 scores per event. |
| [**TEST · pump OFF · voice · no capture**](https://raw.githubusercontent.com/RASPIAUDIO/voice-activated-dove/main/firmware/prebuilt/V11/CoreZero-S3-MICplus-Colombe-V11-TEST-PUMP-OFF-VOICE-NO-CAPTURE-merged-0x0.bin) | Holds GPIO1 low after initialization. No microphone audio is saved. |

**Disconnect the motor before flashing.** SERVICE can start the pump automatically after boot, including on a false detection. Follow the [one-wire guide](../../../docs/one-wire.md). Reconnect with power off after checking the serial log. Only use capture where people have agreed to recording.

## From a remote machine

Use the repository root on the machine connected to the board. Close other serial tools and replace `COM73` if needed. Install esptool with `python -m pip install "esptool>=4.8,<5"`. Select **one** variant. The helper checks the SHA-256 digest and writes the bootloader, partition table and application while skipping the NVS and PHY area. It does not erase the capture partition.

**SERVICE** for the operating dispenser with local event recording

~~~sh
python firmware/prebuilt/V11/flash.py --variant service --port COM73
~~~

**TEST** for a dry run with spoken feedback

~~~sh
python firmware/prebuilt/V11/flash.py --variant test --port COM73
~~~

Replace `--port COM73` with `--check-only` for offline verification. [Machine-readable configuration](manifest.json) · [SHA-256 checksums](SHA256SUMS).

For a flasher that accepts only one file, use the selected **merged .bin at 0x0**. Its padding replaces the NVS and PHY region. Prefer the helper to preserve those sectors. Do not select full chip erase. The TFLite file alone cannot boot the board.

## Confirm installation

Look for `V11 | model=4c864148`, `cutoff=252/256 window=5` and `one_wire=1 run=3000ms cooldown=5000ms`. SERVICE should report `pump=1`, `capture: ready` and `capture=1 near_misses=1`. TEST should report `pump=0` and `capture=0`.

The SERVICE helper first saves the entire 12 MiB capture partition locally under `captures/before-v11-*/capture.bin` with a SHA-256 checksum. If this read fails or is incomplete, the helper stops before writing firmware. This backup is local to the flashing machine and can contain private conversations. Keep it private. To decode a backup, run `python tools/dump_captures.py --image PATH_TO_CAPTURE_BIN`. Flashing the merged file directly skips this backup.

To collect current events over USB, close the serial monitor and run the following command.

~~~sh
python tools/dump_captures.py --port COM73
~~~

The capture ring starts at `0x310000`. The two merged images end well below it. On boot SERVICE resumes at the next slot, overwriting the oldest recording when full. Rejected candidates at or above 220/256 share the 128 slots. Events during a write can be dropped. Use serial logs to count detections and the model column to distinguish V8 from V11. Neither image streams microphone audio over USB.

[Research, comparison and source build](../../../experiments/micplus-v11/README.md) · [Non-commercial evaluation terms](../../../experiments/micplus-v8/NOTICE.md)
