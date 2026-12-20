#include "collection.h"

#include <stddef.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <string.h>
#include "driver/usb_serial_jtag.h"
#include "esp_log.h"
#include "esp_rom_crc.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "settings.h"

typedef struct {
    char magic[8];
    uint32_t sequence;
    int16_t score;
    uint16_t score_sum;
    uint8_t activity;
    uint8_t flags;
    uint8_t cutoff;
    uint8_t reserved;
    uint32_t model_tag;
    int16_t samples[COLLECTION_SAMPLES];
    uint32_t crc;
} collection_frame_t;

_Static_assert(offsetof(collection_frame_t, samples) == 24 && sizeof(collection_frame_t) == 348,
               "USB frame layout changed");
_Static_assert(!PUMP_ENABLED, "Collection must keep the pump disabled");

static QueueHandle_t frames;
static atomic_bool streaming;
static uint32_t sequence;

static int discard_log(const char *format, va_list args) {
    (void)format;
    (void)args;
    return 0;
}

static void usb_worker(void *arg) {
    (void)arg;
    int64_t deadline = 0;
    char command[16];
    size_t length = 0;
    bool overflow = false;
    for (;;) {
        uint8_t input[32];
        const int count = usb_serial_jtag_read_bytes(input, sizeof(input), 0);
        for (int i = 0; i < count; ++i) {
            if (input[i] != '\n') {
                if (length < sizeof(command) - 1) command[length++] = input[i];
                else overflow = true;
                continue;
            }
            command[length] = '\0';
            length = 0;
            if (overflow) {
                overflow = false;
                continue;
            }
            if (strcmp(command, "DOVE START") == 0) {
                if (!atomic_load(&streaming)) {
                    xQueueReset(frames);
                    atomic_store(&streaming, true);
                }
                deadline = esp_timer_get_time() + 3500000;
            } else if (strcmp(command, "DOVE KEEP") == 0) {
                if (atomic_load(&streaming)) deadline = esp_timer_get_time() + 3500000;
            } else if (strcmp(command, "DOVE STOP") == 0) {
                deadline = 0;
            }
        }
        if (atomic_load(&streaming) && esp_timer_get_time() >= deadline) {
            atomic_store(&streaming, false);
        }

        collection_frame_t frame;
        if (xQueueReceive(frames, &frame, pdMS_TO_TICKS(5)) == pdTRUE && atomic_load(&streaming)) {
            frame.crc = esp_rom_crc32_le(0, (const uint8_t *)&frame, offsetof(collection_frame_t, crc));
            // A stalled host can lose frames, but it never stalls I2S or inference.
            usb_serial_jtag_write_bytes(&frame, sizeof(frame), pdMS_TO_TICKS(10));
        }
    }
}

esp_err_t collection_init(void) {
    frames = xQueueCreate(24, sizeof(collection_frame_t));
    if (!frames) return ESP_ERR_NO_MEM;

    usb_serial_jtag_driver_config_t config = {.tx_buffer_size = 4096, .rx_buffer_size = 256};
    esp_err_t err = usb_serial_jtag_driver_install(&config);
    if (err == ESP_OK) {
        // After the boot banner, this USB endpoint carries binary audio only.
        const vprintf_like_t previous_log = esp_log_set_vprintf(discard_log);
        if (xTaskCreate(usb_worker, "collection_usb", 4096, NULL, 3, NULL) == pdPASS) return ESP_OK;
        esp_log_set_vprintf(previous_log);
        usb_serial_jtag_driver_uninstall();
        err = ESP_ERR_NO_MEM;
    }
    vQueueDelete(frames);
    return err;
}

void collection_skip_frame(void) {
    ++sequence;
}

void collection_publish(const int16_t *samples, int score, int score_sum, int activity,
                        bool listening, bool detected, bool noisy_background) {
    const uint32_t frame_sequence = sequence++;
    if (!atomic_load(&streaming)) return;

    collection_frame_t frame = {
        .magic = "DOVECOL1",
        .sequence = frame_sequence,
        .score = score,
        .score_sum = score_sum,
        .activity = activity,
        .flags = (detected ? 1 : 0) | (listening ? 2 : 0) | (noisy_background ? 4 : 0),
        .cutoff = CUTOFF,
        .model_tag = DOVE_MODEL_TAG,
    };
    memcpy(frame.samples, samples, sizeof(frame.samples));
    xQueueSend(frames, &frame, 0);
}
