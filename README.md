![A white dove dispensing a drop of soap into an open palm. Say it. Get soap.](assets/dove.svg)

# The voice-activated dove

**Build a hands-free soap dispenser and teach it your own wake phrase.** This project pairs the [RaspiAudio CoreZero S3](https://raspiaudio.com/product/corezero-s3/) with the [MIC+](https://raspiaudio.com/product/mic/). The ESP32-S3 listens locally, flashes the LED three times and plays a short beep. An optional motor driver turns a detection into a dose of soap.

[Read the illustrated white paper (PDF)](docs/voice-activated-dove.pdf) · [Photo wiring guide (PDF)](docs/wiring-guide.pdf) · [Wire the hardware](docs/wiring.md) · [Train your phrase](training/README.md) · [See the experiments](docs/experiments.md) · [MIC+ recordings and tap tests](docs/mic-plus-essais.md)

## Hear what the microphone heard

**[Open the interactive listening lab](https://raspiaudio.github.io/voice-activated-dove/)** · Play all ten clips in your browser. No download or board required.

Why did the dove miss two commands with the tap running? Compare the real MIC+ recordings, try three levels of tap noise and follow the [illustrated recording and training guide](docs/record-and-train.md). You can also [download the offline edition](https://github.com/RASPIAUDIO/voice-activated-dove/raw/refs/heads/main/docs/mic-training-lab.zip).

## V11 field trial for CoreZero S3 + MIC+

**[Flash V11 and back up the existing recordings](firmware/prebuilt/V11/README.md)** · [Compare V8, V10, V10 strict and V11](experiments/micplus-v11/README.md)

Choose **SERVICE** for the dispenser. It runs the pump on GPIO1 for three seconds, plays the original French reply and flashes the LED. It records both detections and rejected candidates locally for debugging. **TEST** keeps the voice and LED with the pump and recording turned off. Disconnect the motor before flashing and get consent before recording.

V11 scored below the trigger threshold on all 22 shared field clips in simulation. It also missed more commands on the larger speech tests. On-device validation is pending.

## V8 firmware for CoreZero S3 + MIC+

| Download | What happens when you say “Caca Colombe” |
|---|---|
| [**Dispenser · pump ON**](https://github.com/RASPIAUDIO/voice-activated-dove/releases/download/v8-dispenser/CoreZero-S3-V8-PUMP-ON-voice.zip) | GPIO1 drives the pump controller for three seconds. The original French recording and three flashes start with the pump. USB audio collection is off. |
| [Microphone test · pump OFF](https://github.com/RASPIAUDIO/voice-activated-dove/releases/download/v8-micplus/CoreZero-S3-MICplus-V8-collection.zip) | The board reports detections and can stream audio to a USB host on request. The spoken reply stays off. |

**Disconnect the motor before flashing.** The dispenser can run automatically after boot, including on a false detection. Read the [V8 setup and testing guide](docs/v8-dispenser.md). Both V8 downloads are experimental and intended for non-commercial evaluation. [Compare models](docs/micplus-v8.md) · [Training data](https://github.com/RASPIAUDIO/voice-activated-dove/releases/tag/v8-micplus)

## Choose how the dove responds

| Build | Feedback | Driver inputs | Pump time | Pause after shutoff |
|---|---|---|---:|---:|
| [Starter](#first-beep-in-four-steps) | Beep and three flashes | Pins 11 and 13 | 250 ms | 10 s |
| [Spoken reply](docs/one-wire.md) | [Original French recording](assets/cacabribri.wav) and three flashes | Pin 11 only, AIN2 held low at the driver | 3 s | 5 s |

Both source builds above start with the motor disabled. The V8 dispenser download already enables it. The printed guides show the starter circuit. For the original bird with a single control lead, follow the [one-wire instructions](docs/one-wire.md) before connecting the driver.

## Meet the hardware

[![Illustration of the real stack. The microphone is on the small blue board below the yellow button.](assets/microphone.png)](docs/wiring.md)

The **dark blue board on the front edge** is the detachable microphone. The yellow square is a button. The green terminal on the right takes external speakers. The pump connects to a separate motor driver.

[Find the microphone in the photo](docs/wiring.md#1-find-the-microphone) · [Count the header pins](docs/wiring.md#2-count-from-the-left) · [Wire the driver](docs/wiring.md#3-connect-the-driver) · [Pololu DRV8833 carrier #2130](https://www.pololu.com/product/2130)

**Building your own dispenser?** The [Skoocom SC2201RPW, 5 V DC, Model B](docs/wiring.md#pump-for-a-diy-build) is a compact pump to try for liquid soap. See the buying link, label photo and clearance checks before ordering. We have not tested this pump in the dove.

## Why a dove?

The first bird had a capacitive pad. Hold a hand nearby for half a second and the pump would run. At the sink, a film of water changed what the pad sensed. The software had to decide whether a change meant a hand, a wet surface or a drifting baseline.

We moved the trigger away from the wet surface. Put your palm under the beak and say **“Caca Colombe”** (roughly *kah-kah koh-lomb* in French). The name is a little bathroom joke. The engineering question is more serious. Can a tiny board hear the right syllables over running water without dispensing soap every time someone talks?

The detector only knows one phrase. It needs no Wi-Fi, cloud account or transcription service. In the two normal builds, audio stays in working memory and serial diagnostics report levels, scores and events. The optional collection build can send audio to the host.

| [CoreZero S3](https://raspiaudio.com/product/corezero-s3/) | [MIC+](https://raspiaudio.com/product/mic/) |
|:---:|:---:|
| [![CoreZero S3 controller](assets/core.webp)](https://raspiaudio.com/product/corezero-s3/) | [![RaspiAudio MIC+ sound board](assets/mic.png)](https://raspiaudio.com/product/mic/) |
| Runs the quantized network, schedules feedback and times each dose. | Captures speech over I²S. Its speakers, button and LED let you test the build before adding plumbing. |

> **Start with the pump disconnected.** The starter source build defaults to motor output disabled. Its included model is a small, reproducible teaching example. The separate V8 dispenser download enables the pump. It still needs a physical test.

## First beep in four steps

1. **Stack the boards.** Disconnect power, align pin 1 on both 40-pin connectors and check both rows. Fit the MIC+ microphone and enable its speakers. Leave the motor supply disconnected.
2. **Prepare the host.** Use an [ESP-IDF 5.5.3 environment](https://docs.espressif.com/projects/esp-idf/en/v5.5.3/esp32s3/get-started/index.html), Git and a USB-C data cable. This build targets the 16 MB flash / 8 MB octal PSRAM CoreZero S3. Back up existing firmware before flashing.
3. **Build and flash.** In an ESP-IDF terminal, replace `COM73` with your serial port, such as `/dev/ttyACM0`. The first build downloads dependencies. Flashing replaces the bootloader, partition table and application.

   ```sh
   git clone https://github.com/RASPIAUDIO/voice-activated-dove.git
   cd voice-activated-dove/firmware
   idf.py set-target esp32s3
   idf.py build
   idf.py -p COM73 flash monitor
   ```

4. **Listen and look.** Wait for `READY offline` and `pump=0`. Hold the MIC+ button for one second to check the beep and flashes. This button bypasses recognition and never requests a dose. Wait three seconds, then say the phrase from 30–50 cm away. Try a naturally connected, one-second utterance. A recognition prints `DETECTED wake phrase`, followed by `DRY RUN 250 ms` if a dose is available. Exit the monitor with Ctrl+].

If the button works but speech does not, check `nonzero24` and the left/right peaks while speaking. The starter model learned synthetic voices and may miss yours. [Play a known example and add your recordings](training/README.md) before adjusting the threshold.

## How a sound becomes a dose

![Microphone features of a synthesized Caca Colombe clip, plotted over time](assets/features.png)

The microphone delivers 16,000 samples a second per slot. The controller picks the stronger channel, removes DC and limits gain. Every 10 ms it computes 40 features from the latest 30 ms of sound. Three feature frames feed one inference. Five recent scores and a separate sound-level check decide whether to beep. A second timer prevents the motor from running twice in quick succession.

### Four positions on the actual stack

![Photo with the USB-C cable facing you, showing GPIO1 at pin 11, GPIO2 at pin 13, ground at pin 6 and conditional 5 V at pin 4](assets/header.png)

For the starter, use **11 → AIN1**, **13 → AIN2** and **6 → GND** on the example carrier. Keep pin 4 disconnected unless you have checked the pump and the entire 5 V supply path. Follow the [motor supply options](docs/wiring.md#4-choose-one-motor-supply) before powering anything.

**Moving from the Muse Proto?** The old motor input on GPIO15 now carries microphone data. Use the [new pin table and dry-test procedure](docs/wiring.md) before connecting the driver. Verify the markings on your own module. The carrier is an example and is absent from both photos.

## Make the bird yours

- **Change the phrase.** The [training lab](training/README.md) takes a text prompt or your own WAV files through microWakeWord training, streaming conversion, scoring and installation.
- **Test it like an appliance.** The [case study](docs/experiments.md) separates laptop scores from speaker-to-microphone tests. Record your own trials with the [bench sheet](docs/bench.csv).
- **Read the code.** [Audio and decision logic](firmware/main/main.c) · [Streaming inference](firmware/main/wake.cpp) · [Dose timer](firmware/main/pump.c) · [Tuning constants](firmware/main/settings.h).

The bird illustration is a concept drawing. Reuse an existing dove-shaped dispenser or adapt another two-wire DC pump. This project covers the electronics and software. It does not include enclosure CAD or a waterproofing rating.

[Sources and credits](docs/credits.md)
