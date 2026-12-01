#!/usr/bin/env python3
"""Turn rendered 9:16 slides into an Instagram reel (MP4, H.264, 30 fps, silent AAC track).

Usage:
    python tools/make_reel.py <post_dir>        # reads spec.json (seconds_per_slide) + slide_XX.png

Motion: slow push-in (1.00 -> 1.04) on every slide + 0.4 s crossfade between slides.
Audio: a silent track is included so Instagram accepts the file; pick trending music in the app
(a required human step, because music licensing is per-account).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
from PIL import Image

FPS, FADE, ZOOM = 30, 0.4, 0.04


def frame_at(img: Image.Image, t: float) -> Image.Image:
    z = 1 + ZOOM * t
    w, h = img.size
    cw, ch = int(w / z), int(h / z)
    box = ((w - cw) // 2, (h - ch) // 2, (w - cw) // 2 + cw, (h - ch) // 2 + ch)
    return img.crop(box).resize((w, h), Image.BILINEAR)


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    post = Path(sys.argv[1])
    spec = json.loads((post / "spec.json").read_text())
    per = float(spec.get("seconds_per_slide", 3.0))
    slides = [Image.open(p).convert("RGB") for p in sorted(post.glob("slide_*.png"))]
    if not slides:
        sys.exit(f"No slide_*.png in {post}; render the post first (tools/render.py).")
    w, h = slides[0].size
    out = post / "reel.mp4"
    n = int(per * FPS)
    fade_n = int(FADE * FPS)
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-",
           "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
           "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-preset", "slow",
           "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for si, img in enumerate(slides):
            for f in range(n):
                frame = frame_at(img, f / n)
                if si + 1 < len(slides) and fade_n and f >= n - fade_n:  # crossfade into the next slide
                    a = (f - (n - fade_n) + 1) / fade_n
                    frame = Image.blend(frame, frame_at(slides[si + 1], 0), a)
                proc.stdin.write(frame.tobytes())
    except BrokenPipeError:
        pass  # ffmpeg exited early; its exit code below explains why
    finally:
        try:
            proc.stdin.close()
        except BrokenPipeError:
            pass
    if proc.wait() != 0:
        sys.exit(f"ffmpeg failed (exit code {proc.returncode}); {out} is not valid.")
    print(f"[ok] {out} ({len(slides) * per:.1f} s)")


if __name__ == "__main__":
    main()
