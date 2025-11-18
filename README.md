# qrterm

`qrterm` is a minimal terminal application that opens a webcam, shows a temporary OpenCV preview window for live visual feedback, looks for QR codes in real time using `QRCodeDetector`, and prints each decoded payload back to the terminal the instant it is seen. The preview disappears once a QR payload has been emitted so the terminal stays uncluttered.

## Features

- Launches any accessible webcam by index (default `0`) and provides knobs for width, height, and FPS hints.
- Uses OpenCV's vectorized detector for very fast detection and minimal CPU overhead.
- Pops up an OpenCV preview window by default for instant visual confirmation (auto-closes when a code is found); pass `--no-window` when running headless.
- Streams status updates in the same terminal for FPS + detection counts; can be disabled with `--no-preview` for silent runs.
- Detects multiple codes sequentially with `--max-codes` and enforces a fail-fast deadline via `--timeout`.
- Gracefully tears down the camera on Ctrl+C or once a code has been found.

## Requirements

- Python 3.10+
- `opencv-python` runtime dependency (installed automatically when you install the project)
- A webcam device that the underlying OS exposes (USB, built-in, or virtual)

## Quick start

```bash
./scripts/install_qr_alias
qr
```


When a QR code enters the frame, the decoded payload is printed and the process exits with status 0. If nothing is found before the optional `--timeout` expires, the tool exits with status 2.

## Usage

```
usage: qrterm [-h] [-d DEVICE] [--width WIDTH] [--height HEIGHT] [--fps FPS]
              [--timeout TIMEOUT] [--grayscale] [--no-window]
              [--no-preview] [--max-codes MAX_CODES]
```

Common flags:

- `-d/--device`: integer index of the webcam. Try `0`, then `1`, etc. if the first device fails to open.
- `--width` / `--height`: requested capture size. Drivers clamp to their supported resolutions.
- `--fps`: hint to the driver to target a specific frame rate.
- `--timeout`: stop scanning after N seconds if nothing is found.
- `--no-window`: suppress the OpenCV preview window (useful on servers without display access).
- `--no-preview`: suppress the status HUD (the payload is still printed when detected).
- `--max-codes`: keep scanning for additional *unique* payloads before quitting.
- `--grayscale`: force grayscale conversion if your camera driver feeds BGR frames that confuse the detector.


## Shell alias helper

Run `scripts/install_qr_alias.sh` to append a shell function named `qr` to your rc file. The helper sets up `PYTHONPATH` to point at the repo, ensures the system `python3` has `opencv-python` available (installs it with `pip --user` if missing), and calls `python3 -m qrterm.cli`, so it works globally even when no virtual environment is active:

```bash
./scripts/install_qr_alias.sh                   # auto-detects ~/.zshrc or ~/.bashrc
./scripts/install_qr_alias.sh ~/.bash_profile   # explicit rc file
```

Reload the rc file (`source ~/.zshrc`, etc.) and call `qr` from any shell session—dependencies are handled automatically the first time you run the installer.
