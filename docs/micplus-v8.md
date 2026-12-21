# V8 · Can the dove hear a command over running water?

Start with the [interactive listening lab](https://raspiaudio.github.io/voice-activated-dove/) to hear both voices and see the score traces. Follow the [recording walkthrough](record-and-train.md) to collect your own examples.

[Project](../README.md) · [Download V8 firmware](https://github.com/RASPIAUDIO/voice-activated-dove/releases/download/v8-micplus/CoreZero-S3-MICplus-V8-collection.zip) · [All release files](https://github.com/RASPIAUDIO/voice-activated-dove/releases/tag/v8-micplus) · [Recordings](mic-plus-essais.md) · [Scores](../experiments/micplus-v8/results.csv)

**This is a non-commercial research build for microphone tests.** The pump, spoken response and feedback button stay off. A host can request microphone audio and scores over USB. Use it with consent and the motor disconnected. This experiment uses 248/256 and the adaptive gate. The separate [V8 dispenser](v8-dispenser.md) uses 252/256 with the adaptive gate and enables the motor and spoken reply.

## What changed?

The microphone captured two different failures in a [19.2-second recording](mic-plus-essais/04-rejeu-robinet-avant/audio.wav). Denise reached 255/256 with just one active frame, short of the required 26. The adaptive gate recovers that command in simulation. Henri reached 44/256 on the V5 board. Using the same timing on PC, V5 reached 42 and V8 reached 221.4. Shifting inference by 10 ms or 20 ms gave V8 scores of 252.2 and 238.6. Only one of the three alignments passed.

| Adaptive gate at 248/256 | Commands detected out of 384 | False triggers out of 384 | False triggers in 1 h 57 min of speech with water |
|---|---:|---:|---:|
| V5 | 134 | 0 | 1 |
| V6 | 182 | 2 | 5 |
| V7 | 217 | 6 | 36 |
| V8 | 210 | 6 | 3 |

V8 detects more commands in noise than V5. Its false triggers are still a concern. **Keep the pump disabled for these trials.** The continuous test loops four seconds of tap noise under 676 French readings. The results cannot predict false alarms per day. Denise and Henri are synthetic voices replayed into a real MIC+. The new models were tested on PC. A new V8 test on the physical board is pending.

## Run the short comparison

1. Download the [V5 and V8 collection builds](https://github.com/RASPIAUDIO/voice-activated-dove/releases/download/v8-micplus/CoreZero-S3-MICplus-V5-V8-comparison.zip). Back up the current board first. Each folder contains a complete set for the 16 MB CoreZero S3. Keep the files from each folder together.
2. In an ESP-IDF 5.5.3 terminal in the extracted build folder, close any serial monitor and run the following command after replacing PORT with the actual USB port.

   ~~~sh
   python -m esptool --chip esp32s3 --port PORT write_flash @flash_args
   ~~~

3. From the root of **this version** of the repository on Windows, set the same playback volume, speaker position and tap flow for both runs. Use the actual port. The short test reuses the four existing WAVs.

   ~~~powershell
   python -m pip install numpy pyserial
   python tools/replay_mic.py --port PORT --short-from docs/mic-plus-essais/03-rejeu-calme/rejeu.json
   ~~~

4. Check the identity in each new `captures/*/rejeu.json`. The updated tool recognizes V5 `2b036da1` and V8 `9caacc5f`. It rejects unexpected profiles and changes during a run. Verify there are four trials, no missing frames, no CRC errors and no skipped trials. Compare detections, background hits, peak scores and activity at the peak. The test should remain silent on the board.

## Build the collection firmware from source

Use a fresh build directory. The one-wire profile requires the generated header even when collection suppresses playback. The V8 model is already in [experiments/micplus-v8](../experiments/micplus-v8). From the repository root in an ESP-IDF PowerShell terminal run the following.

~~~powershell
$model = (Resolve-Path experiments/micplus-v8/wake.tflite).Path.Replace('\','/')
Set-Location firmware
python -m pip install numpy scipy
python prepare_reply.py
idf.py -B build-mic-v8 -D IDF_TARGET=esp32s3 -D CMAKE_C_FLAGS=-DDOVE_ONE_WIRE=1 -D CMAKE_CXX_FLAGS=-DDOVE_ONE_WIRE=1 -D "DOVE_MODEL_PATH=$model" -D DOVE_COLLECTION=ON -D DOVE_ENABLE_PUMP=OFF build
~~~

The supplied binaries were built from [de1a23a](https://github.com/RASPIAUDIO/voice-activated-dove/commit/de1a23a46e31290ffe44ce5ddfe4a0fc2db3cc5c) with the model and settings in each download. The release source isolates the adaptive gate and threshold change to collection mode. The V8 model SHA-256 is `9caacc5f7b4235c717e87b3fd7ae6114e12a37bab4da44d986e54881d623e290`.

## Repeat the simulations or train again

Download **MICplus-simulations.zip** and **MICplus-training.zip** from the [release](https://github.com/RASPIAUDIO/voice-activated-dove/releases/tag/v8-micplus). Extract both into the same empty directory and follow [RUN.md](../experiments/micplus-v8/RUN.md). The optional FLAC archive contains 12,288 training clips, 512 validation clips and 768 test clips. Each is three seconds of mono 16 kHz audio. The file suffix is 1 for the target phrase and 0 for a negative. The index lists the seed, source and background.

The pipeline mixes synthetic voices with the actual MIC+ background recordings, estimates five transfer filters from quiet playbacks, and adds variants of five microphone captures. V8 also uses hard negatives mined from the FLEURS training split mixed with background noise. The four tap-test stimuli and their exact quiet counterparts were held out. The same room and voices recur, so an independent recording session is still needed.

The archives include the prepared features and model weights needed to run the training scripts. Regenerating the original synthetic sources would require the original TTS installations and voice libraries. See the [research notices](../experiments/micplus-v8/NOTICE.md) before reuse, including the non-commercial XTTS terms.
