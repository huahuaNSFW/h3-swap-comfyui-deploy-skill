#!/usr/bin/env python3
"""Prepare source video and reference portrait image for MiniMax H3 Character Swap.

Enforces verified H3 rules:
- Source video: 24 fps, muted (-an), width & height multiples of 16, exact H3 frame grid
  (5s -> 124 frames, 10s -> 243 frames; formula 17*k + 5).
- Reference image: composites alpha onto neutral grey #808080 and saves clean PNG.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def h3_frame_count(duration_sec: float, fps: int = 24) -> int:
    raw = max(5, round(duration_sec * fps))
    return raw + ((5 - (raw % 17)) % 17)


def run_ffmpeg(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed ({proc.returncode}):\n{proc.stderr[-1000:]}")


def prep_video(src: Path, dst: Path, width: int, height: int, frames: int, fps: int, start_sec: float) -> None:
    if width % 16 != 0 or height % 16 != 0:
        raise ValueError(f"宽高必须是 16 的倍数，当前为 {width}x{height}")
    if (frames - 5) % 17 != 0:
        raise ValueError(f"帧数应满足 H3 网格 17k+5（如 124 / 243），当前为 {frames}")

    vf = (
        f"fps={fps},"
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},setsar=1"
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        f"{start_sec:.3f}",
        "-i",
        str(src),
        "-vf",
        vf,
        "-frames:v",
        str(frames),
        "-an",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "16",
        "-movflags",
        "+faststart",
        str(dst),
    ]
    run_ffmpeg(cmd)


def prep_ref_image(src: Path, dst: Path, max_side: int) -> None:
    try:
        from PIL import Image  # type: ignore

        img = Image.open(src)
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            rgba = img.convert("RGBA")
            bg = Image.new("RGBA", rgba.size, (128, 128, 128, 255))
            bg.alpha_composite(rgba)
            out_img = bg.convert("RGB")
        else:
            out_img = img.convert("RGB")

        w, h = out_img.size
        if max(w, h) > max_side:
            scale = max_side / float(max(w, h))
            new_w = max(16, (int(w * scale) // 16) * 16)
            new_h = max(16, (int(h * scale) // 16) * 16)
            out_img = out_img.resize((new_w, new_h), Image.Resampling.LANCZOS)
        out_img.save(dst, format="PNG")
    except ImportError:
        # Fallback without Pillow: use ffmpeg to overlay onto #808080 grey
        vf = f"scale='min({max_side},iw)':'min({max_side},ih)':force_original_aspect_ratio=decrease"
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(src),
            "-vf",
            f"format=rgba,{vf},split[fg][ref];[ref]drawbox=x=0:y=0:w=iw:h=ih:color=0x808080:t=fill[bg];[bg][fg]overlay=format=auto,format=rgb24",
            "-frames:v",
            "1",
            str(dst),
        ]
        run_ffmpeg(cmd)


def main() -> int:
    parser = argparse.ArgumentParser(description="Preprocess source video and reference portrait for H3 swap.")
    parser.add_argument("--video", required=True, help="Input source video path.")
    parser.add_argument("--ref", required=True, help="Input reference portrait image path.")
    parser.add_argument("--out-dir", required=True, help="Output directory for prepared assets.")
    parser.add_argument("--duration", type=float, default=5.0, help="Target clip duration in seconds (default 5 -> 124f; 10 -> 243f).")
    parser.add_argument("--frames", type=int, default=None, help="Explicit H3 frame count (overrides --duration).")
    parser.add_argument("--start", type=float, default=0.0, help="Start offset in seconds.")
    parser.add_argument("--width", type=int, default=480, help="Target width (multiple of 16, default 480).")
    parser.add_argument("--height", type=int, default=864, help="Target height (multiple of 16, default 864).")
    parser.add_argument("--fps", type=int, default=24, help="Target FPS (default 24).")
    parser.add_argument("--ref-max-side", type=int, default=1280, help="Max side length for reference PNG.")
    args = parser.parse_args()

    if not shutil.which("ffmpeg"):
        print("错误：未找到 ffmpeg，请先安装 ffmpeg 并加入 PATH。", file=sys.stderr)
        return 2

    out_dir = Path(args.out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    frames = args.frames if args.frames is not None else h3_frame_count(args.duration, args.fps)
    out_video = out_dir / f"src_{args.width}x{args.height}_{args.fps}fps_{frames}f_mute.mp4"
    out_ref = out_dir / "ref_grey.png"

    prep_video(Path(args.video).expanduser().resolve(), out_video, args.width, args.height, frames, args.fps, args.start)
    prep_ref_image(Path(args.ref).expanduser().resolve(), out_ref, args.ref_max_side)

    print(f"预处理完成：")
    print(f"  源视频 : {out_video} ({args.width}x{args.height}, {args.fps} fps, {frames} 帧, 静音)")
    print(f"  参考图 : {out_ref} (已规范为 #808080 中性灰底 RGB PNG)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
