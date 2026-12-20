# What the dove actually heard

[Project](../README.md) · [Training recipe](../training/README.md) · [Test record](bench.csv) · [V8 microphone experiment](micplus-v8.md)

Two models answer different questions. **Starter** is the model you can build here. **V5** is the earlier research prototype tested with the physical MIC+. The board in the new assembly photos is marked V3.01. The old serial banner used “MIC+ V2” as a fixed label and did not detect the hardware revision. They share a streaming architecture. The weights and training sets differ.

## Starter · Can I reproduce the whole pipeline?

We generated 1,710 French clips with eSpeak NG 1.51 on Ubuntu, trained a 39,377-parameter MixedNet from scratch for 16 epochs, then exported a 72,096-byte TFLite file. The 8,424 training windows include 2,808 positives. We selected the checkpoint with the lowest validation loss. The test replays each clip through a fresh streaming interpreter with leading and trailing silence. A five-score mean of at least 244/256 counts as a hit. It does not simulate the board's RMS gate, loudspeaker or room.

| Held-out synthetic variant | Target detections | False triggers |
|---|---:|---:|
| f3 | 18 / 18 | 0 / 72 |
| m3 | 18 / 18 | 0 / 72 |
| m8 | 0 / 18 | 0 / 72 |
| whisper | 7 / 18 | 0 / 72 |
| **Total** | **43 / 72** | **0 / 288** |

The most useful result is the third row. A model can handle two voices perfectly and completely miss another. In an earlier pilot we tried just m8 and whisper and got 0/36. We expanded the voice set after seeing that result. These are development checks on held-out variants, not an independent estimate of generalization. A fresh human test is essential.

The starter file SHA-256 is `23ffd60e636baa2d2ea8e07fce0686ecd32e8b4627ee710e7f4a5a3665580f18`. Both ESP-IDF motor settings were compiled. Run `sh tests/pump.sh` from the repository root on Linux with a C compiler to exercise the dose timer, cooldown and timer error path using simulated GPIO. A simulated test cannot verify the pump, pin voltage or actual dose.

## V5 · What changed with a real microphone?

The earlier Muse Proto used a 500 ms capacitive hold. The first voice firmware, V2, used a mean of four scores at 220/256. After a report of repeated false alarms, the connected board logged three detections in 65 seconds at 221, 230 and 223. The log did not label what was said. The experience prompted two changes.

- **Training.** The larger V5 experiment on an RTX 4090 started from V4 weights. It added 25,544 French speech windows, including confusing examples selected by the old model, and 15,965 mixtures with competing voices. The resulting 124,479 training windows included 34,701 positives and 89,778 negatives. V5 combined the starting weights with the averaged weights from epoch eight, selected on validation. The separate [FLEURS](https://huggingface.co/datasets/google/fleurs) test split stayed out of this process.
- **Decision logic.** The stricter firmware required a mean of at least 244/256 over five outputs, spaced 30 ms apart. At least 18 of the last 110 ten-millisecond blocks had to exceed or meet the larger of 12 pre-gain RMS units and three times the estimated background level. They need not be consecutive. For 1.6 s after a hit, the model receives silence to suppress acoustic feedback. The public example reuses these settings. A score of 244 is an operating threshold, not a calibrated probability of correct recognition.

On a PC at the **earlier 220/256 setting**, V5 recognized 125/240 synthetic targets mixed with another voice, compared with 83/240 for V4. The same 80 targets were reused at three relative levels. Both models triggered seven times in 30 minutes of simulated negative audio. Improving recall under competing speech did not solve false alarms.

### Five acoustic trials on V5 with the stricter settings

The MIC+ speakers played the files into the air. The microphone picked them up. The test did not feed PCM directly into the model.

| Playback in order | Observed response |
|---|---|
| Coucou colombe | Quiet |
| Caca Colombe, fast | Beep and LED sequence at 252/256 |
| Coca-Cola | Quiet |
| Caca Colombe, second voice | Beep and LED sequence at 244/256 |
| Caca Colombe, third voice | Beep and LED sequence at 248/256 |

The microphone signal contained the 880 Hz feedback tone and GPIO readback matched the six LED transitions each time. The final V5 build reported zero detections about 88 seconds after boot. This short observation cannot establish an hourly false-trigger rate. Neither the public starter model nor the pump was tested in those five trials. No human-voice accuracy result is available.

## Your acceptance test

Keep the pump disconnected. Use [bench.csv](bench.csv) for each condition. Identify the model and settings in every row.

1. With the tap off, try ten normal utterances each at 30 cm, 50 cm and one metre. Leave three seconds between attempts. Repeat with water running. Add other speakers and record misses separately.
2. Play close phrases, music and speech without the target. Run a longer background session, including pump sounds if available. Count **DETECTED** lines, including any hits suppressed by the motor cooldown. Divide by observed hours for a session-specific false-trigger rate.
3. Look at `peak L/R` and `nonzero24` first. Zero on both slots suggests a connection or microphone problem. A quiet left channel alone is expected on our right-slot microphone. Repeated clipping calls for a lower level. `max` is the strongest mean score that second. `activeMax` is the highest count of active blocks. Their peaks can occur at different times.
4. For misses, compare activity with 18 and score with 244. A high score with too little activity suggests microphone level or placement. Frequent high scores on other words call for better negatives. `REJECTED` reports some near misses after scores fall, not every unrecognized word. Change one setting at a time in [settings.h](../firmware/main/settings.h), then retest against new examples.
5. For each run, report hits/attempts, false triggers/observed hours and actual doses separately. A beep during cooldown can occur without a dose. Decide what is acceptable for your application before moving to [driver testing](wiring.md).
