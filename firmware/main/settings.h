#pragma once
// Set to 1 for the spoken reply and GPIO1 only. Generate reply.h first.
// On this build the driver must hold AIN2 low independently.
#ifndef DOVE_ONE_WIRE
#define DOVE_ONE_WIRE 0
#endif
// Enable only after dry tests with the pump disconnected.
#ifndef PUMP_ENABLED
#define PUMP_ENABLED 0
#endif

#define WINDOW 5
#define MIN_RMS 12
#if DOVE_ONE_WIRE
#define CUTOFF 252
#define MIN_ACTIVE 26
#define PULSE_MS 3000
#define COOLDOWN_MS 5000
#define OUTPUT_DIVISOR 8
#else
#define CUTOFF 244
#define MIN_ACTIVE 18
#define PULSE_MS 250
#define COOLDOWN_MS 10000
#endif
