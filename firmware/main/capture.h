#pragma once

#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"

// Each trigger keeps the last three seconds heard by the microphone, after gain.
#define CAPTURE_SAMPLE_RATE 16000
#define CAPTURE_BLOCK 160
#define CAPTURE_SAMPLES 48000
#define CAPTURE_SCORES 100
#define CAPTURE_SLOT_BYTES 0x18000

#define CAPTURE_DETECTED 1
#define CAPTURE_REJECTED 2
#define CAPTURE_FLAG_NOISY 1

// Stored after the audio in each slot and written last. Little-endian.
// tools/dump_captures.py reads it as "<8s6IH6Bf100s2I".
typedef struct {
    char magic[8];
    uint32_t sequence;
    uint32_t boot_id;
    uint32_t uptime_s;
    uint32_t model_tag;
    uint32_t sample_rate;
    uint32_t samples;
    uint16_t score_sum;
    uint8_t window;
    uint8_t cutoff;
    uint8_t activity;
    uint8_t min_active;
    uint8_t kind;
    uint8_t flags;
    float noise;
    uint8_t scores[CAPTURE_SCORES];
    uint32_t audio_crc;
    uint32_t crc;
} capture_header_t;

esp_err_t capture_init(void);
// Call once per 10 ms block with unmuted PCM. Pass a negative score when no inference ran.
void capture_feed(const int16_t *samples, int score);
// Returns false when the previous capture is still being written.
bool capture_trigger(int kind, int score_sum, int activity, float noise, bool noisy_background);
