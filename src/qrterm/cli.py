from __future__ import annotations

import argparse
import signal
import sys
import time
from dataclasses import dataclass
from typing import Any, Iterable, Optional

import cv2  # type: ignore


class StatusLine:
    """Minimal single-line status renderer."""

    _spinner = "-\\|/"

    def __init__(self) -> None:
        self._last_tick = 0.0
        self._tick = 0

    def update(self, fps: float, decoded: int, note: str = "") -> None:
        now = time.perf_counter()
        if now - self._last_tick < 0.1:
            return
        self._last_tick = now
        badge = self._spinner[self._tick % len(self._spinner)]
        self._tick += 1
        sys.stdout.write(
            f"\r[{badge}] {fps:5.1f} fps | decoded: {decoded:<3d} | {note:<35}"
        )
        sys.stdout.flush()

    def clear(self) -> None:
        sys.stdout.write("\r" + " " * 80 + "\r")
        sys.stdout.flush()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qrterm",
        description=(
            "Stream frames from a webcam, look for QR codes in real time, and emit the "
            "decoded payload back to the terminal as soon as it is seen."
        ),
    )
    parser.add_argument(
        "-d",
        "--device",
        type=int,
        default=0,
        help="index of the webcam (0 is the default camera)",
    )
    parser.add_argument(
        "--width",
        type=int,
        default=1280,
        help="requested capture width (default: 1280)",
    )
    parser.add_argument(
        "--height",
        type=int,
        default=720,
        help="requested capture height (default: 720)",
    )
    parser.add_argument(
        "--fps",
        type=float,
        default=30.0,
        help="target capture fps hint sent to the driver",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=None,
        help="seconds to wait before giving up (default: run until Ctrl+C)",
    )
    parser.add_argument(
        "--grayscale",
        action="store_true",
        help="force grayscale conversion before decoding (default: auto)",
    )
    parser.add_argument(
        "--no-preview",
        action="store_true",
        help="disable status updates (still prints final payload)",
    )
    parser.add_argument(
        "--no-window",
        action="store_true",
        help="skip opening the OpenCV preview window",
    )
    parser.add_argument(
        "--max-codes",
        type=int,
        default=1,
        help="stop after this many distinct payloads have been printed (default: 1)",
    )
    return parser


@dataclass
class CaptureConfig:
    device: int
    width: int
    height: int
    fps: float
    grayscale: bool


class QRScanner:
    def __init__(self, config: CaptureConfig, show_status: bool, show_window: bool) -> None:
        self.config = config
        self.show_status = show_status
        self.show_window = show_window
        self.capture = self._open_capture()
        self.detector = cv2.QRCodeDetector()
        self.status = StatusLine()
        self.window_name = "qrterm preview"
        self.window_open = False
        if self.show_window:
            self._open_window()

    def _open_capture(self) -> cv2.VideoCapture:
        cap = cv2.VideoCapture(self.config.device, cv2.CAP_ANY)
        if not cap.isOpened():
            raise RuntimeError(
                f"Could not open webcam index {self.config.device}. Try --device with a different index."
            )
        if self.config.width:
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.config.width)
        if self.config.height:
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.config.height)
        if self.config.fps:
            cap.set(cv2.CAP_PROP_FPS, self.config.fps)
        return cap

    def close(self) -> None:
        if self.capture:
            self.capture.release()
        self._close_window()

    def scan(self, timeout: Optional[float], max_codes: int) -> Iterable[str]:
        start = time.perf_counter()
        frames = 0
        found = set()
        try:
            while True:
                if timeout is not None and time.perf_counter() - start > timeout:
                    raise TimeoutError("No QR code detected before timeout elapsed")
                ok, frame = self.capture.read()
                if not ok or frame is None:
                    self._render_status(fps=0.0, decoded=len(found), note="waiting for frames")
                    continue
                frames += 1
                data = self._decode_frame(frame)
                if data:
                    payload = data.strip()
                    if payload and payload not in found:
                        found.add(payload)
                        yield payload
                        if len(found) >= max_codes:
                            self._close_window()
                            return
                fps = frames / max(time.perf_counter() - start, 1e-3)
                self._render_status(fps=fps, decoded=len(found), note="scanning")
                self._render_preview(frame)
        finally:
            self.status.clear()

    def _decode_frame(self, frame: Any) -> str:
        if self.config.grayscale:
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        payload, _, _ = self.detector.detectAndDecode(frame)
        return payload

    def _render_status(self, fps: float, decoded: int, note: str) -> None:
        if not self.show_status:
            return
        self.status.update(fps=fps, decoded=decoded, note=note)

    def _render_preview(self, frame: Any) -> None:
        if not self.show_window or not self.window_open:
            return
        try:
            cv2.imshow(self.window_name, frame)
            # waitKey keeps the window responsive without blocking
            cv2.waitKey(1)
        except cv2.error:
            self._close_window()

    def _open_window(self) -> None:
        try:
            cv2.namedWindow(self.window_name, cv2.WINDOW_NORMAL)
            self.window_open = True
        except cv2.error:
            self.show_window = False
            self.window_open = False

    def _close_window(self) -> None:
        if self.window_open:
            try:
                cv2.destroyWindow(self.window_name)
            except cv2.error:
                pass
            finally:
                self.window_open = False


def install_interrupt_handler(scanner: QRScanner) -> None:
    def _handler(signum: int, _frame) -> None:  # type: ignore[override]
        scanner.status.clear()
        scanner.close()
        sys.exit(130)

    signal.signal(signal.SIGINT, _handler)


def main(argv: Optional[Iterable[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = CaptureConfig(
        device=args.device,
        width=args.width,
        height=args.height,
        fps=args.fps,
        grayscale=args.grayscale,
    )
    try:
        scanner = QRScanner(
            config,
            show_status=not args.no_preview,
            show_window=not args.no_window,
        )
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    install_interrupt_handler(scanner)
    print(
        f"qrterm: scanning camera {args.device} at {args.width}x{args.height} (Ctrl+C to exit)",
        flush=True,
    )
    exit_code = 1
    try:
        for payload in scanner.scan(timeout=args.timeout, max_codes=args.max_codes):
            scanner.status.clear()
            print("QR payload detected:\n" + payload)
            exit_code = 0
    except TimeoutError as exc:
        scanner.status.clear()
        print(str(exc), file=sys.stderr)
        exit_code = 2
    finally:
        scanner.close()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
