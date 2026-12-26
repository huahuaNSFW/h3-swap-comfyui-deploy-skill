#!/usr/bin/env python3
"""Upload media, patch workflow-api.json, submit to ComfyUI /prompt, poll /history, and download output MP4.

Stdlib-only. Supports --dry-run to validate workflow patching without contacting ComfyUI.

Use --golden-demo to run the built-in beginner pack in assets/golden-demo/ with zero manual
asset or prompt flags (locked settings come from assets/golden-demo/demo_config.json).
"""

from __future__ import annotations

import argparse
import copy
import json
import mimetypes
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any


def upload_to_comfy(server: str, file_path: Path, subfolder: str = "") -> str:
    boundary = f"----H3SwapBoundary{uuid.uuid4().hex}"
    mime = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    file_bytes = file_path.read_bytes()

    parts: list[bytes] = []
    parts.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="image"; filename="{file_path.name}"\r\n'
        f"Content-Type: {mime}\r\n\r\n".encode("utf-8")
        + file_bytes
        + b"\r\n"
    )
    parts.append(
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="overwrite"\r\n\r\ntrue\r\n'.encode("utf-8")
    )
    if subfolder:
        parts.append(
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="subfolder"\r\n\r\n{subfolder}\r\n'.encode("utf-8")
        )
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)

    req = urllib.request.Request(
        f"{server.rstrip('/')}/upload/image",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    name = payload.get("name")
    sub = payload.get("subfolder") or ""
    return f"{sub}/{name}" if sub else str(name)


def patch_workflow(
    workflow: dict[str, Any],
    *,
    ref_name: str,
    video_name: str,
    prompt_text: str,
    width: int,
    height: int,
    frames: int,
    seed: int,
    swap_strength: float,
    accel_strength: float,
    base_model: str | None,
    text_encoder: str | None,
    video_vae: str | None,
    accel_lora: str | None,
    swap_lora: str | None,
    filename_prefix: str | None,
) -> dict[str, Any]:
    wf = copy.deepcopy(workflow)
    patched: set[str] = set()

    for node_id, node in wf.items():
        ctype = node.get("class_type")
        inputs = node.setdefault("inputs", {})
        title = (node.get("_meta") or {}).get("title", "").lower()

        if ctype == "UNETLoader" and base_model:
            inputs["unet_name"] = base_model
            patched.add("base_model")
        elif ctype == "CLIPLoader" and text_encoder:
            inputs["clip_name"] = text_encoder
            patched.add("text_encoder")
        elif ctype == "VAELoader" and video_vae and "video" in title:
            inputs["vae_name"] = video_vae
            patched.add("video_vae")
        elif ctype == "LoraLoaderModelOnly":
            lname = str(inputs.get("lora_name", "")).lower()
            if "flex" in lname or "pika" in title or "accel" in title:
                if accel_lora:
                    inputs["lora_name"] = accel_lora
                inputs["strength_model"] = accel_strength
                patched.add("accel_lora")
            elif "swap" in lname or "swap" in title:
                if swap_lora:
                    inputs["lora_name"] = swap_lora
                inputs["strength_model"] = swap_strength
                patched.add("swap_lora")
        elif ctype == "LoadImage":
            inputs["image"] = ref_name
            patched.add("ref_image")
        elif ctype == "LoadVideo":
            inputs["file"] = video_name
            patched.add("source_video")
        elif ctype == "MiniMaxH3ReferenceToVideo":
            inputs["prompt"] = prompt_text
            inputs["width"] = width
            inputs["height"] = height
            inputs["length"] = frames
            patched.add("h3_conditioning")
        elif ctype == "RandomNoise":
            inputs["noise_seed"] = seed
            patched.add("seed")
        elif ctype == "SaveVideo" and filename_prefix:
            inputs["filename_prefix"] = filename_prefix
            patched.add("filename_prefix")

    required_keys = {"ref_image", "source_video", "h3_conditioning", "seed", "swap_lora", "accel_lora"}
    missing = required_keys - patched
    if missing:
        raise ValueError(f"工作流补丁不完整，未匹配到节点：{sorted(missing)}")
    return wf


def queue_and_wait(server: str, wf: dict[str, Any], poll_interval: float, timeout_sec: float) -> dict[str, Any]:
    client_id = uuid.uuid4().hex
    req = urllib.request.Request(
        f"{server.rstrip('/')}/prompt",
        data=json.dumps({"prompt": wf, "client_id": client_id}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        queued = json.loads(resp.read().decode("utf-8"))
    prompt_id = queued["prompt_id"]
    print(f"已提交任务：prompt_id={prompt_id}")

    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        time.sleep(poll_interval)
        with urllib.request.urlopen(f"{server.rstrip('/')}/history/{prompt_id}", timeout=30) as resp:
            hist = json.loads(resp.read().decode("utf-8"))
        if prompt_id in hist:
            return hist[prompt_id]
    raise TimeoutError(f"轮询超时（>{timeout_sec}s），任务仍在队列或执行中：prompt_id={prompt_id}。请勿立即重复提交，先查 /queue。")


def download_first_video(server: str, history_entry: dict[str, Any], out_path: Path) -> Path:
    outputs = history_entry.get("outputs") or {}
    for node_out in outputs.values():
        for bucket in ("videos", "gifs", "images"):
            items = node_out.get(bucket) or []
            for item in items:
                fname = item.get("filename")
                if not fname:
                    continue
                if fname.lower().endswith((".mp4", ".webm", ".mov")):
                    qs = urllib.parse.urlencode(
                        {
                            "filename": fname,
                            "subfolder": item.get("subfolder", ""),
                            "type": item.get("type", "output"),
                        }
                    )
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    with urllib.request.urlopen(f"{server.rstrip('/')}/view?{qs}", timeout=120) as resp:
                        out_path.write_bytes(resp.read())
                    return out_path
    raise RuntimeError("任务已完成，但 history.outputs 中未找到 MP4/WebM 输出文件。")


def main() -> int:
    default_wf = Path(__file__).resolve().parent.parent / "assets" / "workflow-api.json"
    parser = argparse.ArgumentParser(description="Run MiniMax H3 Character Swap via ComfyUI API.")
    parser.add_argument("--server", default="http://127.0.0.1:8188", help="ComfyUI server URL.")
    parser.add_argument("--workflow", default=str(default_wf), help="Path to workflow-api.json.")
    parser.add_argument("--ref", default=None, help="Local reference portrait PNG/JPG path (required unless --golden-demo).")
    parser.add_argument("--video", default=None, help="Local prepared source video MP4 path (required unless --golden-demo).")
    parser.add_argument("--prompt-file", default=None, help="Path to 6-section prompt text file (required unless --golden-demo).")
    parser.add_argument(
        "--golden-demo",
        action="store_true",
        help="Run the built-in beginner pack assets/golden-demo/ (ref, 5s video, prompt, locked settings).",
    )
    parser.add_argument(
        "--golden-demo-dir",
        default=str(Path(__file__).resolve().parent.parent / "assets" / "golden-demo"),
        help="Directory of the built-in golden demo pack.",
    )
    parser.add_argument("--width", type=int, default=480, help="Output width (multiple of 16).")
    parser.add_argument("--height", type=int, default=864, help="Output height (multiple of 16).")
    parser.add_argument("--frames", type=int, default=124, help="Frame count (124=5s, 243=10s).")
    parser.add_argument("--seed", type=int, default=1489, help="Fixed random seed.")
    parser.add_argument("--swap-strength", type=float, default=0.85, help="Swap v1.5 strength (0.75 face+hair / 0.85 outfit).")
    parser.add_argument("--accel-strength", type=float, default=1.0, help="Pika H3 Flex strength (default 1.0).")
    parser.add_argument("--base-model", default=None, help="Optional override for UNETLoader filename.")
    parser.add_argument("--text-encoder", default=None, help="Optional override for CLIPLoader filename.")
    parser.add_argument("--video-vae", default=None, help="Optional override for Video VAELoader filename.")
    parser.add_argument("--accel-lora", default=None, help="Optional override for Pika Flex LoRA filename.")
    parser.add_argument("--swap-lora", default=None, help="Optional override for Swap LoRA filename.")
    parser.add_argument("--prefix", default="video/H3_Swap_v1.5_Flex", help="SaveVideo filename_prefix.")
    parser.add_argument("--out", default="./out_h3_swap.mp4", help="Local destination path for downloaded MP4.")
    parser.add_argument("--poll-interval", type=float, default=5.0, help="Polling interval in seconds.")
    parser.add_argument("--timeout", type=float, default=1800.0, help="Max wait time in seconds.")
    parser.add_argument("--dry-run", action="store_true", help="Patch workflow and validate without contacting ComfyUI.")
    parser.add_argument("--dump-patched", default=None, help="Optional path to write patched API JSON.")
    args = parser.parse_args()

    if args.golden_demo:
        golden_dir = Path(args.golden_demo_dir).expanduser().resolve()
        cfg_path = golden_dir / "demo_config.json"
        if not cfg_path.is_file():
            print(f"错误：找不到新手保底包配置 {cfg_path}", file=sys.stderr)
            return 2
        golden = json.loads(cfg_path.read_text(encoding="utf-8"))
        g_assets = golden.get("assets", {})
        g_params = golden.get("locked_parameters", {})
        args.ref = str(golden_dir / g_assets.get("reference_image", "demo_ref.jpg"))
        args.video = str(golden_dir / g_assets.get("source_video", "demo_source_5s.mp4"))
        args.prompt_file = str(golden_dir / g_assets.get("prompt_file", "demo_prompt.txt"))
        args.width = int(g_params.get("width", 480))
        args.height = int(g_params.get("height", 864))
        args.frames = int(g_params.get("frames", 124))
        args.seed = int(g_params.get("seed", 1489))
        args.swap_strength = float(g_params.get("swap_strength", 0.85))
        args.accel_strength = float(g_params.get("accel_strength", 1.0))
        if args.out == "./out_h3_swap.mp4":
            args.out = "./golden_demo_out.mp4"
        bench = golden.get("benchmark", {})
        print(
            "[GOLDEN-DEMO] 新手保底首通：使用仓库自带参考图、5 秒源视频、固定提示词与锁定参数，"
            "无需准备任何自己的素材。"
        )
        print(
            f"[GOLDEN-DEMO] ref={args.ref} | video={args.video} | prompt={args.prompt_file} | "
            f"{args.width}x{args.height}x{args.frames}f | seed={args.seed} | "
            f"swap={args.swap_strength} | accel={args.accel_strength}"
        )
        if bench:
            print(
                f"[GOLDEN-DEMO] 参考基准：{bench.get('hardware', '')} 实测 {bench.get('render_seconds', '?')} 秒"
                f"（{bench.get('render_human', '')}），{bench.get('runtime', '')}。"
            )
        print(
            "[GOLDEN-DEMO] 出片后请与 "
            + str(golden_dir / g_assets.get("expected_compare", "expected_compare.jpg"))
            + " 对照：脸、齐刘海长黑直发、酒红色高领毛衣与黑色百褶裙应整体换成参考图人物，"
            "背景与舞蹈动作保持原视频。"
        )
    else:
        missing_args = [n for n, v in (("--ref", args.ref), ("--video", args.video), ("--prompt-file", args.prompt_file)) if not v]
        if missing_args:
            parser.error("缺少参数：" + ", ".join(missing_args) + "（或使用 --golden-demo 跑内置新手保底包）")

    wf_raw = json.loads(Path(args.workflow).expanduser().read_text(encoding="utf-8"))
    prompt_text = Path(args.prompt_file).expanduser().read_text(encoding="utf-8").strip()
    ref_path = Path(args.ref).expanduser().resolve()
    vid_path = Path(args.video).expanduser().resolve()

    if not args.dry_run:
        if not ref_path.is_file() or not vid_path.is_file():
            print("错误：--ref 或 --video 文件不存在。", file=sys.stderr)
            return 2
        ref_name = upload_to_comfy(args.server, ref_path)
        video_name = upload_to_comfy(args.server, vid_path)
    else:
        ref_name = ref_path.name
        video_name = vid_path.name

    patched = patch_workflow(
        wf_raw,
        ref_name=ref_name,
        video_name=video_name,
        prompt_text=prompt_text,
        width=args.width,
        height=args.height,
        frames=args.frames,
        seed=args.seed,
        swap_strength=args.swap_strength,
        accel_strength=args.accel_strength,
        base_model=args.base_model,
        text_encoder=args.text_encoder,
        video_vae=args.video_vae,
        accel_lora=args.accel_lora,
        swap_lora=args.swap_lora,
        filename_prefix=args.prefix,
    )

    if args.dump_patched:
        Path(args.dump_patched).expanduser().write_text(
            json.dumps(patched, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    if args.dry_run:
        print(
            f"[DRY-RUN OK] 已校验工作流补丁：{len(patched)} 个节点 | "
            f"ref={ref_name} | video={video_name} | {args.width}x{args.height}x{args.frames}f | "
            f"seed={args.seed} | swap={args.swap_strength} | accel={args.accel_strength}"
        )
        return 0

    entry = queue_and_wait(args.server, patched, args.poll_interval, args.timeout)
    saved = download_first_video(args.server, entry, Path(args.out).expanduser().resolve())
    print(f"渲染完成，已下载成片：{saved}")
    if args.golden_demo:
        print(
            "[GOLDEN-DEMO] 请用 scripts/make_compare_strip.py 生成抽帧对比图，并与 assets/golden-demo/expected_compare.jpg 对照验收；"
            "对照一致即说明环境、模型与节点正常，然后再换成你自己的素材。"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
