#include "capture.h"

#include <stdatomic.h>
#include <stddef.h>
#include <string.h>
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_partition.h"
#include "esp_random.h"
#include "esp_rom_crc.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "settings.h"

#define AUDIO_BYTES (CAPTURE_SAMPLES * sizeof(int16_t))
#define SECTOR 4096
#define MAGIC "DOVECAP1"

_Static_assert(sizeof(capture_header_t) == 152 && offsetof(capture_header_t, scores) == 44,
               "Capture header layout changed. Update tools/dump_captures.py");
_Static_assert(AUDIO_BYTES + sizeof(capture_header_t) <= CAPTURE_SLOT_BYTES && CAPTURE_SLOT_BYTES % SECTOR == 0,
               "Capture slot too small");
_Static_assert(CAPTURE_SAMPLES % CAPTURE_BLOCK == 0, "Ring must hold whole blocks");

static const char *TAG = "capture";
static const esp_partition_t *part;
static TaskHandle_t writer_task;
static int16_t *ring, *snapshot;
static uint8_t score_ring[CAPTURE_SCORES];
static size_t ring_pos, score_pos;
static capture_header_t pending;
static atomic_bool busy;
static uint32_t slots, slot, sequence, boot_id, dropped;

static uint32_t header_crc(const capture_header_t *header) {
    return esp_rom_crc32_le(0, (const uint8_t *)header, offsetof(capture_header_t, crc));
}

// Flash calls pause code running from flash. Short steps with pauses let the audio tasks catch up.
static void writer(void *arg) {
    (void)arg;
    for (;;) {
        ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
        const size_t base = (size_t)slot * CAPTURE_SLOT_BYTES;
        const int64_t start = esp_timer_get_time();
        esp_err_t err = ESP_OK;
        for (size_t offset = 0; offset < CAPTURE_SLOT_BYTES && err == ESP_OK; offset += SECTOR) {
            err = esp_partition_erase_range(part, base + offset, SECTOR);
            vTaskDelay(pdMS_TO_TICKS(12));
        }
        const uint8_t *audio = (const uint8_t *)snapshot;
        pending.audio_crc = esp_rom_crc32_le(0, audio, AUDIO_BYTES);
        pending.crc = header_crc(&pending);
        for (size_t offset = 0; offset < AUDIO_BYTES && err == ESP_OK; offset += 2048) {
            const size_t count = AUDIO_BYTES - offset < 2048 ? AUDIO_BYTES - offset : 2048;
            err = esp_partition_write(part, base + offset, audio + offset, count);
            vTaskDelay(pdMS_TO_TICKS(4));
        }
        // The header goes last, so a slot interrupted by a power cut stays invalid.
        if (err == ESP_OK) err = esp_partition_write(part, base + AUDIO_BYTES, &pending, sizeof(pending));
        const int elapsed = (int)((esp_timer_get_time() - start) / 1000);
        if (err == ESP_OK) {
            ESP_LOGI(TAG, "SAVED #%u kind=%u slot=%u/%u in %d ms", (unsigned)pending.sequence,
                     (unsigned)pending.kind, (unsigned)slot, (unsigned)slots, elapsed);
            slot = (slot + 1) % slots;
        } else {
            ESP_LOGE(TAG, "write failed %s on slot %u", esp_err_to_name(err), (unsigned)slot);
        }
        atomic_store(&busy, false);
    }
}

esp_err_t capture_init(void) {
    const esp_partition_t *found =
        esp_partition_find_first(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_ANY, "capture");
    if (!found || found->size < CAPTURE_SLOT_BYTES) return ESP_ERR_NOT_FOUND;
    ring = heap_caps_calloc(CAPTURE_SAMPLES, sizeof(int16_t), MALLOC_CAP_SPIRAM);
    snapshot = heap_caps_malloc(AUDIO_BYTES, MALLOC_CAP_SPIRAM);
    if (!ring || !snapshot) return ESP_ERR_NO_MEM;

    slots = found->size / CAPTURE_SLOT_BYTES;
    uint32_t used = 0;
    bool any = false;
    for (uint32_t i = 0; i < slots; ++i) {
        capture_header_t header;
        if (esp_partition_read(found, (size_t)i * CAPTURE_SLOT_BYTES + AUDIO_BYTES, &header, sizeof(header)) != ESP_OK ||
            memcmp(header.magic, MAGIC, sizeof(header.magic)) != 0 || header.crc != header_crc(&header)) continue;
        ++used;
        // Resume after the newest clip. The oldest one is replaced once the partition is full.
        if (!any || header.sequence >= sequence) {
            sequence = header.sequence + 1;
            slot = (i + 1) % slots;
            any = true;
        }
    }
    boot_id = esp_random();
    if (xTaskCreatePinnedToCore(writer, "capture", 4096, NULL, 2, &writer_task, 0) != pdPASS) return ESP_ERR_NO_MEM;
    part = found;
    ESP_LOGI(TAG, "ready | %u/%u clips stored | next #%u in slot %u | boot %08x", (unsigned)used, (unsigned)slots,
             (unsigned)sequence, (unsigned)slot, (unsigned)boot_id);
    return ESP_OK;
}

void capture_feed(const int16_t *samples, int score) {
    if (!part) return;
    memcpy(ring + ring_pos, samples, CAPTURE_BLOCK * sizeof(int16_t));
    ring_pos = (ring_pos + CAPTURE_BLOCK) % CAPTURE_SAMPLES;
    if (score >= 0) {
        score_ring[score_pos] = score > 255 ? 255 : score;
        score_pos = (score_pos + 1) % CAPTURE_SCORES;
    }
}

bool capture_trigger(int kind, int score_sum, int activity, float noise, bool noisy_background) {
    if (!part) return false;
    if (atomic_exchange(&busy, true)) {
        ESP_LOGW(TAG, "busy, dropped %u", (unsigned)++dropped);
        return false;
    }
    // Oldest sample first.
    const size_t tail = CAPTURE_SAMPLES - ring_pos;
    memcpy(snapshot, ring + ring_pos, tail * sizeof(int16_t));
    memcpy(snapshot + tail, ring, ring_pos * sizeof(int16_t));
    pending = (capture_header_t){
        .sequence = sequence++,
        .boot_id = boot_id,
        .uptime_s = (uint32_t)(esp_timer_get_time() / 1000000),
        .model_tag = DOVE_MODEL_TAG,
        .sample_rate = CAPTURE_SAMPLE_RATE,
        .samples = CAPTURE_SAMPLES,
        .score_sum = score_sum,
        .window = WINDOW,
        .cutoff = CUTOFF,
        .activity = activity,
        .min_active = MIN_ACTIVE,
        .kind = kind,
        .flags = noisy_background ? CAPTURE_FLAG_NOISY : 0,
        .noise = noise,
    };
    memcpy(pending.magic, MAGIC, sizeof(pending.magic));
    memcpy(pending.scores, score_ring + score_pos, CAPTURE_SCORES - score_pos);
    memcpy(pending.scores + CAPTURE_SCORES - score_pos, score_ring, score_pos);
    xTaskNotifyGive(writer_task);
    return true;
}
