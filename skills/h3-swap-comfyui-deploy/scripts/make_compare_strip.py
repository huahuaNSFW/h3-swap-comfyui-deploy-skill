#!/usr/bin/env python3
"""Create a side-by-side QA contact sheet: Source | Reference | Output @ t1, t2, ..."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def extract_frame(video: Path, time_sec: float, dst: Path) -> None:
    cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        f"{time_sec:.3f}",
        "-i",
        str(video),
        "-frames:v",
        "1",
        "-q:v",
        "2",
        str(dst),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0 or not dst.is_file():
        raise RuntimeError(f"无法从 {video} 在 {time_sec}s 抽帧：{proc.stderr[-500:]}")


def build_strip_pillow(panels: list[tuple[str, Path]], out_path: Path, panel_height: int) -> None:
    from PIL import Image, ImageDraw  # type: ignore

    header_h = 34
    resized: list[tuple[str, Image.Image]] = []
    for label, p in panels:
        img = Image.open(p).convert("RGB")
        w, h = img.size
        new_w = max(1, int(round(w * (panel_height / float(h)))))
        resized.append((label, img.resize((new_w, panel_height), Image.Resampling.LANCZOS)))

    gap = 8
    total_w = sum(im.size[0] for _, im in resized) + gap * (len(resized) + 1)
    total_h = header_h + panel_height + gap * 2

    canvas = Image.new("RGB", (total_w, total_h), (28, 28, 32))
    draw = ImageDraw.Draw(canvas)

    x = gap
    for label, im in resized:
        draw.text((x + 6, 9), label, fill=(240, 240, 245))
        canvas.paste(im, (x, header_h + gap))
        x += im.size[0] + gap

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=92)


def build_strip_ffmpeg(panels: list[tuple[str, Path]], out_path: Path, panel_height: int) -> None:
    cmd = ["ffmpeg", "-y"]
    for _, p in panels:
        cmd.extend(["-i", str(p)])
    filters = [f"[{i}:v]scale=-2:{panel_height}[v{i}]" for i in range(len(panels))]
    stack_in = "".join(f"[v{i}]" for i in range(len(panels)))
    filters.append(f"{stack_in}hstack=inputs={len(panels)}[out]")
    cmd.extend(["-filter_complex", ";".join(filters), "-map", "[out]", "-q:v", "2", str(out_path)])
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg 拼接失败：{proc.stderr[-500:]}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build side-by-side frame comparison strip for H3 swap QA.")
    parser.add_argument("--source", required=True, help="Prepared source video path.")
    parser.add_argument("--ref", required=True, help="Reference portrait image path.")
    parser.add_argument("--output", required=True, help="Generated output video path.")
    parser.add_argument("--times", default="1.0,2.5,4.0", help="Comma-separated timestamps in seconds (e.g. 1.0,2.5,4.0).")
    parser.add_argument("--source-time", type=float, default=None, help="Timestamp for source panel (defaults to first --times).")
    parser.add_argument("--height", type=int, default=540, help="Panel height in pixels (default 540).")
    parser.add_argument("--out", required=True, help="Output JPG/PNG path.")
    args = parser.parse_args()

    if not shutil.which("ffmpeg"):
        print("错误：未找到 ffmpeg。", file=sys.stderr)
        return 2

    times = [float(t.strip()) for t in args.times.split(",") if t.strip()]
    if not times:
        print("错误：--times 至少需要一个时间点。", file=sys.stderr)
        return 2

    src_time = args.source_time if args.source_time is not None else times[0]
    src_video = Path(args.source).expanduser().resolve()
    ref_img = Path(args.ref).expanduser().resolve()
    out_video = Path(args.output).expanduser().resolve()
    out_path = Path(args.out).expanduser().resolve()

    with tempfile.TemporaryDirectory(prefix="h3_cmp_") as tmp:
        tmp_dir = Path(tmp)
        panels: list[tuple[str, Path]] = []

        src_frame = tmp_dir / "src.png"
        extract_frame(src_video, src_time, src_frame)
        panels.append((f"Source {src_time:.1f}s", src_frame))
        panels.append(("Reference", ref_img))

        for idx, t in enumerate(times):
            f = tmp_dir / f"out_{idx}.png"
            extract_frame(out_video, t, f)
            panels.append((f"Output {t:.1f}s", f))

        try:
            build_strip_pillow(panels, out_path, args.height)
        except ImportError:
            build_strip_ffmpeg(panels, out_path, args.height)

    print(f"抽帧对比图已生成：{out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
