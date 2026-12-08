---
name: video-editing
description: Edit, trim, assemble, colour-grade, caption, inspect, and convert videos and motion graphics programmatically using FFmpeg, MoviePy, OpenCV, and ImageMagick. Use whenever the user asks to process video files, cut or concatenate clips, change aspect ratios, overlay titles/lower thirds/watermarks/subtitles, mix or replace audio, generate GIFs or thumbnails, or apply frame-level computer-vision effects.
---

# Video Editing Skill (FFmpeg, MoviePy, OpenCV & ImageMagick)

## 1. Environment Bootstrap

Before running video operations in a fresh sandbox session, run the idempotent setup check so `ffmpeg`, `ffprobe`, `moviepy` (v2.x), `cv2` (OpenCV), and ImageMagick (`convert` / `identify`) are installed and on `PATH`:

```bash
bash .agents/skills/video-editing/scripts/ensure-tools.sh
```

Keep scratch renders and extracted inspection frames in `/tmp/video-work/` (never commit large media artifacts to Git unless explicitly requested).

If the user needs a browser dropzone to upload source clips or preview/download finished edits via Live Preview, start `.agents/skills/video-editing/scripts/uploader.py` (`0.0.0.0:3000`): uploaded clips land in `/tmp/video-studio/uploads/` and finished deliverables placed in `/tmp/video-studio/outputs/` appear in the Live Preview player automatically.

---

## 2. Tool Selection Guide

| Tool | Best For |
| :--- | :--- |
| **FFmpeg & ffprobe** | Stream/metadata inspection, fast lossless or single-pass cuts, concatenating clips, aspect-ratio crops/pads (16:9 ↔ 9:16), transcoding (`H.264` + `AAC`), burned-in subtitles, audio loudness/mixing, two-pass palette GIFs, and keyframe extraction. |
| **MoviePy (2.x)** | Multi-clip timeline assembly, picture-in-picture, crossfades, animated clip transforms, compositing pre-rendered overlays/titles, and multi-track audio timing (`CompositeAudioClip`). |
| **OpenCV (`cv2`)** | Per-frame pixel pipelines, custom LUT/colour grading, region blur/redaction, face/subject detection for smart vertical reframing, motion analysis, and frame-level verification. |
| **ImageMagick** | Pre-rendering crisp PNG overlays with alpha channels (lower thirds, title cards, rounded badges, drop shadows), masks, thumbnail polish, and contact sheets (`montage`). |

Combine tools freely rather than forcing everything through one library—for example, render crisp alpha PNG cards with **ImageMagick**, process or compose timelines in **MoviePy** + **OpenCV**, and mux/compress final web-ready deliverables with **FFmpeg**.

---

## 3. Standard Workflows & Recipes

### Inspecting Input Media (`ffprobe`)
Always inspect resolution, frame rate, pixel format, duration, and audio presence before editing:

```bash
ffprobe -v error \
  -show_entries format=duration,size,bit_rate:stream=index,codec_type,codec_name,width,height,r_frame_rate,pix_fmt,channels,sample_rate \
  -of json input.mp4
```

### Fast Cuts, Aspect Ratios & Web-Safe Encoding (`ffmpeg`)
Always output `-c:v libx264 -pix_fmt yuv420p -movflags +faststart` for universal browser/mobile playback:

```bash
# Frame-accurate trim (00:03.5 to 00:15.0) with web-safe H.264 + AAC
ffmpeg -y -ss 3.5 -to 15.0 -i input.mp4 \
  -c:v libx264 -crf 20 -preset medium -pix_fmt yuv420p \
  -c:a aac -b:a 192k -movflags +faststart output.mp4

# Convert 16:9 landscape to 9:16 vertical (1080x1920) with blurred background fill
ffmpeg -y -i input.mp4 -filter_complex \
  "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=sigma=28[bg]; \
   [0:v]scale=1080:1920:force_original_aspect_ratio=decrease[fg]; \
   [bg][fg]overlay=(W-w)/2:(H-h)/2" \
  -c:v libx264 -crf 20 -pix_fmt yuv420p -c:a copy -movflags +faststart vertical.mp4

# High-quality two-pass palette GIF
ffmpeg -y -i input.mp4 -vf "fps=15,scale=640:-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse" output.gif
```

For `drawtext`, always pass an explicit `fontfile` (e.g., `/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf`) so rendering does not depend on `fontconfig` aliases.

### Graphics & Lower Thirds (`ImageMagick`)
Pre-render typography and UI overlays as 32-bit RGBA PNGs for sharp antialiasing:

