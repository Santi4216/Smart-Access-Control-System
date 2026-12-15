# Smart Access Control System

A desktop application (Python / PyQt5) and an ESP32-S3 controller that monitor and operate the door and two windows of a small prototype house over WiFi.

<p align="center"><img src="assets/interface-preview.png" alt="Interface preview (simulated data)" width="450"></p>

<p align="center"><em>Interface preview rendered with simulated data by <code>tools/render_preview.py</code>; it is not a capture of the real prototype.</em></p>

I designed and built this project (the electronics, the prototype house, the firmware and the desktop application) as part of my Mechatronics Engineering studies at Universidad Militar Nueva Granada (Bogotá, Colombia). It started as a lab assignment (Services and APIs) in the Communications course.

## The prototype

<div align="center">
<table>
  <tr>
    <td><img src="assets/prototype-photo.jpg" alt="Prototype house with the ESP32 and servos, the desktop application on a laptop and WhatsApp notifications on a phone" height="420"></td>
    <td><a href="assets/prototype-demo.mp4"><img src="assets/prototype-demo.gif" alt="Original application and prototype in operation" height="420"></a></td>
  </tr>
</table>
</div>

<p align="center"><em>Original v1.0 of the project on the physical prototype: the cardboard house with its servos and wiring, the original desktop application on the laptop, and the WhatsApp notifications (alerts and command confirmations) on the phone. Click the animation to watch the full video (no audio). This recording is of the original version, not of v2.0.</em></p>

Version 2.0 is a reorganized and better documented version of the original project, with fixes to the reconnection and state-display logic, automated tests and an English interface. The original v1.0 was demonstrated on the physical prototype (video above).

## What it does

- Shows whether the door, window 1 and window 2 are open, closed or unknown.
- Opens and closes each of them from the desktop, using HTTP commands sent to the ESP32.
- Shows an alert while the door is open, and blinks an emergency LED on the prototype.
- Sends WhatsApp notifications through CallMeBot (optional): system start, door opened, command confirmations.
- Keeps working through network problems: it retries, shows the connection as lost after three failed requests, and recovers by itself.

## How it works

```
 Desktop app (PyQt5)  --- HTTP over WiFi --->  ESP32-S3 firmware
   StatusPoller thread    GET  /estado           reads 3 limit switches (GPIO 16/17/18)
   CommandThread          POST /puerta           moves 3 servos        (GPIO 6/4/5)
   MainWindow             POST /ventana          alarm LED             (GPIO 9)
                                                  --- HTTPS ---> CallMeBot (WhatsApp)
```

| Part | Where |
|------|-------|
| Protocol constants and reply parsing | `smart_access_control/protocol.py` |
| HTTP client and connection tracking | `smart_access_control/client.py` |
| Background threads (polling, commands) | `smart_access_control/worker.py` |
| Settings stored on disk | `smart_access_control/config.py` |
| Window, themes | `smart_access_control/gui.py`, `theme.py` |
| ESP32 firmware | `firmware/access_controller/` |

Design decisions worth knowing:

- **Network calls never run in the GUI thread**, so a slow device does not freeze the window.
- **The screen shows what the device reports, not what was requested.** After a command the app asks the device for its state again.
- **Unknown is not "closed".** If the device does not report a state, the app shows "Unknown" and disables the buttons.

## Install and run

Python 3.9 or newer.

```
pip install -r requirements.txt
python main.py
```

Open **Settings** in the window to set the ESP32 address (default `http://192.168.137.209`, which was the address of the original prototype) and the request timeout. Settings are saved in `~/.smart-access-control/config.json`.

## Firmware

> **Important: the firmware in this repository is a reconstruction.** The original sketch was lost. `firmware/access_controller/access_controller.ino` was written in December 2026 from the original project documentation and the lab report. It implements the documented pins, HTTP API, serial commands and behavior, but it is not the original code. **The servo angles need to be calibrated on the real mechanism.** The hardware notes are in [docs/HARDWARE.md](docs/HARDWARE.md).

1. Install the ESP32 board package and the **ESP32Servo** library in the Arduino IDE (board: ESP32S3 Dev Module).
2. Copy `firmware/access_controller/secrets.example.h` to `secrets.h` in the same folder and write your WiFi name and password. To enable WhatsApp, also set your phone number and your CallMeBot API key; leave them empty to disable notifications. `secrets.h` is ignored by Git.
3. Set the servo angles (`ANGLE_OPEN`, `ANGLE_CLOSED`) for your mechanism.
4. Upload the sketch. The serial monitor (115200 baud) prints the IP address to use in the application and accepts the commands `pa`, `pc` (door), `v1a`, `v1c`, `v2a`, `v2c` (windows), `estado`, `test` and `help`.

The HTTP protocol is described in [docs/PROTOCOL.md](docs/PROTOCOL.md).

## Tests

```
python -m unittest discover -s tests -v
```

The suite covers the protocol, settings, HTTP client, worker threads, and the window (headless, against a fake HTTP device with slow, failing and recovering behavior). The firmware sketch is also compiled on a PC with g++ against Arduino/ESP32 stubs and exercised with scripted scenarios (HTTP replies, servo commands, alert rules, debounce, notification URLs). That test is skipped if g++ is not installed.

These tests do not replace testing on the real board, servos and switches. A GitHub Actions workflow runs the same suite.

To regenerate the preview image: `python tools/render_preview.py`.

## Limitations

- The protocol has no authentication or encryption; use it on a trusted local network only.
- WhatsApp messages go through CallMeBot without verifying the server certificate (`setInsecure()`), which keeps the sketch simple but is not secure.
- The firmware has no persistent state: after a reset it reads the switches again.
- The commands report that they were accepted, not that the mechanism reached its position; position comes from the limit switches.

## Author

David Santiago García Suárez - [GitHub @Santi4216](https://github.com/Santi4216)

Licensed under the [MIT License](LICENSE).
