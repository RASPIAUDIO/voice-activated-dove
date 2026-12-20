// Host-only stubs exercise the actual dose code with simulated time and GPIO.
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include "../firmware/main/settings.h"
#if DOVE_V8_DISPENSER
_Static_assert(DOVE_ONE_WIRE && DOVE_ADAPTIVE_GATE && !DOVE_COLLECTION, "V8 dispensing profile");
_Static_assert(CUTOFF == 252 && WINDOW == 5 && MIN_ACTIVE == 26, "V8 detection settings");
_Static_assert(OUTPUT_DIVISOR == 8, "MIC+ playback amplitude");
#endif

#define ESP_OK 0
#define ESP_ERROR_CHECK(x) assert((x) == 0)
#define ESP_LOGI(...)
#define ESP_LOGE(...)
#define GPIO_NUM_1 1
#define GPIO_NUM_2 2
#define GPIO_MODE_OUTPUT 1
#define GPIO_PULLDOWN_ENABLE 1
#define portMUX_INITIALIZER_UNLOCKED 0
#define portENTER_CRITICAL(m) ((void)(m))
#define portEXIT_CRITICAL(m) ((void)(m))
typedef int gpio_num_t, portMUX_TYPE, esp_timer_handle_t;
typedef struct { int pin_bit_mask, mode, pull_down_en; } gpio_config_t;
typedef struct { void (*callback)(void *); const char *name; } esp_timer_create_args_t;

static int64_t clock_us;
static int pins[3], writes, starts;
static bool fail;
static void (*callback)(void *);
static int64_t esp_timer_get_time(void) { return clock_us; }
static int esp_timer_create(const esp_timer_create_args_t *a, int *t) {
    callback = a->callback;
    *t = 1;
    return 0;
}
static int esp_timer_start_once(int t, uint64_t delay) {
    assert(t == 1 && delay == (DOVE_ONE_WIRE ? 3000000 : 250000));
    starts++;
    return fail ? -1 : 0;
}
#if PUMP_ENABLED
static inline int gpio_config(const gpio_config_t *c) {
    assert(!DOVE_ONE_WIRE || c->pin_bit_mask == 2);
    return !c->pull_down_en;
}
static inline int gpio_set_level(int pin, int value) {
    assert(pin == 1 || (!DOVE_ONE_WIRE && pin == 2 && !value));
    pins[pin] = value;
    writes++;
    return 0;
}
#endif
#include "../firmware/main/pump.c"

int main(void) {
    pump_init();
    assert(!pins[1] && !pins[2]);
    assert(pump_ready() && pump_request());
    assert(!pump_ready() && !pump_request());
    assert(starts == 1 && pins[1] == PUMP_ENABLED);
    clock_us = DOVE_ONE_WIRE ? 3000000 : 250000;
    callback(NULL);
    assert(!pins[1]);
    clock_us += DOVE_ONE_WIRE ? 4999999 : 9999999;
    assert(!pump_ready() && !pump_request());
    assert(starts == 1);
    clock_us++;
    fail = true;
    assert(pump_ready() && !pump_request());
    assert(!pump_ready());
    assert(starts == 2 && !pins[1]);
    assert(PUMP_ENABLED ? writes > 0 : writes == 0);
    return 0;
}
