#!/usr/bin/env python3
import audioop
import math
import signal
import subprocess
import threading
import time
import tkinter as tk


class Overlay:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Dictation")
        self.root.configure(bg="black")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.94)

        width = 260
        height = 96
        x, y = self._resolve_window_position(width, height)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

        self.canvas = tk.Canvas(
            self.root,
            width=width,
            height=height,
            bg="black",
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack()

        self.level = 0.0
        self.last_level_ts = 0.0
        self.running = True
        self.audio_proc: subprocess.Popen[bytes] | None = None
        self.level_lock = threading.Lock()

        self._draw_frame()
        self._start_audio_meter()
        self._tick()

    def _draw_frame(self) -> None:
        self.canvas.create_rectangle(4, 4, 256, 92, fill="black", outline="white", width=1)
        self.canvas.create_text(
            130,
            18,
            text="ACTIVE",
            fill="white",
            font=("DejaVu Sans Mono", 10, "bold"),
        )

    def _start_audio_meter(self) -> None:
        cmd = [
            "ffmpeg",
            "-f",
            "pulse",
            "-i",
            "default",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-f",
            "s16le",
            "-",
        ]
        try:
            self.audio_proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                bufsize=0,
            )
        except Exception:
            self.audio_proc = None
            return

        t = threading.Thread(target=self._read_levels_from_stream, daemon=True)
        t.start()

    def _read_levels_from_stream(self) -> None:
        if not self.audio_proc or not self.audio_proc.stdout:
            return
        chunk_size = 2048
        while self.running:
            chunk = self.audio_proc.stdout.read(chunk_size)
            if not chunk:
                return
            try:
                rms = audioop.rms(chunk, 2)
            except Exception:
                continue
            # 16-bit PCM max is 32767
            norm = min(1.0, rms / 5000.0)
            smoothed = max(0.0, min(1.0, norm))
            with self.level_lock:
                self.level = self.level * 0.25 + smoothed * 0.75
                self.last_level_ts = time.time()

    def _resolve_window_position(self, width: int, height: int) -> tuple[int, int]:
        monitors = self._list_monitors()
        pointer = self._get_pointer()
        if monitors and pointer:
            px, py = pointer
            for mx, my, mw, mh in monitors:
                if mx <= px < mx + mw and my <= py < my + mh:
                    x = mx + (mw - width) // 2
                    y = my + mh - height - 74
                    return (x, y)
        if monitors:
            mx, my, mw, mh = monitors[0]
            x = mx + (mw - width) // 2
            y = my + mh - height - 74
            return (x, y)
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        return ((screen_w - width) // 2, screen_h - height - 74)

    def _list_monitors(self) -> list[tuple[int, int, int, int]]:
        try:
            out = subprocess.check_output(["xrandr", "--listmonitors"], text=True)
        except Exception:
            return []
        found: list[tuple[int, int, int, int]] = []
        for line in out.splitlines():
            # Example: " 0: +*eDP-1 1920/345x1080/194+0+0  eDP-1"
            parts = line.strip().split()
            if len(parts) < 3 or ":" not in parts[0]:
                continue
            geom = parts[2]
            if "x" not in geom or "+" not in geom:
                continue
            dims, x_str, y_str = geom.split("+", 2)
            w_str, h_str = dims.split("x", 1)
            try:
                w = int(w_str.split("/")[0])
                h = int(h_str.split("/")[0])
                x = int(x_str)
                y = int(y_str)
            except ValueError:
                continue
            found.append((x, y, w, h))
        return found

    def _get_pointer(self) -> tuple[int, int] | None:
        try:
            out = subprocess.check_output(["xdotool", "getmouselocation", "--shell"], text=True)
        except Exception:
            return None
        x = None
        y = None
        for line in out.splitlines():
            if line.startswith("X="):
                x = int(line[2:])
            if line.startswith("Y="):
                y = int(line[2:])
        if x is None or y is None:
            return None
        return (x, y)

    def _current_level(self) -> float:
        with self.level_lock:
            level = self.level
            last_ts = self.last_level_ts
        if time.time() - last_ts > 0.5:
            phase = time.time() * 2.0
            return 0.08 + 0.06 * (0.5 + 0.5 * math.sin(phase))
        return level

    def _tick(self) -> None:
        if not self.running:
            return

        self.canvas.delete("bars")
        base_y = 76
        level = self._current_level()
        bars = 13
        spacing = 16
        start_x = 130 - (bars - 1) * spacing // 2
        now = time.time()

        for i in range(bars):
            wobble = 0.7 + 0.3 * math.sin(now * 14.0 + i * 0.85)
            boost = level ** 0.75
            h = 6 + int(boost * 62 * wobble)
            h = min(h, 66)
            x = start_x + i * spacing
            self.canvas.create_line(x, base_y, x, base_y - h, fill="white", width=3, tags="bars")

        self.root.after(33, self._tick)

    def stop(self) -> None:
        self.running = False
        if self.audio_proc and self.audio_proc.poll() is None:
            self.audio_proc.terminate()
            try:
                self.audio_proc.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                self.audio_proc.kill()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    overlay = Overlay()
    signal.signal(signal.SIGTERM, lambda *_: overlay.stop())
    signal.signal(signal.SIGINT, lambda *_: overlay.stop())
    overlay.run()


if __name__ == "__main__":
    main()
