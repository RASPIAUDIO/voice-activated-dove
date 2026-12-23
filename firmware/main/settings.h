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
#ifndef DOVE_COLLECTION
#define DOVE_COLLECTION 0
#endif
#ifndef DOVE_V8_DISPENSER
#define DOVE_V8_DISPENSER 0
#endif
// Save three seconds of microphone audio to flash at each detection.
#ifndef DOVE_CAPTURE
#define DOVE_CAPTURE 0
#endif
// Also save candidates that peaked at 220/256 or more without triggering.
#ifndef DOVE_CAPTURE_NEAR
#define DOVE_CAPTURE_NEAR 0
#endif
#if DOVE_CAPTURE && DOVE_COLLECTION
#error "Flash capture and USB collection use separate builds"
#endif
#ifndef DOVE_MODEL_TAG
#define DOVE_MODEL_TAG 0
#endif
#if DOVE_V8_DISPENSER && (!DOVE_ONE_WIRE || DOVE_COLLECTION)
#error "V8 dispensing uses the one-wire driver and disables USB collection"
#endif
#define DOVE_ADAPTIVE_GATE (DOVE_ONE_WIRE && (DOVE_COLLECTION || DOVE_V8_DISPENSER))

#define WINDOW 5
#define MIN_RMS 12
#define ACTIVITY_NOISE_MULTIPLIER 3.0f
#define ACTIVITY_NOISY_MULTIPLIER 1.55f
#define ACTIVITY_NOISY_ENTER_RMS 12.0f
#define ACTIVITY_NOISY_EXIT_RMS 9.0f
#if DOVE_ONE_WIRE
// Keep the deployed one-wire threshold outside the acoustic test build.
#if DOVE_COLLECTION
#define CUTOFF 248
#else
#define CUTOFF 252
#endif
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
