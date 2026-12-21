# How to teach a soap dispenser to listen

[The voice-activated dove](../README.md) · [Download the listening lab](https://github.com/RASPIAUDIO/voice-activated-dove/raw/refs/heads/main/docs/mic-training-lab.zip) · [Recording checklist](#3-record-your-own-examples) · [Training commands](#5-train-on-a-computer)

Wet hands made the dove's touch sensor unreliable. We wanted the bird to dispense soap when someone said **“Caca Colombe”** and to stay quiet when someone said **“Coucou Colombe”**. Both sound plausible beside a running tap. How do you teach a tiny board the difference?

**Start with your ears.** The first two sections use recordings from our actual RaspiAudio CoreZero S3 and MIC+. You can follow along without buying anything or installing software. For an offline version with audio players and three noise mixes, unzip the [listening lab](https://github.com/RASPIAUDIO/voice-activated-dove/raw/refs/heads/main/docs/mic-training-lab.zip) and open the HTML file.

The board learns to answer one question, **“Did someone say my wake phrase?”** We teach it by giving a computer lots of examples with the answers attached. The computer saves what it learned in a small file called a *model*. Once that file is on the board, the dove can listen on its own without Wi-Fi.

## 1. Hear what the board heard

Choose one row and listen from left to right. Start at a low volume. The original playback file can be much louder than the microphone recording.

| Voice | What we played | What the MIC+ recorded in a quiet room | What the MIC+ recorded with water running |
|---|---|---|---|
| Denise | [Original phrase](mic-plus-essais/03-rejeu-calme/stimuli/01.wav) | [Quiet room](mic-plus-essais/03-rejeu-calme/mic/01.wav) | [Tap open](mic-plus-essais/04-rejeu-robinet-avant/mic/02.wav) |
| Henri | [Original phrase](mic-plus-essais/03-rejeu-calme/stimuli/04.wav) | [Quiet room](mic-plus-essais/03-rejeu-calme/mic/04.wav) | [Tap open](mic-plus-essais/04-rejeu-robinet-avant/mic/04.wav) |

Denise and Henri are **synthetic voices**. We played each file through a loudspeaker, then captured it through the real microphone. Reusing the exact utterance lets us change the room conditions while keeping pronunciation constant. A person speaking naturally is a separate test.

Now listen to [“Coucou Colombe”](mic-plus-essais/04-rejeu-robinet-avant/mic/01.wav). Would you want soap? That decision supplies the **label**. The full command gets a **yes**. A similar phrase, an incomplete command or plain running water gets a **no**. The label describes what *should* happen, even when the board got it wrong.

## 2. Read a missed command

Our board running the V5 model recognized all four commands in the quiet session. With the tap open, it missed both commands. We counted detections with the motor disabled. The [recorded scores](mic-plus-essais/04-rejeu-robinet-avant/scores.csv) explain why.

![Two real MIC+ trials with running water. Denise scored 255 with one active frame. Henri scored 44 with one active frame. The minimums were 248 and 26.](../assets/mic-decisions.svg)

The detector asks two questions while it is ready to listen.

1. **Did that sound like the phrase?** Every 30 milliseconds the model produces a score. On this board, the average of five scores had to reach 248 on a scale of 256. Treat it as a similarity score. A score of 248 does not mean 97% accuracy.
2. **Did the sound stand out from the background long enough?** The board looks back over 110 short blocks of sound, or 1.1 seconds. At least 26 must rise above a loudness threshold. This check is called the *activity gate*.

Denise reached **255**, yet only **one** block counted as active at the peak. We adjusted how the board estimates activity in loud rooms. Henri peaked at **44**. Changing the activity check alone could never get that score to 248. We needed better examples of speech mixed with water.

**Try reading the log.** In the [19.2-second WAV](mic-plus-essais/04-rejeu-robinet-avant/audio.wav), find 5.08 seconds. In the CSV, find sequence `251755`. Its sample number is `81280`. Divide by 16,000 samples per second to get 5.08. The average score is 248.6, activity is 1 and `detected` is 0. A raw score of `-1` on other rows means no new score was computed on that block.

## 3. Record your own examples

![The CoreZero S3 under the MIC+ with the dark blue microphone at the front.](../assets/microphone.png)

Put the microphone where it will be used. Keep its opening clear and the electronics dry. Use the same enclosure, direction and distance you expect at the sink. Ask everyone nearby for permission. A recording can contain private conversation.

### Get the right firmware

**Disconnect the motor before flashing.** Use the [V8 microphone collection build · pump OFF](https://github.com/RASPIAUDIO/voice-activated-dove/releases/download/v8-micplus/CoreZero-S3-MICplus-V8-collection.zip). Follow [steps 1 and 2 of the setup guide](micplus-v8.md#run-the-short-comparison) using the folder containing `flash_args`. The dispenser build drives the pump and cannot stream training audio.

The MIC+ sends sound to the ESP32-S3. The board chooses the microphone channel, adjusts gain and sends 10 ms blocks over USB when requested. The computer saves one 16 kHz, 16-bit mono track, plus scores synchronized with it. **Your laptop microphone is never used.** The startup beep is normal. The spoken reply stays off during capture.

### Make two short recordings

Download or clone this repository. Open Windows PowerShell in its top folder. Install Python 3 with Tkinter, connect a USB data cable and close other serial monitors. Use the port listed for your board in place of `COM15`.

~~~powershell
python -m pip install pyserial numpy
python -m serial.tools.list_ports
python tools/collect_mic.py --port COM15 --output captures/train
~~~

The recorder has French controls. Here is a first session you can run without editing any code.

| Control | What to do |
|---|---|
| **Note** | Write something you can reproduce, such as “speaker A, 50 cm, facing sink, tap off”. Avoid personal names. |
| **Nombre de phrases** | Set the number of attempts to 5 for a rehearsal. |
| **Séance guidée** | Wait for the countdown. At **Dis « Caca Colombe »**, say the full phrase once. Rest during **Pause**. Let the session finish. |
| **Durée ambiante (s)** | Set 20 seconds. Change the note to describe the noise. |
| **Bruit ambiant** | Run the tap without saying the command. Repeat with the tap off. Make a separate session for ordinary talk and near misses. |
| **Arrêter** | Stop early if something goes wrong. Check the recording before using it. |

**Teaching a different phrase?** Say your chosen phrase at each guided cue, even though the prompt still says “Caca Colombe”. Write the new phrase in the note. The current model will keep scoring the old command, but guided clips are saved on a timer even if it never detects you.

If you prefer the terminal, these two commands do the same rehearsal without opening the French interface. Wait for the first session to finish before starting the second. Keep the command out of the background recording.

~~~powershell
python tools/collect_mic.py --port COM15 --output captures/train --mode guided --trials 5 --note "A, 50 cm, quiet"
python tools/collect_mic.py --port COM15 --output captures/train --mode ambient --seconds 20 --note "tap open"
~~~

### What gets saved?

Each press of a recording button creates a timestamped folder under the output directory. In a guided take, the first prompt appears after three seconds. The recorder keeps **0.30 seconds before the cue and 2.20 seconds from the cue onward**. The next cue comes six seconds after the previous one.

| File | What to check |
|---|---|
| `audio.wav` | Listen to the continuous recording. Can you hear the same sounds you heard at the sink? |
| `phrase-001.wav` | One guided attempt. Listen for both the first and last syllables. |
| `declenchement-0001.wav` | An ambient trigger with up to 2 seconds before and 0.6 seconds after. A complete false alarm is a particularly useful **no**. |
| `scores.csv` | Compare the time, score, activity and actual decision. |
| `session.json` | Check the note, model ID, `status`, `lost_frames`, `crc_errors` and each clip's `complete` flag. Aim for a complete session with zero losses and errors. |

A quiet ambient session can have **zero triggers** and still be useful. Try [our tap recording](mic-plus-essais/02-robinet-ouvert/audio.wav) and its [session file](mic-plus-essais/02-robinet-ouvert/session.json). The [separate loudspeaker tests](mic-plus-essais.md) use `rejeu.json`. Those folders serve a different purpose and cannot be passed directly to the training-data converter.

**Nothing arrived?** If the port is missing, try a data-capable USB cable and list the ports again. If it is busy, close the serial monitor or the other recorder. If the port opens but no audio frames arrive, verify that you flashed the collection build. For missing frames or CRC errors, check the USB connection and repeat the take.

## 4. Turn recordings into examples

**Check the labels by ear first.** For a bad guided take, add `"accepted": false` to that clip's object in `session.json`, or leave out that session. If somebody says the real command during ambient recording, leave out the entire session and repeat it. The converter uses the continuous track as negative audio, even if you delete a trigger clip.

Keep a separate set of sessions for each question. Close and reopen the recorder with the corresponding `--output` folder. Record both **guided** and **ambient** sessions in each folder.

| Folder | Question | Example plan |
|---|---|---|
| `captures/train` | What should the model learn? | Start with 20–30 commands per speaker, at several distances. Add water, room sounds, conversation and confusing phrases. |
| `captures/val` | Which version should we keep? | Record a new session later. Use it to compare training rounds. |
| `captures/test` | Does the chosen version work on fresh audio? | Save a separate session, ideally with another speaker. Keep it out of training and tuning. |

Keep a whole session together. If the same take appears in training and testing with a little more noise, the model can look successful simply because it has heard that voice and timing before. Five attempts are enough to check the recorder. They tell you little about reliability.

For example, after finishing your training recordings, start the recorder again with `python tools/collect_mic.py --port COM15 --output captures/val`. Make both kinds of recordings. Repeat with `--output captures/test`. Each of the three folders should contain at least two timestamped subfolders.

### A recipe you can hear

Take one clear command. Add a recording of the tap. Make the water louder or quieter. All three mixtures still mean **yes**. This is *data augmentation*. At **+9 dB** the voice dominates. At **+3 dB** the water is easier to hear. At **−3 dB** the background is stronger. These numbers compare average signal levels.

The converter crops each guided clip to its loudest 1.4 seconds. It divides ambient recordings into 1.58-second negatives, skips gaps and uses complete ambient triggers as extra negatives. Only training phrases get extra mixtures at those three levels. A clear training phrase and usable background normally give you **one original plus three mixes**. Listen again after cropping. A loud splash can push a syllable out of the selected window.

## 5. Train on a computer

The computer learns the pattern. The CoreZero runs the small exported model. A CPU is enough for the starter exercise. We used an RTX 4090 for the larger V8 experiment.

**First, set up [the training environment](../training/README.md#2-make-a-clean-environment)** in Ubuntu or WSL2. Use the same repository you recorded into, or copy your three session folders into its `captures` directory. Run these commands in Bash from `training/`, with the virtual environment active and `PYTHONPATH` set.

~~~bash
python prepare_mic.py --train ../captures/train/*/ \
  --val ../captures/val/*/ --test ../captures/test/*/ --out clips-mic
~~~

Check the printed counts. Each group needs **both positive and negative files**. Open a few WAVs in `clips-mic/train/yes` and `clips-mic/train/no`. The file `clips-mic/mic-corpus.json` records where each example came from. Keep these files private.

~~~bash
python train.py --data clips-mic --out run-mic \
  --feature-cache clips-mic/frontend.npz --cutoff 248
~~~

Use fresh output names on a new run. The training script creates additional variations in timing, speed and noise. It turns short slices of sound into 40 numbers that describe the sound across frequency bands. The network compares its guesses with your labels, adjusts its internal weights and keeps the version that makes the smallest validation error.

![Forty sound features changing over time in a synthesized example. Brighter cells indicate stronger features.](../assets/features.png)

The file to keep is **`run-mic/wake.tflite`**. The last two result lines count how many test commands passed and how many negatives triggered. The `--cutoff 248` option changes this offline evaluation. The board has its own threshold, activity check and cooldown.

## 6. Put your model back on the board

Use the [starter installation steps](../training/README.md#6-put-your-model-on-the-corezero-s3) with `run-mic/wake.tflite` in place of `run/wake.tflite`. Keep the motor off. The starter beeps and uses 244/256. To compare scores at that same threshold, run the following in the training environment.

~~~bash
python train.py --data clips-mic --evaluate run-mic/wake.tflite --cutoff 244
~~~

For an exact 248/256 collection setup, follow the [collection build instructions](micplus-v8.md#build-the-collection-firmware-from-source) with your own `wake.tflite` path. Use `collect_mic.py` to record it. The automated `replay_mic.py` comparison accepts only the published V5 and V8 model IDs.

Try the same phrase with the tap off and on. Count correct responses, missed commands and false triggers separately. Include long periods when nobody is asking for soap. Always give the listening time, for example “two false triggers during four hours of kitchen noise”. Collect new mistakes for the next training round and keep a fresh final test.

## How we made V8

The exercise above trains a new model from your sessions. Our [larger V8 experiment](micplus-v8.md) started from V5 and used the same principles at a larger scale.

- We recorded the [washing machine](mic-plus-essais/01-machine-robinet-ferme/audio.wav) and [tap](mic-plus-essais/02-robinet-ouvert/audio.wav) separately. We used different time ranges for training, validation and testing. The room was shared, so the results still need testing elsewhere.
- We compared five quiet playbacks with what the MIC+ received. We used those differences to approximate how the speaker, room and microphone color a voice. We also remixed the five captures themselves. We kept the four tap-test phrases and their matching quiet files out of training.
- We generated **13,568 three-second clips**. Of these, 12,288 were for learning, 512 for validation and 768 for testing. We also used previous training material and difficult examples from French speech.
- On the same simulated noisy test at 248/256, V8 caught **210 of 384** commands, up from 134 for V5. It also triggered on six of 384 negatives, up from zero. In a separate 1 h 57 min speech-and-water simulation, it triggered three times and V5 triggered once. These numbers describe PC simulations. They cannot tell us how often the pump will start in a particular bathroom.

[Explore the recordings and results](micplus-v8.md) · [Download the research models and data](https://github.com/RASPIAUDIO/voice-activated-dove/releases/tag/v8-micplus) · [Read the non-commercial research terms](../experiments/micplus-v8/NOTICE.md)
