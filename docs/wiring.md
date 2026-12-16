# Wire the dove from the photos

[Back to the project](../README.md) · [Three-page photo guide (PDF)](wiring-guide.pdf) · [White paper (PDF)](voice-activated-dove.pdf) · [Bench sheet](bench.csv)

You will need the [RaspiAudio CoreZero S3](https://raspiaudio.com/product/corezero-s3/), [MIC+](https://raspiaudio.com/product/mic/) with microphone, a USB-C data cable and a computer. The photos show a **MIC+ marked V3.01** with an exposed 40-pin header. For the pump, add a compatible motor driver, insulated jumper leads, a two-wire brushed DC pump, suitable tubing and a supply matched to the motor. If your header is inaccessible, use a straight-through 40-pin breakout.

> Disconnect both supplies before changing any connection. Keep electronics, cables and power supplies outside the splash zone. Keep liquid below the electronics and route tubing away from connectors. Use an enclosed low-voltage setup with a readily accessible motor power disconnect. The prototype has no hand-presence sensor, flow meter or leak detector. Any matching sound, including a recording, can trigger it. Do not leave it running unattended.

**Full-size diagrams** &nbsp; [CoreZero S3 header](../assets/header.png) · [Pololu 2130 and both power options](../assets/driver.png)

## Choose the control wiring

This photo guide describes the two-input starter. If your existing driver has one control lead and holds AIN2 low, use the [spoken reply build](one-wire.md). It uses pin 11 and ground on pin 6. Skip pin 13 and the two-input steps below. The motor supply options still apply.

## Pump for a DIY build

If you are building the dispenser from scratch, one option to try is the **Skoocom SC2201RPW**, a **5 V DC** peristaltic pump with a built-in motor and two leads. The rollers squeeze a tube to dispense liquid. This pump does not make foam. **We have not tested it in the dove or with our soap.**

- **Identify the part.** The [AliExpress listing](https://www.aliexpress.com/item/1005008162644683.html) calls it SC2201RPM in the title. Look for **SC2201RPW** and **DC 5.0 V** on the [motor label](https://ae-pic-a1.aliexpress-media.com/kf/Sd74e8f354636447fbd44076a134c1d56f.jpg). Choose Model B for the version pictured with tubing. Confirm the label and included parts before ordering.
- **Check the fit.** Allow about 56 mm in length and 22.2 mm across the head, plus clearance for the side fittings, tube bends and wires. Measure with the boards installed. The seller shows a 52 mm body and [Skoocom specifies 55.9 mm overall](https://www.skoocomtech.com/info/3d-printer-peristaltic-pump-quiet-micro-liqui-103668779.html).
- **Wire and test.** With power off, connect the two leads to **AOUT1** and **AOUT2** on the [DRV8833 carrier](#3-connect-the-driver). Use a [separate 5 V motor supply](#4-choose-one-motor-supply) unless you have verified the shared supply can handle startup and stall current. The manufacturer's flow figures are for water. [Measure the dose with your soap](#6-calibrate-with-the-actual-soap) after priming.

## 1. Find the microphone

![Front view of the assembly with pointers to the detachable microphone, yellow button, speaker terminal and USB-C](../assets/stack.png)

The **small, dark blue vertical PCB below the yellow button** is the detachable I²S microphone. The photo shows its channel-selection side. Leave it seated in its socket with the original orientation and keep its acoustic opening clear of the enclosure. No extra wire to the ESP32 is needed. The two black housings are the speakers. The green four-way terminal on the right is for **external speakers only**. Never connect motor power there.

- If stacking from scratch, remove power and line up pin 1 on both boards. Check for an offset on either row. The CoreZero S3 sits underneath the MIC+.
- For a remote microphone position, see the [MIC+ V3 detachable microphone guide](https://forum.raspiaudio.com/t/mic-installation-guide/17). With power removed, preserve all six positions one-for-one when using an extension. Photograph the original connector orientation first.
- With the motor disconnected, run the [quick start](../README.md). Check that the input level rises when you speak. Try “Caca Colombe” and listen for the beep. **Unplug USB and the motor supply** before the next step.

## 2. Count from the left

Put the USB-C socket toward you and the green terminal on the right. Look down at the top of the stack, using this photograph rather than the cover illustration for counting. The back row starts at pin **2**. The row closer to the speakers starts at pin **1**. Confirm the pin numbers against the underside of your CoreZero. Turning it over reverses the left-to-right view.

![The physical pin map on the overhead photo, with pins 4, 6, 11 and 13 marked](../assets/header.png)

| Physical position | Find it in the photo | CoreZero S3 | Pololu 2130 |
|---|---|---|---|
| 4 | Second column, back row | 5 V | VIN **only for verified option B** |
| 6 | Third column, back row | GND | Left GND |
| 11 | Sixth column, front row | GPIO1 | AIN1 |
| 13 | Seventh column, front row | GPIO2 | AIN2 |

The first three pins along the back row are **2 (5 V), 4 (5 V), 6 (GND)**. Leave pin 2 unused. Pins 4 and 6 are adjacent for the single-supply option. The start marker only shows the direction to count.

Use individual insulated female contacts on the exposed header. Do not push loose wires into a socket already occupied by another board. Leave pin 4 free during voice and logic tests.

**Migrating from the Muse Proto.** Remove the old GPIO27 touch electrode. Move the old GPIO32 lead to pin 11 and the old GPIO15 lead to pin 13 after confirming the driver input names. GPIO15 on this controller already carries microphone data on physical pin 38.

### Built-in connections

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

## 3. Connect the driver

Our reference module is the **[Pololu DRV8833 dual motor driver carrier, item 2130](https://www.pololu.com/product/2130)**. [Open the manufacturer's wiring diagram](https://a.pololu-files.com/picture/0J3867.600.png?e95f72106f0a07ceaea36a6337a52201). The original bird code names two inputs but does not identify the carrier. Neither photograph shows a motor driver. A different DRV8833 breakout can have a different layout or enable circuit.

[![Pololu 2130 carrier, component side, photo by Pololu](https://a.pololu-files.com/picture/0J3864.600x480.jpg?bce5d1eb1a5072fe42924e18d6fb51f7)](https://www.pololu.com/product/2130)

*[Pololu product photo](https://www.pololu.com/product/2130). Rotate the module until the two square pads are at the top, as drawn below.*

![Pololu 2130 component-side layout, with square ground pads at the top, AIN2 above AIN1, VIN below the right ground and both bridge A motor outputs](../assets/driver.png)

1. Hold the **component side** toward you, with both square ground pads at the top. On the back, the printed labels are mirrored relative to this drawing. Verify the labels before soldering headers.
2. On the left, **AIN2 is above AIN1**. Count from the top. The fifth hole takes pin 13, the sixth takes pin 11. The upper-left GND takes pin 6.
3. On the right, **VIN is the second hole from the top**, directly below the square GND pad. The fifth and sixth holes are AOUT2 and AOUT1. Connect the two pump wires across those outputs. Leave bridge B unused.
4. Choose one power option below. Never connect a motor lead directly to a GPIO. The logic inputs use 3.3 V. The driver switches motor current.

## 4. Choose one motor supply

### A · Separate motor supply

Use this arrangement when the current available from the stack is unknown. Power the CoreZero and MIC+ by USB-C. Leave physical pin 4 disconnected. Motor supply **+** goes to **VIN** and **−** goes to the upper-right **GND** on the carrier. Pin 6 still connects to the upper-left GND for a common reference. Motor current returns directly to its supply.

![Independent motor supply and shared ground](../assets/wiring.svg)

### B · One USB-C cable, conditional

The [CoreZero power diagram](https://github.com/RASPIAUDIO/ZeroCore-S3/blob/main/docs/block-diagram.md) confirms the 5 V header rail shares the USB supply. It does **not** give a current rating for the header. Check the pump's rated voltage, startup and stall current, the MIC+ and controller load, USB source, cable, protection circuit, connectors and wiring. Without a verified current budget, use A.

Only for a compatible **5 V pump** with adequate headroom, connect physical **pin 4 → VIN** and **pin 6 → GND**. Keep the two signal connections from step 2. The second carrier ground may stay open. There is **no separate motor supply** in this configuration. Never parallel a second supply with the 5 V rail. The number printed on the USB cable alone cannot establish the available current.

### Limits for this carrier

[Pololu](https://www.pololu.com/product/2130) specifies 2.7–10.8 V at VIN, about 1.2 A continuous and 2 A brief peak per channel. Match the supply to the pump voltage. Check the pump's stall current and the driver's thermal limits. Keep motor leads short, twisted together and away from the microphone.

The carrier pulls SLP high and its bridge inputs low. Leave SLP and bridge B unused on this carrier. Verify a defined low state through reset with your actual hardware. Add external pull-downs if required by your module. With AIN1/AIN2 at 0/0 the bridge coasts. At 1/0 it drives in one direction. See the [TI truth table](https://www.ti.com/lit/ds/symlink/drv8833.pdf). A bare IC and other breakouts can have different requirements.

## 5. Commission in stages

1. **Software only.** Follow the [quick start](../README.md). Leave `PUMP_ENABLED` at 0. No motor pins are driven. Check the log for dry runs. Repeat a valid phrase after three seconds. A second beep is possible, but the dose should be refused during cooldown. Try ordinary speech, running water and nearby music.
2. **Logic only.** Disconnect the pump and motor supply. Verify pins 11 and 13 are available on your specific stack. Set `PUMP_ENABLED` to 1 in [settings.h](../firmware/main/settings.h), rebuild and flash. Use a scope or logic analyzer referenced to pin 6. Expect both lines low at idle, a 250 ms high on pin 11 and no high on pin 13. Check boot, reset, button and repeated speech.
3. **Driver only.** Power down. Connect the driver, leave the pump off its outputs, then apply logic power followed by motor power for option A. For a qualified option B, plugging in USB powers both boards and the driver. Check the differential output during a command. Remove all power before changing wiring.
4. **Wet path.** Secure the tubing over a catch cup, prime as required by the pump maker and keep the boards dry. Attach the pump with power off. Check direction with a short dose. If reversed, disconnect power and swap the two pump leads. Stop if the board resets or the motor stalls.

## 6. Calibrate with the actual soap

The earlier pump ran for 1,500 ms. Start at **250 ms** on the new setup. Measure ten doses after priming, divide by ten and adjust in small increments. For example, 8 mL across ten pulses is 0.8 mL per dose. A first estimate for 1 mL is 250 × 1 / 0.8 ≈ 313 ms. Measure again. Viscosity and startup delay make short pulses nonlinear.

For the starter, [the timer](../firmware/main/pump.c) starts a ten-second cooldown **after** the output goes low. It ignores extra requests instead of queuing them. The starter caps the configured pulse at 1,500 ms. The [one-wire build](one-wire.md) allows up to 3,000 ms and waits five seconds after shutoff. This software timer cannot guarantee shutdown after a hardware fault or a stalled processor. Add an independent cutoff for any installation where a stuck pump could cause damage. Restore `PUMP_ENABLED 0` and reflash before further voice experiments.