```bash
convert -size 960x160 xc:none \
  -fill "rgba(23,25,21,0.85)" -draw "roundrectangle 24,24 936,136 16,16" \
  -font /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf \
  -pointsize 36 -fill "#f5f3ee" -gravity West -annotate +56-12 "CHAPTER 01" \
  -font /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf \
  -pointsize 22 -fill "#a3b0ff" -gravity West -annotate +56+24 "Behind the scenes" \
  /tmp/video-work/lower-third.png
```

> **ImageMagick `policy.xml` note:** Debian/Ubuntu ImageMagick policies block `@filepath` text arguments (`pattern="@*"`) and `PDF`/`PS` coders by default. Pass literal strings to `-annotate` / `caption:` (escaping quotes cleanly) rather than `@file.txt`.

### Timeline Composition (`MoviePy` 2.x API)
MoviePy 2.x uses top-level imports (`from moviepy import ...`) and immutable `.with_*` / past-tense methods (`.subclipped()`, `.resized()`, `.cropped()`, `.with_duration()`, `.with_start()`, `.with_position()`, `.with_effects()`, `.with_audio()`):

```python
from moviepy import (
    AudioFileClip,
    CompositeAudioClip,
    CompositeVideoClip,
    ImageClip,
    TextClip,
    VideoFileClip,
    afx,
    concatenate_videoclips,
    vfx,
)

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

clip_a = VideoFileClip("part1.mp4").subclipped(0, 4).with_effects([vfx.FadeIn(0.4)])
clip_b = VideoFileClip("part2.mp4").subclipped(1, 6).with_effects([vfx.CrossFadeIn(0.5)])

# Overlap by 0.5s for a smooth crossfade
base = concatenate_videoclips([clip_a, clip_b], padding=-0.5, method="compose")

lower_third = (
    ImageClip("/tmp/video-work/lower-third.png")
    .resized(width=int(base.w * 0.55))
    .with_start(0.5)
    .with_duration(3.5)
    .with_position((40, base.h - 140))
    .with_effects([vfx.CrossFadeIn(0.25), vfx.CrossFadeOut(0.25)])
)

final = CompositeVideoClip([base, lower_third])
final.write_videofile(
    "edited.mp4",
    codec="libx264",
    audio_codec="aac",
    fps=base.fps or 30,
    ffmpeg_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"],
    logger=None,
)
final.close()
clip_a.close()
clip_b.close()
```

### Frame-Level Vision & Grading (`OpenCV`)
Note colour channel order: OpenCV reads/writes **BGR**, while MoviePy passes **RGB** `uint8` NumPy arrays to `clip.image_transform(fn)`:

```python
import cv2
import numpy as np


def warm_cinema_grade(rgb_frame: np.ndarray) -> np.ndarray:
    """Apply contrast S-curve + subtle vignette to an RGB MoviePy frame."""
    h, w = rgb_frame.shape[:2]
    frame = rgb_frame.astype(np.float32) / 255.0

    # Gentle warm highlight / cool shadow split
    frame[..., 0] = np.clip(frame[..., 0] * 1.04, 0, 1)  # R
    frame[..., 2] = np.clip(frame[..., 2] * 0.97, 0, 1)  # B

    # Soft radial vignette
    y, x = np.ogrid[:h, :w]
    dist = np.sqrt(((x - w / 2) / (w / 2)) ** 2 + ((y - h / 2) / (h / 2)) ** 2)
    vignette = np.clip(1.0 - 0.22 * (dist ** 1.8), 0.65, 1.0)[..., None]

    return (np.clip(frame * vignette, 0, 1) * 255).astype(np.uint8)
```

For pure OpenCV pipelines (`cv2.VideoCapture` → `cv2.VideoWriter`), re-mux audio and convert to `H.264 yuv420p` with `ffmpeg` afterward, as OpenCV's raw `mp4v` writer omits audio and has limited browser support.

---

## 4. Mandatory Visual & Audio QA Checklist

Before presenting a finished video to the user:
1. **Verify streams with `ffprobe`:** Confirm non-zero duration, target resolution/aspect ratio, `h264` (`yuv420p`) video codec, and expected audio stream (`aac`) if the edit has sound.
2. **Inspect keyframes visually:** Extract key timestamps (opening frame after fade-in, overlay/caption peak, transitions, and ending frame) to PNGs using `ffmpeg -ss <t> -i output.mp4 -frames:v 1 /tmp/video-work/qa_<t>.png` (or build a contact sheet with ImageMagick `montage`) and inspect them with `read_file` to check framing, text legibility, safe margins, and aspect ratio.
3. **Clean up scratch files:** Remove `/tmp/video-work` temporary intermediates while keeping the requested output file intact.
