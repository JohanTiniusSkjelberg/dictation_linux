#!/usr/bin/env bash
set -euo pipefail

script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
state_dir=${XDG_RUNTIME_DIR:-/tmp}
state_file="$state_dir/dictation_google.state"

cmd=${1:-}
duration=
if [ "$cmd" != "--start" ] && [ "$cmd" != "--stop" ]; then
  duration=$cmd
fi

transcribe_and_type() {
  local audio_file=$1
  local target_window=${2:-}
  local text

  text=$(uv --project "$script_dir" run python - "$audio_file" <<'PY'
import sys
import speech_recognition as sr

audio_path = sys.argv[1]
r = sr.Recognizer()
with sr.AudioFile(audio_path) as source:
    audio = r.record(source)

try:
    print(r.recognize_google(audio))
except sr.UnknownValueError:
    sys.exit(0)
except sr.RequestError:
    sys.exit(0)
PY
  )

  if [ -n "$text" ]; then
    if [ -n "$target_window" ]; then
      xdotool windowactivate --sync "$target_window" 2>/dev/null || true
      xdotool type --window "$target_window" --clearmodifiers "$text" || xdotool type --clearmodifiers "$text"
    else
      xdotool type --clearmodifiers "$text"
    fi
  fi
}

if [ "$cmd" = "--stop" ]; then
  if [ ! -f "$state_file" ]; then
    exit 0
  fi
  mapfile -t state_lines < "$state_file"
  ffmpeg_pid=${state_lines[0]:-}
  audio_file=${state_lines[1]:-}
  overlay_pid=${state_lines[2]:-}
  if [ -z "$ffmpeg_pid" ] || [ -z "$audio_file" ]; then
    rm -f "$state_file"
    exit 0
  fi
  if [ -n "$overlay_pid" ]; then
    kill -TERM "$overlay_pid" 2>/dev/null || true
  fi
  target_window=$(xdotool getwindowfocus 2>/dev/null || true)
  echo "Processing dictation..."
  uv --project "$script_dir" run python "$script_dir/dictation_overlay_processing.py" >/dev/null 2>&1 &
  processing_overlay_pid=$!
  kill -INT "$ffmpeg_pid" 2>/dev/null || true
  while kill -0 "$ffmpeg_pid" 2>/dev/null; do
    sleep 0.1
  done
  rm -f "$state_file"
  if [ -f "$audio_file" ]; then
    transcribe_and_type "$audio_file" "${target_window:-}"
    rm -f "$audio_file"
  fi
  kill -TERM "$processing_overlay_pid" 2>/dev/null || true
  exit 0
fi

audio_file=$(mktemp --suffix=.wav)

cleanup() {
  rm -f "$audio_file"
}
trap cleanup EXIT

if [ "$cmd" = "--start" ]; then
  if [ -f "$state_file" ]; then
    mapfile -t state_lines < "$state_file"
    ffmpeg_pid=${state_lines[0]:-}
    overlay_pid=${state_lines[2]:-}
    if [ -n "$ffmpeg_pid" ] && kill -0 "$ffmpeg_pid" 2>/dev/null; then
      exit 0
    fi
    if [ -n "$overlay_pid" ]; then
      kill -TERM "$overlay_pid" 2>/dev/null || true
    fi
  fi
  ffmpeg -f pulse -i default -ac 1 -ar 16000 "$audio_file" -y >/dev/null 2>&1 &
  ffmpeg_pid=$!
  uv --project "$script_dir" run python "$script_dir/dictation_overlay.py" >/dev/null 2>&1 &
  overlay_pid=$!
  printf '%s\n%s\n%s\n' "$ffmpeg_pid" "$audio_file" "$overlay_pid" > "$state_file"
  trap - EXIT
  exit 0
fi

if [ -z "$duration" ] && ! [ -t 0 ]; then
  duration=5
fi

if [ -n "$duration" ]; then
  ffmpeg -f pulse -i default -t "$duration" -ac 1 -ar 16000 "$audio_file" -y >/dev/null 2>&1
else
  echo "Recording... press Enter to stop."
  ffmpeg -f pulse -i default -ac 1 -ar 16000 "$audio_file" -y >/dev/null 2>&1 &
  ffmpeg_pid=$!
  read -r
  kill -INT "$ffmpeg_pid" 2>/dev/null || true
  wait "$ffmpeg_pid" 2>/dev/null || true
fi

transcribe_and_type "$audio_file"
