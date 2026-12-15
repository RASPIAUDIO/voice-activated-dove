#pragma once
#define WINDOW 5
#define CUTOFF 244
#define MIN_RMS 12
#define MIN_ACTIVE 18

// Change only after dry tests with the pump disconnected.
#ifndef PUMP_ENABLED
#define PUMP_ENABLED 0
#endif
#define PULSE_MS 250
#define COOLDOWN_MS 10000
