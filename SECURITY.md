# Security policy

## Supported versions

Security fixes are applied to the latest release on the `main` branch.

## Reporting a vulnerability

Use GitHub private vulnerability reporting for this repository. If that option is unavailable, open a minimal issue asking for a private contact channel; do not post device paths, serial numbers, Bluetooth addresses, logs containing personal data, or proof-of-concept payloads publicly.

## Security boundaries

The plugin deliberately:

- accepts only the fixed `complete` and `attention` patterns;
- targets only Logitech VID `046D`, Bluetooth PID `B042`, HID++ usage page `FF43`, usage `0202`;
- resolves feature `0x19B0` dynamically and uses only configuration-read and waveform-play calls;
- never accepts an arbitrary HID report or device path from the renderer;
- exposes only plugin-scoped loopback API routes through Hermes;
- does not move the pointer, inject keyboard input, collect telemetry, or contact an external service.

The `0x19B0` protocol is reverse-engineered and may change with firmware. Stop using the plugin if the device behaves unexpectedly, then disable both the Hermes backend plugin and the Desktop plugin before collecting diagnostics.
