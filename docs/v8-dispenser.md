# V8 dispenser · Pump ON and spoken reply

[Download the complete firmware](https://github.com/RASPIAUDIO/voice-activated-dove/releases/download/v8-dispenser/CoreZero-S3-V8-PUMP-ON-voice.zip) · [One-wire diagram](one-wire.md) · [Original recording](../assets/cacabribri.wav) · [Pump-off test build](micplus-v8.md)

**The prebuilt dispenser can start the pump automatically after boot.** Disconnect the motor before flashing. This experimental build targets the RaspiAudio CoreZero S3 with 16 MB flash, octal PSRAM and a MIC+. The V8 model is for [non-commercial evaluation](../experiments/micplus-v8/NOTICE.md).

## What happens when the dove hears “Caca Colombe”?

| Time after detection | Action |
|---|---|
| 0 s | GPIO1 goes high. Playback of `cacabribri.wav` starts on both speakers and the LED flashes three times. |
| 3 s | An independent timer pulls GPIO1 low. The five-second cooldown begins. |
| 7.68 s | The recording finishes. The detector briefly suppresses speaker feedback. |
| 8 s or later | The next accepted command can start a dose. No requests are queued. |

The short startup beep remains. Hold the yellow button for one second to check the recording and LED without requesting a dose. The audio uses the previous MIC+ volume setting. USB microphone collection is disabled.

The model is V8 (`9caacc5f`), with the adaptive activity gate and the stricter dispenser threshold of 252/256 over five scores. It requires 26 active frames in the last 110. In the [PC simulation](../experiments/micplus-v8/results.csv) at these settings, V8 produced two false triggers in 1 h 57 min of French speech mixed with running water. This cannot predict daily performance. The timer has been tested on a host. Physical dispensing and playback with this build are still unverified.

## Flash and test

1. Back up the current board. Disconnect motor power and leave the pump disconnected. Use the single-control driver with physical pin 11 (GPIO1) going to AIN1, a common ground, and AIN2 independently held low. Leave pin 13 unused. Follow the [wiring and supply checks](one-wire.md#connect-the-existing-driver).
2. Extract the entire ZIP. Close serial monitors. In an ESP-IDF 5.5.3 terminal in the extracted folder, replace PORT with the actual USB port.

   ~~~sh
   python -m esptool --chip esp32s3 --port PORT write_flash @flash_args
   ~~~

3. Check the boot log for `V8 dispenser`, `model=9caacc5f`, `pump=1`, `cutoff=252/256`, `one_wire=1 run=3000ms cooldown=5000ms` and `collection=0`. After startup, test the yellow button and look for `reply blocks=768/768 LED=6/6`.
4. Say the phrase and check for `ON 3000 ms` followed by `OFF, cooldown 5000 ms`. Verify the pulse at pin 11 before powering down and connecting the motor. Use a catch cup for a supervised trial and keep the power switch accessible. Check unwanted triggers with the motor disconnected before leaving the dispenser in service.

## Build from source

From the repository's `firmware` directory in an ESP-IDF 5.5.3 terminal, start with a fresh build directory. The V8 profile selects the model and one-wire reply. The pump requires its own explicit build option.

~~~sh
python -m pip install numpy scipy
python prepare_reply.py
idf.py -B build-v8 -D IDF_TARGET=esp32s3 -D DOVE_V8_DISPENSER=ON -D DOVE_COLLECTION=OFF -D DOVE_ENABLE_PUMP=ON build
~~~

For a spoken test without motor output, use a fresh directory and set `DOVE_ENABLE_PUMP=OFF`. The separate USB capture profile uses the [collection instructions](micplus-v8.md).
