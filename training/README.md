# Train your own wake phrase

[Project](../README.md) · [Hardware](../docs/wiring.md) · [Experimental results](../docs/experiments.md)

**New to wake words?** [Listen to two real MIC+ trials in your browser](https://raspiaudio.github.io/voice-activated-dove/) and follow the [illustrated recording guide](../docs/record-and-train.md). It explains what to say, which clips to keep and how to train directly from your own sessions.

This lab starts with an empty folder and ends with a streaming model that fits the CoreZero firmware. You can run it on a CPU. We used an RTX 4090 for the larger V5 research project. The small public recipe below was tested on a CPU under Ubuntu in WSL2. Training is local after installation.

## 1. Pick something people will actually say

Choose three to five distinct syllables you can say comfortably in about a second. Say it quietly, quickly and while facing the sink. Write down likely mistakes. For **Caca Colombe**, the microphone will hear plenty of *ka* and *ko* sounds. Include “Coucou colombe”, “Coca-Cola”, “Caca” and “Colombe” as negatives. A model trained only against silence can learn to detect speech in general.

## 2. Make a clean environment

Use Ubuntu 24.04 or WSL2 with Python 3.12. Run the following in the repository's `training` folder. This recipe uses the upstream MixedNet model and streaming converter directly.

```bash
sudo apt install git python3-venv espeak-ng
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
git clone https://github.com/kahrendt/microWakeWord.git
git -C microWakeWord checkout 4665173cd35f1cff9a61e06fc427f124766c488e
export PYTHONPATH="$PWD/microWakeWord"
```

Activate the environment and export `PYTHONPATH` again in each new shell. For a compatible NVIDIA setup, follow the [TensorFlow installation guide](https://www.tensorflow.org/install/pip) and use the matching `tensorflow[and-cuda]==2.19.1` package. Check availability with `python -c "import tensorflow as tf; print(tf.config.list_physical_devices('GPU'))"`. An empty list means CPU training.

## 3. Generate the starter clips

```bash
python synthesize.py
```

The script calls eSpeak NG locally. It writes 1,710 mono WAV files with three speaking rates, pitch changes, 24 negative phrases and 19 voice variants. The groups are separated by variant. Listen to a few files and check pronunciation before training. Variants from the same synthesizer can still sound alike.

| Split | Voice variants | Positive clips | Negative clips | Purpose |
|---|---:|---:|---:|---|
| train | 13 | 234 | 936 | Fit the weights |
| val | 2 | 36 | 144 | Choose a checkpoint |
| test | 4 | 72 | 288 | Evaluate the exported file |

### Use a different phrase

Here is a separate English run. Replace the short example list with phrases people actually use in your kitchen. Keep the two classes distinct. Choose a new output directory each time.

```bash
printf '%s\n' 'soap' 'little bird' 'hello there' 'silly bird' 'wash your hands' 'yellow shirt' 'pretty bird' > kitchen.txt
python synthesize.py --voice en --phrase "Hello bird" --confusers kitchen.txt --out clips-bird
python train.py --data clips-bird --out run-bird
```

Use `run-bird/wake.tflite` in step 6 for this example. The trigger label lives in the training data. Changing a log string cannot change the sound a model recognizes.

### Bring in human voices

With permission, record several people at different distances in the real room. Start with 20–30 examples per speaker and more negatives than positives. Record ordinary speech, partial phrases, the tap, pump, fan and dishes. Include both clean and noisy takes. Collect examples of the sounds that caused unexpected beeps and add them to **training negatives**. Keep separate sessions for validation and final testing.

Use mono signed 16-bit PCM WAV files, 16 kHz, one phrase per file. Keep targets under 1.45 seconds plus a little silence. Cut long negative recordings into roughly 1.5-second clips. For example, convert a short recording with `ffmpeg -i take.wav -ac 1 -ar 16000 -c:a pcm_s16le ready.wav`. Check the result by ear.

```text
clips/
  train/yes/    train/no/
  val/yes/      val/no/
  test/yes/     test/no/
```

Place the WAV files directly in those six folders, using unique names. You can skip synthesis entirely with this layout. Put **all** takes of one person in one split before making variants. With only one person, separate recording days and describe the result as a personal model. The script checks exact PCM duplicates across groups. It cannot detect two recordings of the same speaker. Keep a separate, untouched test set after making changes based on any earlier test.

## 4. Train, select and export

For the French starter set, run the following from the same directory.

```bash
python train.py --data clips --out run --epochs 16 --copies 6
```

1. **Augment training only.** Each negative produces six views. Each positive produces twelve. The script varies speed, timing, level, noise and a short echo. The default corpus yields 8,424 windows.
2. **Compute features.** 30 ms windows advance every 10 ms. A 1.58 s waveform yields 156 frames of 40 values. The first 20 ms fill the analysis window. The network sees the same type of frontend features as the board.
3. **Fit MixedNet.** Each batch draws 32 positive and 64 negative windows with replacement. Binary cross-entropy on validation windows picks the weights. This validation metric is only a proxy for streaming performance.
4. **Export.** The converter carries state between calls and calibrates quantization with training windows. The firmware expects int8 input `[1, 3, 40]` and one uint8 score. The best Keras weights, streaming SavedModel and `wake.tflite` are written under `run/`.

![The 40 features over time for one synthesized target](../assets/features.png)

The plotted sample is `test/yes/f3-1-1.wav` with leading and trailing silence. Brighter cells indicate stronger frontend features. Each inference moves three columns forward.

## 5. Check the exported model

Training ends with a test of the actual TFLite file. Re-score the supplied model independently with the French corpus.

```bash
python train.py --data clips --evaluate ../firmware/main/wake.tflite
```

The evaluator starts a fresh interpreter per clip. It tests the five-score mean at 244/256 without the board's sound-level gate. The supplied model scored **43/72 targets and 0/288 false triggers** here. Results vary with voices, packages and training hardware. Inspect misses by voice and test long continuous audio before enabling an actuator. See [the full evaluation](../docs/experiments.md).

## 6. Put your model on the CoreZero S3

Copy the file while in `training`. Preserve the original outside the repository if you need to switch back.

```bash
cp run/wake.tflite ../firmware/main/wake.tflite
```

In an ESP-IDF 5.5.3 terminal in `firmware`, verify `PUMP_ENABLED 0` first. Use a fresh build directory to avoid an older embedded file. Replace the port name when needed.

```sh
idf.py -B build/new-model set-target esp32s3
idf.py -B build/new-model build
idf.py -B build/new-model -p COM73 flash monitor
```

Use a new build path for subsequent replacements or run `idf.py -B build/new-model fullclean` first. At boot look for 120 input bytes, input zero point −128, output zero point 0, and a one-byte output. If allocation fails, check model operations and the arena in [wake.cpp](../firmware/main/wake.cpp). An arbitrary TFLite classifier is unlikely to match this interface.

Play `clips/test/yes/f3-1-1.wav` from another speaker near the microphone, then a negative such as `clips/test/no/f3-0-0.wav`. Try your own voice. Review the [test plan](../docs/experiments.md) before attaching a pump.
