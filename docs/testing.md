# Testing on a bluebox

The patch is checked by disassembly and by tests on the file. The open question is how the bluebox
behaves with 2 ms of buffer instead of 4, on a real host. Each step below compares the official 1.5.2
with the patched firmware on the same host, the same cable and the same settings.

## Before you start

- Keep the official `BLUEBOX.BIN` and back up your projects.
- `--check` on both files: the official one is named as official, the patched one as 1.5.3u.

## 1. It boots and looks right

- The start-up screen and the TOOLS screen read **1.5.3u**.
- Option lists that count `OFF 1 2 3 4 5 6` still show the `2`, and so does the keypad.
- A project loads, plays, records to the SD card, and MIDI in/out works as before.

## 2. Latency (round trip)

On a TrimUI Brick with brickio: `ua_latency_test` at 64 frames, three runs each, official then patched.
On a computer: a loopback (out 1 to in 1) and your DAW's round-trip measurement, or
[jack_iodelay](https://github.com/jackaudio/tools) / Ableton's driver error compensation test.

With BrickIO Probe: loop out 1 to in 1 and compare the round trip less ALSA's buffers (the
"remainder") with the official firmware's.

Expected: 1.0 takes about 2 ms off (the playback ring). 1.1 should take up to **~8 ms** off in all
(the capture ring no longer sits full). `lsusb -v` should show `bcdDevice 1.53` and
`wMaxPacketSize 0x0126` on both audio endpoints.

## 3. Stability

- 10 minutes of duplex audio at 64 frames (brickio's DUPLEX; on a computer, a 64-sample buffer
  playing and recording). Count clicks, and with brickio the missed periods in its SUMMARY line.
- The same at 32 frames on the host, where it allows.
- Under load: other USB traffic on the same hub (a MIDI controller, a second interface), the host
  busy (another app, a UI-heavy moment).
- Start and stop the stream many times (open and close the app, change the buffer size): every
  start should be clean.
- Playback alone, and recording alone, 10 minutes each.

Expected: no more clicks or missed periods than with the official firmware. If the patched firmware
clicks where the official one doesn't, note the host, the buffer size and what was happening, and go
back with `--restore`.

## Results

| Host | Buffer | Official round trip | Patched round trip | Clicks / missed (10 min), official → patched |
|---|---|---|---|---|
| | | | | |
