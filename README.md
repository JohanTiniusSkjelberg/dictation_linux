# Dictation

Minimal desktop dictation for Linux:
- Start recording from a global hotkey
- See a small black/white live overlay
- Stop recording and auto-type transcription into the focused window

## Requirements

- Linux desktop with X11 (for `xdotool`)
- `ffmpeg`
- `xdotool`
- `uv` (recommended for Python env + deps)
- Microphone access through PulseAudio/PipeWire (`ffmpeg -f pulse -i default`)

Install system tools (Ubuntu/Debian):

```bash
sudo apt install ffmpeg xdotool
```

## Install

From this repo:

```bash
uv sync
```

Run without installing:

```bash
uv run dictation --help
```

Optional editable install (so `dictation` is on PATH in venv):

```bash
uv pip install -e .
```

## Usage

Preferred CLI:

```bash
uv run dictation start
uv run dictation stop
uv run dictation toggle
uv run dictation once 5
```

Legacy backend script (still supported):

```bash
./dictation_google.sh --start
./dictation_google.sh --stop
./dictation_google.sh
./dictation_google.sh 5
```

## Hotkeys

### Qtile (toggle)

```python
Key([mod], "y", lazy.spawn("uv --project /home/tinius/documents/codex/dictation run dictation toggle"))
```

### Push-to-talk (hold key) with `sxhkd`

Qtile key bindings are press-only. For hold-to-talk, use `sxhkd`:

```bash
# ~/.config/sxhkd/sxhkdrc
super + y
    uv --project /home/tinius/documents/codex/dictation run dictation start

@super + y
    uv --project /home/tinius/documents/codex/dictation run dictation stop
```

## Notes

- During stop, a processing spinner appears while transcription runs.
- Transcribed text is typed with `xdotool` into the previously focused window.
- Overlay UI uses PyQt6 and should render smoother than Tk.

## Troubleshooting

- No text appears:
  - Verify `xdotool` works: `xdotool getwindowfocus`
  - Make sure target app accepts simulated keyboard input
- No audio activity:
  - Check Pulse input name: `ffmpeg -f pulse -sources pulse -i default`
  - If needed, change `default` source in `dictation_google.sh` and `dictation_overlay.py`
- Overlay not showing:
  - Run directly once to surface errors:
    - `uv run python dictation_overlay.py`
