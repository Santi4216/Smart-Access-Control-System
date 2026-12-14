# Changelog

## 2.0.0

### Desktop application
- Moved from a single 500-line file to a small package (`smart_access_control/`) with protocol, configuration, HTTP client, worker threads and GUI separated.
- HTTP requests run in background threads: the window no longer freezes while the device is slow or unreachable.
- Fixed: after 5 consecutive failures the old version stopped polling and never reconnected. The new poller keeps retrying and reports recovery.
- Fixed: the old version changed the displayed state as soon as a button was pressed, even when the command failed. The displayed state now always comes from the device.
- Fixed: a missing or unknown value in the device reply was shown as "closed". It is now shown as "Unknown", and the buttons stay disabled until the state is known.
- HTTP errors (non-200 replies) are reported instead of being ignored.
- Settings (device address, timeout, theme) are saved in the user's home folder, validated, and written atomically.
- English interface, no emojis.

### Firmware
- The original sketch was not in the repository and could not be recovered. `firmware/access_controller/` contains a **reconstruction** written from the project documentation. Servo angles must be calibrated.
- Credentials moved to `secrets.h` (ignored by Git); `secrets.example.h` is the template.

### Repository
- 80 automated tests (protocol, configuration, client, workers, GUI against a fake device, firmware compiled on a PC).
- GitHub Actions workflow that runs the tests.
- Removed personal data (network name, e-mail addresses) from the files and the Git history.
- Documentation rewritten in English; contradictory pin diagrams of the old documents replaced by one hardware document.
