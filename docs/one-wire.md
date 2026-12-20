# One control lead and a spoken reply

[Project](../README.md) · [Original WAV](../assets/cacabribri.wav) · [Power options](wiring.md#4-choose-one-motor-supply) · [Settings](../firmware/main/settings.h)

Say **“Caca Colombe”**. An accepted detection starts the reply, three LED flashes and a three-second pump cycle together. The original French recording lasts 7.68 seconds. The recording continues after the pump stops.

| Elapsed time | What happens |
|---|---|
| 0 s | GPIO1 goes high when motor output is enabled. Audio starts on both MIC+ speakers. |
| 3 s | An independent timer lowers GPIO1 and starts the five-second pause. |
| About 7.7 s | Playback finishes. The detector receives silence for about another 200 ms to suppress echoes. |
| 8 s at the earliest | A new detection can request another dose. Ignored requests never queue up. |

## Connect the existing driver

Disconnect power before wiring. This version assumes the DRV8833 has **AIN2 held low independently**. Verify that connection on the driver. If you cannot verify it, use the [two-input starter](wiring.md) with an accessible driver. The single lead carries a control signal. The driver also needs power and a common ground.

~~~text
CoreZero S3 + MIC+                   DRV8833                 Pump
pin 11  GPIO1  --------------------> AIN1
pin  6  GND    --------------------- GND
                                     AIN2 held low locally
                                     AOUT1 ----------------- lead 1
                                     AOUT2 ----------------- lead 2
motor supply + --------------------- VIN
motor supply - --------------------- GND
~~~

With USB-C toward you and the green speaker terminal on the right, pin 11 is the sixth contact from the left in the row closer to the speakers. Pin 6 is the third contact on the back row. Leave pin 13 free. Leave pin 4 disconnected when using the separate motor supply shown here. [Check voltage and current before powering the driver](wiring.md#4-choose-one-motor-supply).

## Build and check the sound

1. Leave the motor disconnected. In the repository's `firmware` directory, use Python 3 with NumPy and SciPy to prepare the included WAV.

   ~~~sh
   python -m pip install numpy scipy
   python prepare_reply.py
   ~~~

   The script writes `main/reply.h` with 122,880 mono samples at 16 kHz. To change the response, run `python prepare_reply.py path/to/reply.wav` with a 16-bit PCM WAV lasting 0.1 to 7.68 seconds. Short clips get enough silence for three flashes. Rebuild after changing the file.

2. In [settings.h](../firmware/main/settings.h), set `DOVE_ONE_WIRE` to `1`. Leave `PUMP_ENABLED` at `0`. Use the same ESP-IDF 5.5.3 setup as the [starter](../README.md#first-beep-in-four-steps). Back up your board first. Replace COM73 with your port.

   ~~~sh
   idf.py -B build-voice set-target esp32s3
   idf.py -B build-voice build
   idf.py -B build-voice -p COM73 flash monitor
   ~~~

3. Check the boot log for `cutoff=252/256 window=5 gate=26/110`, `pump=0` and `one_wire=1 run=3000ms cooldown=5000ms`. Hold the yellow button for one second to test playback alone. The stock clip should log `reply blocks=768/768 LED=6/6`. The output amplitude is divided by eight because higher levels distorted the sound on our MIC+ V3.01.

4. After the button test finishes, say the phrase. Look for `DRY RUN 3000 ms` and `OFF, cooldown 5000 ms`. The firmware requires a five-score average of at least 252/256 from the [starter classifier](experiments.md) and at least 26 active frames in the last 110. This higher threshold may reduce false triggers at the cost of missing some valid commands. Voice performance can differ from the V5 research prototype. Test ordinary conversation and running water before enabling dispensing.

5. With the pump still disconnected, set `PUMP_ENABLED` to `1`, rebuild and flash. Verify pin 11 against pin 6 with a logic analyzer. Expect a three-second high pulse and at least five seconds low. Check that the button alone leaves the output low. Power down before connecting the pump. Keep electronics dry and [measure the dose](wiring.md#6-calibrate-with-the-actual-soap) over a catch cup. Adjust `PULSE_MS` for the pump and soap you use. Restore `PUMP_ENABLED 0` for further voice tests.

## Check the timer on a computer

From the repository root, run `sh tests/pump.sh` with a C compiler. It checks both wiring modes with the output disabled and enabled, including the cooldown boundary and timer failure. A simulated test cannot measure liquid volume.
