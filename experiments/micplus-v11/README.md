# Colombe V11 · Reducing accidental soap doses

[**Download and flash V11**](../../firmware/prebuilt/V11/README.md) · [Quantized model](wake.tflite) · [Research terms and credits](../micplus-v8/NOTICE.md)

When the bird hears “Caca Colombe”, the cost of a false alarm is a dose of soap. We kept the V8 threshold and trained the detector to reject sounds that had fooled the real microphone. V11 gives those sounds lower scores, at the cost of missing more requests in the larger speech tests. **All results below are PC replays.** A reduction in daily false alarms still needs a live trial.

## The same 22 recordings, four models

Only these 22 recordings were held out of training and selection for both V10 variants and V11. The MIC+ originally recorded two detections and 20 rejected candidates in this subset. For each clip we take the highest five-score mean at three inference alignments. This measures the model before the board checks acoustic activity, startup or cooldown. An original rejection can therefore cross the threshold in replay.

| Measure | V8 | V10 | V10 strict | V11 |
|---|---:|---:|---:|---:|
| Clips reaching 252 out of 22 | 4 | 0 | 0 | 0 |
| Clips reaching 220 out of 22 | 22 | 8 | 1 | **0** |
| Highest score out of 256 | 253.0 | 248.0 | 237.8 | **198.8** |
| Commands recognized, dry speech, 223 | 187 | **190** | 183 | 176 |
| False positives, dry speech, 798 | 2 | 4 | 2 | 2 |
| Commands recognized, room and tap noise, 384 | 194 | **199** | 188 | 185 |
| False positives, room and tap noise, 384 | 3 | 3 | 3 | 3 |
| False positives, French readings, 676 | 1 | 1 | 1 | 1 |
| False positives, 1 h 57 min simulated speech and water | 2 | 2 | 2 | 2 |
| MIC+ replay, quiet and running tap | 4/4 and 1/2 | 4/4 and 1/2 | 4/4 and 1/2 | 4/4 and 1/2 |

[Per-clip scores](comparison-22.csv) include two methods. The main columns use the firmware integer conversion, 602–604 warm-up blocks and the last 100 scores. The alternate columns reproduce the original V10 comparison with the rounded 256/26 conversion, 600–602 warm-up blocks and the default TFLite interpreter. That gives **22, 6, 2 and 0** clips at 220, and peaks of **253.4, 248.2, 241.4 and 205.8**, respectively. Both methods agree at 252. V10 is `da-e1-a8` and V10 strict is `da-e2-a10`. The two comparison models are identified by their hashes in [models.csv](models.csv).

The dry speech and reading tests use the score alone. The room mixes use the adaptive activity check. The MIC+ sessions use closed-loop replay at the recorded alignment, with the detector managing its own silence and eight-second lockout. These are synthesized voices played through a loudspeaker and captured by the board. There were only six target requests.

## How we used the real board

