# Sources and credits

[Project](../README.md) · [Experiments](experiments.md)

## Hardware

- Original front and overhead photographs of the assembled CoreZero S3 and MIC+ V3.01 supplied for this project. The introductory illustration is AI-assisted. The pin locations in the wiring guide use the overhead photograph, the [printed rear pin legend](https://raspiaudio.com/wp-content/uploads/2026/09/corezero-s3-rear-photo-transparent-scaled.webp) and the official pin map.
- [MIC+ installation guide](https://forum.raspiaudio.com/t/mic-installation-guide/17) and [CoreZero power path](https://github.com/RASPIAUDIO/ZeroCore-S3/blob/main/docs/block-diagram.md).

- RaspiAudio [CoreZero S3](https://raspiaudio.com/product/corezero-s3/), [40-pin reference](https://github.com/RASPIAUDIO/ZeroCore-S3/blob/main/docs/pinout.md) and [MIC+](https://raspiaudio.com/product/mic/). The product photographs come from the respective RaspiAudio pages. [Controller original](https://raspiaudio.com/wp-content/uploads/2026/09/corezero-s3-main-top-bright-straight.webp) and [MIC+ original](https://raspiaudio.com/wp-content/uploads/2018/08/1747752604487_nobg.png). Product images and names belong to their respective owners.
- The migration follows the earlier Muse Proto capacitive bird sketch. Its pin assignments and dose timing informed this design. The driver carrier is a new example selected for this tutorial.
- [Pololu DRV8833 carrier #2130](https://www.pololu.com/product/2130) and [Texas Instruments DRV8833 data sheet](https://www.ti.com/lit/ds/symlink/drv8833.pdf).

## Software and data

- [microWakeWord by Kevin Ahrendt and contributors](https://github.com/kahrendt/microWakeWord/tree/4665173cd35f1cff9a61e06fc427f124766c488e), [Apache 2.0](https://github.com/kahrendt/microWakeWord/blob/4665173cd35f1cff9a61e06fc427f124766c488e/LICENSE), provides MixedNet and streaming conversion. The training scripts import a separate checkout.
- [eSpeak NG](https://github.com/espeak-ng/espeak-ng) generates the public starter corpus locally. The repository includes the trained starter classifier. No synthesizer, voice database or training WAV archive is bundled.
- [ESP-IDF](https://github.com/espressif/esp-idf/tree/v5.5.3), [ESP-NN](https://github.com/espressif/esp-nn), [ESP TensorFlow Lite Micro](https://github.com/espressif/esp-tflite-micro) and [ESP Micro Speech Features](https://github.com/kahrendt/ESPMicroSpeechFeatures) run the embedded pipeline. The firmware dependency lock lists the selected component versions.
- The **separate V5 experiment** used French synthetic speech including Piper and XTTS, plus [FLEURS](https://huggingface.co/datasets/google/fleurs) by Alexis Conneau et al. (2022), revision `70bb2e84b976b7e960aa89f1c648e09c59f894dd`, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The experiment normalized and filtered French speech, selected windows, computed features and mixed speech with synthetic examples. The starter build excludes the research weights. The [V5–V8 research release](micplus-v8.md) separately provides the models, augmented audio and training features for non-commercial evaluation. See the [XTTS model terms](https://huggingface.co/coqui/XTTS-v2/blob/main/LICENSE.txt) before planning reuse.

The [original playback recording](../assets/cacabribri.wav) comes from the earlier capacitive dispenser. It is the spoken response after detection. It is separate from the training audio.

Check the terms of any voices, recordings or datasets you add. Obtain the speakers' permission. Keep personal samples outside source control.
