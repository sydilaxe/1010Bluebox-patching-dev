# bluebox USB latency patch

An unofficial firmware patch for the **1010music bluebox desktop, firmware 1.5.2**, that takes about
**4 ms off its USB audio round trip**. Nothing else changes. The patched bluebox shows **1.5.3u** on its
screens.

> [!WARNING]
> Not made, endorsed or supported by 1010music. Keep a copy of your original `BLUEBOX.BIN` and back up
> your projects. **Not yet tested on a bluebox:** it was read from the firmware and checked by
> disassembly and tests. Test it as in [docs/testing.md](docs/testing.md) before you rely on it.

## What it does

The bluebox keeps one 8 ms ring each way between USB and its audio engine. When the computer starts a
stream, the firmware fills that ring halfway, **4 ms of silence**, and its playback clock control holds
it there. That's 8 ms of the round trip, in and out together, inside the bluebox before anything else.

The patch halves both cushions, to **96 frames (2 ms)**:

| Inside the bluebox | Official 1.5.2 | Patched |
|---|---|---|
| Playback buffer | 4 ms | 2 ms |
| Capture buffer | 4 ms | 2 ms |
| Audio engine (32-frame blocks, in and out) | ~1.3 ms | ~1.3 ms |
| **Round trip** | **~9.5 ms** | **~5.5 ms** |

It's 11 edits in all: 7 instructions change, and the version text is added in empty flash with three
pointers moved to it. No code is added or moved. Every change, with its address and its old and new bytes,
is in [patches.json](patches.json). Why each change is safe: [docs/firmware-notes.md](docs/firmware-notes.md).

It helps any computer, Mac, PC, iPad or Linux; it was made for a TrimUI Brick (Linux) as the host.

## Patch your firmware

You need the official desktop 1.5.2 `BLUEBOX.BIN`, from 1010music. It is never included here.

**In your browser:** open [patcher.html](patcher.html) (download it, or the whole repository, and open it
in any modern browser). Drop your `BLUEBOX.BIN` on it and press **Patch and download**. Nothing is
uploaded.

**On the command line** (Python 3, nothing to install):

```sh
python3 patch_bluebox.py BLUEBOX.BIN --check
python3 patch_bluebox.py BLUEBOX.BIN --output patched/BLUEBOX.BIN
```

Then install the new `BLUEBOX.BIN` the same way as an official update. The start-up and TOOLS screens
read **1.5.3u**.

Only the official 1.5.2 file is accepted, by its SHA-256 (`38a7944c…22607126`). Other versions, the
bluebox Euro's firmware and already-modified files are refused. The output is checked both ways before
it's written.

## Go back

Drop the patched file on the same page (it offers **Restore**), or:

```sh
python3 patch_bluebox.py patched/BLUEBOX.BIN --restore --output original/BLUEBOX.BIN
```

You get the official 1.5.2 file back, byte for byte.

## Stability

- **The risk:** each direction keeps 2 ms of slack instead of 4. A computer that stops sending audio
  for more than about 2 ms causes a click where the official firmware would have coped. A USB host
  queues its packets ahead, so that takes two missed milliseconds in a row. 2 ms is still two full USB
  packets, or three of the bluebox's engine blocks, of margin.
- **What doesn't change:** the buffers' size, the clock, the clock control's maths, MIDI, the mixer,
  recording, the SD card, the USB descriptors.
- **Recording with no playback stream:** the official firmware has nothing keeping its capture buffer
  steady then (see the notes). That's the same with the patch, just with 2 ms of room each side instead
  of 4. Apps that play and record together, as most do, aren't affected.

## For developers

| | |
|---|---|
| [patches.json](patches.json) | the patch, the one source: both patchers read it |
| [patch_bluebox.py](patch_bluebox.py) | the command-line patcher |
| [patcher.html](patcher.html) | the browser patcher: one file, its table copied in by `tools/build_html.py` |
| [docs/firmware-notes.md](docs/firmware-notes.md) | the USB audio path in the firmware, with addresses |
| [docs/testing.md](docs/testing.md) | testing on a bluebox |
| `tools/` | reading the firmware: `usb_descriptors.py`, `disasm.py`, `refs.py`, `strings.py` (the disassembler needs `pip install capstone`) |
| `tests/` | the tests (below) |

```sh
pip install -r requirements-dev.txt
python3 -m unittest discover -s tests -v          # table, encodings, patcher (synthetic data)
node tests/test_browser.cjs                       # the page's own logic, same cases
BLUEBOX_BIN=/path/to/official/BLUEBOX.BIN python3 -m unittest discover -s tests -v
BLUEBOX_BIN=/path/to/official/BLUEBOX.BIN node tests/test_browser.cjs
BLUEBOX_BIN=/path/to/official/BLUEBOX.BIN node tests/test_page.cjs   # the page in Chromium (Playwright)
```

CI runs everything that doesn't need the firmware. After changing `patches.json`, run
`python3 tools/build_html.py`. **Never commit a firmware image**, original or patched: `*.BIN` is ignored.
