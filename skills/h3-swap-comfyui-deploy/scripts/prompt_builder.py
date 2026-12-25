#!/usr/bin/env python3
"""Render a 6-section MiniMax H3 character-swap / outfit-swap prompt from templates."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TEMPLATE_MAP = {
    "face_hair": "face_hair_swap.txt",
    "full_outfit": "full_outfit_swap.txt",
    "two_person": "two_person_target.txt",
}


def main() -> int:
    tpl_dir = Path(__file__).resolve().parent.parent / "assets" / "prompt-templates"
    parser = argparse.ArgumentParser(description="Build a 6-section MiniMax H3 Ref2VA swap prompt.")
    parser.add_argument("--mode", choices=sorted(TEMPLATE_MAP.keys()), default="full_outfit", help="Prompt template mode.")
    parser.add_argument("--json-input", default=None, help="Optional JSON file providing template fields.")
    parser.add_argument("--subject-desc", default="", help="Detailed appearance (+ outfit for full_outfit) of <Subject 1>.")
    parser.add_argument("--source-scene", default="", help="Concrete scene, lighting, and framing description from <Video 1>.")
    parser.add_argument("--source-motion", default="", help="Subject posture and motion from <Video 1>.")
    parser.add_argument("--keep-outfit", default="", help="Original outfit to keep (face_hair mode).")
    parser.add_argument("--exclude-source", default="", help="Original features/outfit/accessories to explicitly exclude.")
    parser.add_argument("--lighting-match", default="服装褶皱自然承接原视频环境光线与阴影", help="How new outfit integrates into source lighting.")
    parser.add_argument("--target-selector", default="", help="Position + appearance + action triad locking the target (two_person mode).")
    parser.add_argument("--other-person-desc", default="", help="Description of the untouched person (two_person mode).")
    parser.add_argument("--soundscape", default="安静的室内环境底噪与轻微衣料摩擦声。", help="Overall soundscape line.")
    parser.add_argument("--out", default=None, help="Optional output file path; prints to stdout if omitted.")
    args = parser.parse_args()

    values = {
        "SUBJECT_DESC": args.subject_desc,
        "SOURCE_SCENE": args.source_scene,
        "SOURCE_MOTION": args.source_motion,
        "KEEP_OUTFIT": args.keep_outfit,
        "EXCLUDE_SOURCE": args.exclude_source,
        "LIGHTING_MATCH": args.lighting_match,
        "TARGET_SELECTOR": args.target_selector,
        "OTHER_PERSON_DESC": args.other_person_desc,
        "SOUNDSCAPE": args.soundscape,
    }

    if args.json_input:
        loaded = json.loads(Path(args.json_input).expanduser().read_text(encoding="utf-8"))
        for k, v in loaded.items():
            key = k.upper()
            if key in values and v:
                values[key] = str(v)

    tpl_path = tpl_dir / TEMPLATE_MAP[args.mode]
    text = tpl_path.read_text(encoding="utf-8")

    needed = sorted(set(re.findall(r"\{\{([A-Z0-9_]+)\}\}", text)))
    missing = [k for k in needed if not values.get(k, "").strip()]
    if missing:
        print(f"错误：模式 {args.mode} 缺少必填字段：{', '.join(missing)}", file=sys.stderr)
        return 2

    for k in needed:
        text = text.replace("{{" + k + "}}", values[k].strip())

    # Sanity check required H3 tags & headers
    for token in ("subject_definitions:", "summary:", "retention_analysis:", "detailed_description:", "<Picture 1>", "<Video 1>", "<Subject 1>"):
        if token not in text:
            print(f"警告：生成的提示词缺少关键标记 {token}", file=sys.stderr)

    if args.out:
        out_path = Path(args.out).expanduser().resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"提示词已写入：{out_path}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
