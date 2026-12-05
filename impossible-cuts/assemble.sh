#!/usr/bin/env bash
# Join rendered PNG frames + ASMR soundtrack into a YouTube Shorts-ready MP4.
# Usage: ./assemble.sh FRAMES_DIR SOUND.wav OUT.mp4
set -euo pipefail
frames="$1"; sound="$2"; out="$3"
ffmpeg -y -loglevel error \
  -framerate 30 -i "$frames/%04d.png" \
  -i "$sound" \
  -c:v libx264 -preset slow -crf 16 -pix_fmt yuv420p -profile:v high \
  -movflags +faststart \
  -af "loudnorm=I=-16:TP=-1.5:LRA=11" -c:a aac -b:a 256k -ar 48000 \
  -shortest "$out"
ffprobe -v error -show_entries format=duration:stream=width,height,codec_name \
  -of compact "$out"
