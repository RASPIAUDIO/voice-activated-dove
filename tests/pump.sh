#!/bin/sh
set -eu
cd "$(dirname "$0")"
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
mkdir "$dir/driver" "$dir/freertos"
touch "$dir/driver/gpio.h" "$dir/esp_timer.h" "$dir/esp_log.h" "$dir/freertos/FreeRTOS.h"
for mode in 0 1; do
    cc -std=c11 -Wall -Werror -I"$dir" -DPUMP_ENABLED=$mode pump_test.c -o "$dir/test"
    "$dir/test"
    echo "PASS PUMP_ENABLED=$mode"
done
