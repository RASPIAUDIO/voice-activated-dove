# Wire the dove

[Back to the project](../README.md) · [Training lab](../training/README.md) · [Bench sheet](bench.csv)

## 1. Start on a dry bench

For the voice test, use a [CoreZero S3](https://raspiaudio.com/product/corezero-s3/), [MIC+ V2](https://raspiaudio.com/product/mic/) with microphone fitted, a USB-C data cable and a computer. For dispensing, add a 40-pin pass-through breakout, jumpers, a 3.3 V-compatible motor driver, a suitable low-voltage DC supply and a two-wire brushed DC pump with soap-compatible tubing. A prebuilt dispenser with internal electronics may require a different interface.

Disconnect both supplies before changing any connection. Keep electronics, cables and power supplies outside the splash zone. Keep liquid below the electronics and route tubing away from connectors. Use an enclosed low-voltage setup with a readily accessible motor power disconnect. The prototype has no hand-presence sensor, flow meter or leak detector. Any matching sound, including a recording, can trigger it. Do not leave it running unattended.

## 2. Seat the MIC+ V2

Find the pin 1 marking on each board. Insert the breakout between the boards if you need motor access. Check that it passes **all 40 positions** straight through and that no column is offset. Use the marked pin numbers when looking from underneath. Verify continuity with power removed. Do not force wires into an occupied socket.

The stack carries power and audio. These connections are already made by the header.

| Physical pin | ESP32-S3 GPIO | Function from the controller's perspective |
|---:|---:|---|
| 12 | 8 | BCLK to the MIC+ |
| 35 | 7 | Word select / LRCLK to the MIC+ |
| 38 | 15 | DIN from the microphone |
| 40 | 9 | DOUT to the speakers |
| 16 | 41 | Button input, active low |
| 22 | 39 | MIC+ LED output |

Check the [official header map](https://github.com/RASPIAUDIO/ZeroCore-S3/blob/main/docs/pinout.md). GPIO numbers here belong to the ESP32-S3. Raspberry Pi BCM numbers are different. The firmware uses standard Philips I²S with two 32-bit slots at 16 kHz. MCLK is unused.

## 3. Migrate the old harness

The original Muse Proto program used GPIO27 for capacitive touch, GPIO32 for motor input 1 and GPIO15 for input 2. Input 1 ran at full duty and input 2 stayed low. The new firmware removes the electrode and uses a timed high level for the same full-duty action. **Disconnect both old motor signals. GPIO15 is now the microphone input.**

![Point-to-point signal map](../assets/wiring.svg)

The old sketch identifies only two logic inputs. It does not identify a driver chip. This example uses a [Pololu DRV8833 carrier, item 2130](https://www.pololu.com/product/2130) on bridge A. Confirm the input truth table, voltage levels and enable pins before reusing a different board.

| From | To | Why |
|---|---|---|
| Physical 11, GPIO1 | AIN1 | High during a dose |
| Physical 13, GPIO2 | AIN2 | Held low in motor mode |
| Physical 14, GND | Driver GND | Common logic reference |
| Motor supply negative | Driver GND | Motor return goes directly to supply |
| Motor supply positive | Carrier VIN | Supply matched to pump and carrier |
| AOUT1 and AOUT2 | Two pump leads | Motor current stays on the driver side |

Use USB-C for the stack. Never feed motor voltage into a GPIO or power the pump through the header. CoreZero signals are 3.3 V only. The referenced carrier accepts 2.7–10.8 V at VIN and specifies about 1.2 A continuous and 2 A brief peak per channel. Match the pump's rated voltage and check **stall current** and thermal limits before connecting. Use the manufacturer's decoupling instructions. Keep motor leads short, twisted together and away from the microphone.

The carrier pulls SLP high and its bridge inputs low. Leave SLP and bridge B unused on this carrier. Verify a defined low state through reset with your actual hardware. Add external pull-downs if required by your module. With AIN1/AIN2 at 0/0 the bridge coasts. At 1/0 it drives in one direction. See the [TI truth table](https://www.ti.com/lit/ds/symlink/drv8833.pdf). A bare IC and other breakouts can have different requirements.

## 4. Commission in stages

1. **Software only.** Follow the [quick start](../README.md). Leave `PUMP_ENABLED` at 0. No motor pins are driven. Check the log for dry runs. Repeat a valid phrase after three seconds. A second beep is possible, but the dose should be refused during cooldown. Try ordinary speech, running water and nearby music.
2. **Logic only.** Disconnect the pump and motor supply. Verify pins 11 and 13 are available on your specific stack. Set `PUMP_ENABLED` to 1 in [settings.h](../firmware/main/settings.h), rebuild and flash. Use a scope or logic analyzer referenced to pin 14. Expect both lines low at idle, a 250 ms high on pin 11 and no high on pin 13. Check boot, reset, button and repeated speech.
3. **Driver only.** Power down. Connect the driver, leave the pump off its outputs, then apply logic power followed by the motor supply. Check the differential output during a command. Disconnect motor power first when changing wiring.
4. **Wet path.** Secure the tubing over a catch cup, prime as required by the pump maker and keep the boards dry. Attach the pump with power off. Check direction with a short dose. If reversed, disconnect power and swap the two pump leads. Stop if the board resets or the motor stalls.

## 5. Calibrate with the actual soap

The earlier pump ran for 1,500 ms. Start at **250 ms** on the new setup. Measure ten doses after priming, divide by ten and adjust in small increments. For example, 8 mL across ten pulses is 0.8 mL per dose. A first estimate for 1 mL is 250 × 1 / 0.8 ≈ 313 ms. Measure again. Viscosity and startup delay make short pulses nonlinear.

[The timer](../firmware/main/pump.c) starts a ten-second cooldown **after** the output goes low. It ignores extra requests instead of queuing them. The firmware caps the configured pulse at 1,500 ms. This software timer cannot guarantee shutdown after a hardware fault or a stalled processor. Add an independent cutoff for any installation where a stuck pump could cause damage. Restore `PUMP_ENABLED 0` and reflash before further voice experiments.
