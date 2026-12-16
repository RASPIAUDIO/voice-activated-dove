#!/bin/sh
set -eu
cd "$(dirname "$0")"
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
mkdir "$dir/driver" "$dir/freertos"
touch "$dir/driver/gpio.h" "$dir/esp_timer.h" "$dir/esp_log.h" "$dir/freertos/FreeRTOS.h"
for profile in 0 1; do
    for mode in 0 1; do
        cc -std=c11 -Wall -Werror -I"$dir" -DPUMP_ENABLED=$mode -DDOVE_ONE_WIRE=$profile pump_test.c -o "$dir/test"
        "$dir/test"
        echo "PASS DOVE_ONE_WIRE=$profile PUMP_ENABLED=$mode"
    done
done
