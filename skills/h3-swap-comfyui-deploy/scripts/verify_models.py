#!/usr/bin/env python3
"""Verify MiniMax H3 model files against assets/models.json and print download commands."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any


def sha256_file(path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def format_gb(num_bytes: int) -> str:
    return f"{num_bytes / (1024.0 ** 3):.2f} GB"


def main() -> int:
    default_manifest = Path(__file__).resolve().parent.parent / "assets" / "models.json"
    parser = argparse.ArgumentParser(description="Verify H3 ComfyUI model weights & generate download commands.")
    parser.add_argument("--comfy-dir", required=True, help="Path to ComfyUI root directory.")
    parser.add_argument("--manifest", default=str(default_manifest), help="Path to assets/models.json.")
    parser.add_argument("--tier", choices=["12gb", "16gb", "24gb", "all"], default="16gb", help="Hardware tier.")
    parser.add_argument("--verify-sha256", action="store_true", help="Compute full SHA-256 (slower on 20GB+ files).")
    parser.add_argument("--print-commands", action="store_true", help="Print curl download commands for missing files.")
    parser.add_argument("--mirror", action="store_true", help="Rewrite huggingface.co URLs to hf-mirror.com in commands.")
    parser.add_argument("--json", action="store_true", help="Output JSON report.")
    args = parser.parse_args()

    manifest_path = Path(args.manifest).expanduser().resolve()
    comfy_dir = Path(args.comfy_dir).expanduser().resolve()
    data = json.loads(manifest_path.read_text(encoding="utf-8"))

    if args.tier == "all":
        selected = data["files"]
    else:
        rec_ids = set(data["tiers"][args.tier]["recommended_ids"])
        selected = [f for f in data["files"] if f["id"] in rec_ids]

    results: list[dict[str, Any]] = []
    missing_or_bad: list[dict[str, Any]] = []
    total_bytes = 0

    for item in selected:
        dest = comfy_dir / item["destination_relative_to_comfyui"]
        expected_size = item["size_bytes"]
        expected_sha = (item.get("sha256") or "").lower()
        total_bytes += expected_size

        status = "OK"
        actual_size = None
        actual_sha = None
        detail = ""

        if not dest.is_file():
            status = "MISSING"
            detail = "文件不存在"
        else:
            actual_size = dest.stat().st_size
            if actual_size != expected_size:
                status = "SIZE_MISMATCH"
                detail = f"大小不符: 实际 {actual_size} != 期望 {expected_size}"
            elif args.verify_sha256 and expected_sha:
                actual_sha = sha256_file(dest).lower()
                if actual_sha != expected_sha:
                    status = "SHA256_MISMATCH"
                    detail = f"SHA-256 不符: 实际 {actual_sha[:12]}... != 期望 {expected_sha[:12]}..."

        entry = {
            "id": item["id"],
            "name": item["name"],
            "dest": str(dest),
            "status": status,
            "expected_bytes": expected_size,
            "actual_bytes": actual_size,
            "expected_sha256": expected_sha,
            "actual_sha256": actual_sha,
            "url": item["url"],
            "detail": detail,
        }
        results.append(entry)
        if status != "OK":
            missing_or_bad.append(entry)

    if args.json:
        print(
            json.dumps(
                {
                    "tier": args.tier,
                    "comfy_dir": str(comfy_dir),
                    "total_expected_gb": round(total_bytes / (1024.0 ** 3), 2),
                    "all_ok": len(missing_or_bad) == 0,
                    "results": results,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if not missing_or_bad else 1

    print(f"=== 模型校验报告 (tier={args.tier}, 合计约 {format_gb(total_bytes)}) ===")
    for r in results:
        tag = f"[{r['status']}]"
        print(f"{tag:17s} {r['name']} ({format_gb(r['expected_bytes'])}) -> {r['dest']}")
        if r["detail"]:
            print(f"                  {r['detail']}")

    if args.print_commands and missing_or_bad:
        print("\n=== 缺失/异常文件下载命令 ===")
        if args.mirror:
            print("# 已启用 hf-mirror 镜像域名（也可设置 HF_ENDPOINT=https://hf-mirror.com）")
        else:
            print("# 如在中国大陆下载较慢，可加 --mirror 参数切换 hf-mirror.com")
        for r in missing_or_bad:
            url = r["url"].replace("https://huggingface.co/", "https://hf-mirror.com/") if args.mirror else r["url"]
            dest = Path(r["dest"])
            print(f'mkdir -p "{dest.parent}" && curl -L -C - -o "{dest}" "{url}"')

    return 0 if not missing_or_bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