1. **Verify the captures.** The [two V8 sessions at 4778f6c](https://github.com/RASPIAUDIO/voice-activated-dove/tree/4778f6c49aec788fb91c6b2479a0b3f3ca4634e7/docs/mic-plus-v8) contain 136 unique 3-second WAVs, 20 accepted and 116 rejected. We checked WAV hashes, PCM checksums, sample counts and each 100-score trace against its saved five-score sum. The ring had already overwritten events 76–86. The surviving clips cannot establish a daily rate.
2. **Separate by recording before augmentation.** No manual labels were supplied. Two automatic transcription passes suggested 130 likely negatives. We excluded numbers 99, 118, 125, 200, 207 and 209 as ambiguous. The [manifest](field-labels.csv) records provisional labels, split, peak index and hash. A real request mistakenly labeled negative could teach the model to ignore it.
3. **Train on 80 clips.** We used 87–169 excluding uncertain clips, including seven prior triggers. For each clip, center windows on the peak of the rolling score. Vary speed, gain and room noise. The original and 47 variants yielded 15,280 feature windows. Six of each batch of 128 came from this set. Historical positives, confusable phrases, speech and water examples supplied the rest.
4. **Select on 20 different clips.** Starting directly from V8, we ran four epochs of 120 batches on an RTX 4090. We exported 12 streaming INT8 candidates. The [validation results](results/val11.json) led to `v11-e3-a10`, the full fourth-epoch weights. The gate remains 26 active frames in 110, with a five-score threshold of 252/256.
5. **Test on 30 reserved clips.** All eight records from December 23 plus 22 recent clips from December 24. V8 reached 252 on 12 of 30, V11 on zero. V10 trained on the earlier eight, so the four-model table excludes them. The [warm-up sensitivity check](robustness.csv) varies the alignment and length of the initial repeated audio. Those repeats are not independent samples.

The same two false alerts persist in the continuous simulation. V11 still scores above threshold on uncertain clip 209, originally rejected. Listen to ambiguous clips before using them as training examples. For the next trial, log requests and unintended detections over 48–72 hours, then test 20 intentional requests each in quiet and with the tap running. Capture logs alone can undercount events.

## Reproduce the experiment

From the repository root in a full Git clone, use Linux or WSL with Python 3.12, TensorFlow 2.19.1, NumPy 2.0.2 and pymicro-features 2.0.2.

~~~sh
git worktree add --detach ../dove-field 4778f6c49aec788fb91c6b2479a0b3f3ca4634e7
cd experiments/micplus-v11
python verify_field.py ../../../dove-field
~~~

Compare the generated `replayed.csv` with `robustness.csv`. The replay needs only the public models and archived WAVs. The full [test results](results/) include the additional 360 synthetic mixtures of four MIC+ requests over 30 backgrounds at three levels.

For training, prepare a separate copy of the [V8 training environment and caches](../micplus-v8/RUN.md). Copy `field11.py`, `train11.py`, `select11.py` and `field-labels.csv` into its `v6` directory. Put the capture checkout at `v6/field` or symlink it there. Keep the original V8 weights, feature archives, `make6.py` and `eval6.py` in place. Run from `v6` with the V8 environment variables set.

~~~bash
python field11.py
python train11.py
python select11.py val v8.tflite v11-e{0,1,2,3}-a{5,8,10}.tflite
~~~

The published [weights](v11.weights.h5) match the selected quantized candidate. GPU and converter versions can affect training results. Training uses the historical rounded features. The field replay uses integer conversion.

## Rebuild the dispenser

In a **separate clean checkout** of this revision, apply [firmware.patch](firmware.patch) to the default firmware. It adds the capture partition and driver from [5222dbf](https://github.com/RASPIAUDIO/voice-activated-dove/commit/5222dbf9e9d1a1ddcbd90d5e4909838e13b9f387), holds GPIO1 low in TEST, and changes the model check and boot log to V11. The legacy CMake switch selects the one-wire adaptive path. The default firmware outside the patch stays unchanged.

~~~sh
git apply experiments/micplus-v11/firmware.patch
cp experiments/micplus-v11/wake.tflite firmware/main/wake.tflite
cd firmware
python prepare_reply.py
idf.py -B build-test -DIDF_TARGET=esp32s3 -DPROJECT_VER=colombe-v11-test -DDOVE_V8_DISPENSER=ON -DDOVE_ENABLE_PUMP=OFF -DDOVE_CAPTURE=OFF -DDOVE_CAPTURE_NEAR=OFF build
idf.py -B build-service -DIDF_TARGET=esp32s3 -DPROJECT_VER=colombe-v11-capture -DDOVE_V8_DISPENSER=ON -DDOVE_ENABLE_PUMP=ON -DDOVE_CAPTURE=ON -DDOVE_CAPTURE_NEAR=ON build
cd build-service
python -m esptool --chip esp32s3 merge_bin -o service-merged-0x0.bin @flash_args
~~~

Use ESP-IDF 5.5.3 with the Python dependencies for the reply generator. Repeat the merge from `build-test` with a distinct output name to produce the dry image. Use only for non-commercial evaluation under the [V8 notices](../micplus-v8/NOTICE.md).
