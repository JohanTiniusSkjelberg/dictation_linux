#!/usr/bin/env bash
set -euo pipefail

duration=${1:-}
audio_file=$(mktemp --suffix=.wav)

cleanup() {
  rm -f "$audio_file"
}
trap cleanup EXIT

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

text=$(uv run python - "$audio_file" <<'PY'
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
PY
)

if [ -n "$text" ]; then
  xdotool type --clearmodifiers "$text"
fi
