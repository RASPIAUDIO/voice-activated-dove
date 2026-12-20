#pragma once

#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"

#define COLLECTION_SAMPLE_RATE 16000
#define COLLECTION_SAMPLES 160

esp_err_t collection_init(void);
void collection_skip_frame(void);
void collection_publish(const int16_t *samples, int score, int score_sum, int activity,
                        bool listening, bool detected, bool noisy_background);
