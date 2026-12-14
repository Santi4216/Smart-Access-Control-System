# Hardware

Prototype: a small cardboard house with one door and two windows, each moved by a servo and monitored by a limit switch, controlled by an ESP32-S3.

## Components (as listed in the original project documentation)

| Part | Quantity | Use |
|------|----------|-----|
| ESP32-S3 DevKit | 1 | Controller, WiFi, HTTP server |
| SG90 micro servo (4.8-6 V) | 3 | Move the door and the two windows |
| Limit switch, normally closed (NC) | 3 | Detect door / window closed or open |
| Red LED + 220 ohm resistor | 1 | Emergency indicator |
| 5 V power supply (the original notes recommend 2 A or more) | 1 | Servos and LED |

## Pin assignment

| GPIO | Mode | Function |
|------|------|----------|
| 16 | INPUT_PULLUP | Door switch |
| 17 | INPUT_PULLUP | Window 1 switch |
| 18 | INPUT_PULLUP | Window 2 switch |
| 6 | PWM | Door servo |
| 4 | PWM | Window 1 servo |
| 5 | PWM | Window 2 servo |
| 9 | Output | Emergency LED |

> The pin diagram in the original documents disagreed with its own table (it drew the door and window 2 servos on different pins). The table above is the assignment that the original table and the lab report agree on. **Check it against your wiring.**

## Limit switches

The switches use the internal pull-up resistor of the ESP32, so the logic is inverted:

| Pin level | Meaning |
|-----------|---------|
| LOW | Contact closed: door / window closed |
| HIGH | Contact open: door / window open |

## Servo angles

The original documents only give 90 degrees for opening the door. The firmware keeps all angles in two constant arrays (`ANGLE_OPEN`, `ANGLE_CLOSED`) at the top of the sketch. Calibrate them with the servos disconnected from the mechanism first, then with it connected.

## Power

Three servos can draw more current than a USB port or the board regulator provides. Power them from a separate 5 V supply and connect its ground to the ESP32 ground.
