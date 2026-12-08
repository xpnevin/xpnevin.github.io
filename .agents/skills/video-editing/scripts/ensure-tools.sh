#!/usr/bin/env bash
# Idempotent bootstrap for the video-editing skill:
# Ensures FFmpeg, ffprobe, MoviePy (2.x), OpenCV (headless), and ImageMagick are available.
set -euo pipefail

run_priv() {
  if [ "$(id -u)" -eq 0 ]; then
    "$@"
  elif command -v sudo >/dev/null 2>&1 && sudo -n true 2>/dev/null; then
    sudo "$@"
  else
    "$@"
  fi
}

# 1. Python packages: MoviePy, OpenCV (headless), and bundled static FFmpeg
if ! python3 -c "import moviepy, cv2, imageio_ffmpeg" >/dev/null 2>&1; then
  echo "[video-editing] Installing moviepy, opencv-python-headless, and imageio-ffmpeg..."
  PIP_FLAGS=()
  if python3 -m pip install --help 2>&1 | grep -q -- "--break-system-packages"; then
    PIP_FLAGS+=("--break-system-packages")
  fi
  run_priv python3 -m pip install --quiet "${PIP_FLAGS[@]}" moviepy opencv-python-headless imageio-ffmpeg
fi

# 2. Expose ffmpeg on PATH from imageio-ffmpeg if not already present
if ! command -v ffmpeg >/dev/null 2>&1; then
  FFMPEG_BIN="$(python3 -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')"
  if [ -x "$FFMPEG_BIN" ]; then
    run_priv ln -sf "$FFMPEG_BIN" /usr/local/bin/ffmpeg
  fi
fi

# 3. Expose ffprobe on PATH via @ffprobe-installer/ffprobe if not already present
if ! command -v ffprobe >/dev/null 2>&1 && command -v npm >/dev/null 2>&1; then
  echo "[video-editing] Installing static ffprobe..."
  if [ ! -d /usr/local/lib/node_modules/@ffprobe-installer/ffprobe ]; then
    run_priv npm install -g --silent @ffprobe-installer/ffprobe
  fi
  FFPROBE_BIN="$(node -e "console.log(require('/usr/local/lib/node_modules/@ffprobe-installer/ffprobe').path)")"
  run_priv chmod +x "$FFPROBE_BIN"
  run_priv ln -sf "$FFPROBE_BIN" /usr/local/bin/ffprobe
fi

# 4. Verify all four tools
echo "[video-editing] Tool versions:"
echo "  - ffmpeg:      $(ffmpeg -version | head -n 1)"
if command -v ffprobe >/dev/null 2>&1; then
  echo "  - ffprobe:     $(ffprobe -version | head -n 1)"
fi
echo "  - moviepy:     $(python3 -c 'import moviepy; print(moviepy.__version__)')"
echo "  - opencv:      $(python3 -c 'import cv2; print(cv2.__version__)')"
if command -v convert >/dev/null 2>&1; then
  echo "  - imagemagick: $(convert -version | head -n 1)"
elif command -v magick >/dev/null 2>&1; then
  echo "  - imagemagick: $(magick -version | head -n 1)"
else
  echo "  - imagemagick: NOT FOUND (install imagemagick via system package manager)" >&2
  exit 1
fi
