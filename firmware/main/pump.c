#include "pump.h"
#include "settings.h"
#include "driver/gpio.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"

// Pololu 2130, bridge A. Physical pins 11, 13 on the CoreZero S3.
#define IN1 GPIO_NUM_1
#define IN2 GPIO_NUM_2

_Static_assert(PULSE_MS > 0 && PULSE_MS <= (DOVE_ONE_WIRE ? 3000 : 1500), "Check dose duration");
_Static_assert(COOLDOWN_MS >= (DOVE_ONE_WIRE ? 5000 : 10000), "Check cooldown");

static esp_timer_handle_t stop_timer;
static portMUX_TYPE guard = portMUX_INITIALIZER_UNLOCKED;
static bool busy;
static int64_t ready_at;

static void stop(void *arg) {
#if PUMP_ENABLED
    ESP_ERROR_CHECK(gpio_set_level(IN1, 0));
#endif
    const int64_t next = esp_timer_get_time() + COOLDOWN_MS * 1000LL;
    portENTER_CRITICAL(&guard);
    ready_at = next;
    busy = false;
    portEXIT_CRITICAL(&guard);
    ESP_LOGI("dose", "OFF, cooldown %d ms", COOLDOWN_MS);
}

void pump_init(void) {
#if PUMP_ENABLED || DOVE_COLLECTION
#if DOVE_ONE_WIRE
    const gpio_num_t pins[] = {IN1};
#else
    const gpio_num_t pins[] = {IN2, IN1};
#endif
    for (size_t i = 0; i < sizeof(pins) / sizeof(pins[0]); ++i) {
        ESP_ERROR_CHECK(gpio_set_level(pins[i], 0));
        const gpio_config_t cfg = {
            .pin_bit_mask = 1ULL << pins[i],
            .mode = GPIO_MODE_OUTPUT,
            .pull_down_en = GPIO_PULLDOWN_ENABLE,
        };
        ESP_ERROR_CHECK(gpio_config(&cfg));
    }
#endif
    const esp_timer_create_args_t args = {.callback = stop, .name = "dose_stop"};
    ESP_ERROR_CHECK(esp_timer_create(&args, &stop_timer));
}

bool pump_ready(void) {
    const int64_t now = esp_timer_get_time();
    portENTER_CRITICAL(&guard);
    const bool ready = !busy && now >= ready_at;
    portEXIT_CRITICAL(&guard);
    return ready;
}

bool pump_request(void) {
    const int64_t now = esp_timer_get_time();
    portENTER_CRITICAL(&guard);
    const bool accept = !busy && now >= ready_at;
    if (accept) busy = true;
    portEXIT_CRITICAL(&guard);
    if (!accept) {
        ESP_LOGI("dose", "Ignored during pulse or cooldown");
        return false;
    }
#if PUMP_ENABLED
    ESP_ERROR_CHECK(gpio_set_level(IN1, 1));
#endif
    if (esp_timer_start_once(stop_timer, PULSE_MS * 1000ULL) != ESP_OK) {
        stop(NULL);
        ESP_LOGE("dose", "Timer error, output stopped");
        return false;
    }
    ESP_LOGI("dose", "%s %d ms", PUMP_ENABLED ? "ON" : "DRY RUN", PULSE_MS);
    return true;
}
