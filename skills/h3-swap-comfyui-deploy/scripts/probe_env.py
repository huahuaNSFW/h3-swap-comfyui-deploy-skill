#!/usr/bin/env python3
"""Cross-platform environment probe for ComfyUI MiniMax H3 Character Swap deployment.

Stdlib-only. Checks OS, NVIDIA GPU/VRAM, system RAM, free disk space,
Python/PyTorch/CUDA runtime, ffmpeg/ffprobe, and candidate ComfyUI directories.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def run_cmd(cmd: list[str], timeout: int = 10) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as exc:
        return -1, "", str(exc)


def probe_gpus() -> list[dict[str, Any]]:
    if not shutil.which("nvidia-smi"):
        return []
    rc, out, _ = run_cmd(
        [
            "nvidia-smi",
            "--query-gpu=name,memory.total,memory.free,driver_version",
            "--format=csv,noheader,nounits",
        ]
    )
    if rc != 0 or not out:
        return []
    gpus: list[dict[str, Any]] = []
    for line in out.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 4:
            continue
        try:
            total_mb = float(parts[1])
            free_mb = float(parts[2])
        except ValueError:
            total_mb, free_mb = 0.0, 0.0
        gpus.append(
            {
                "name": parts[0],
                "vram_total_gb": round(total_mb / 1024.0, 2),
                "vram_free_gb": round(free_mb / 1024.0, 2),
                "driver_version": parts[3],
            }
        )
    return gpus


def probe_ram_gb() -> dict[str, float | None]:
    system = platform.system()
    if system == "Linux":
        try:
            info: dict[str, int] = {}
            with open("/proc/meminfo", "r", encoding="utf-8") as fh:
                for line in fh:
                    if ":" not in line:
                        continue
                    k, v = line.split(":", 1)
                    tokens = v.strip().split()
                    if tokens and tokens[0].isdigit():
                        info[k] = int(tokens[0])
            total = info.get("MemTotal")
            avail = info.get("MemAvailable", info.get("MemFree"))
            return {
                "total_gb": round(total / (1024.0 * 1024.0), 2) if total else None,
                "available_gb": round(avail / (1024.0 * 1024.0), 2) if avail else None,
            }
        except OSError:
            return {"total_gb": None, "available_gb": None}
    if system == "Windows":
        try:
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                gb = 1024.0 ** 3
                return {
                    "total_gb": round(stat.ullTotalPhys / gb, 2),
                    "available_gb": round(stat.ullAvailPhys / gb, 2),
                }
        except Exception:
            pass
    if system == "Darwin":
        rc, out, _ = run_cmd(["sysctl", "-n", "hw.memsize"])
        if rc == 0 and out.isdigit():
            return {"total_gb": round(int(out) / (1024.0 ** 3), 2), "available_gb": None}
    return {"total_gb": None, "available_gb": None}


def probe_torch() -> dict[str, Any]:
    try:
        import torch  # type: ignore

        return {
            "installed": True,
            "version": getattr(torch, "__version__", None),
            "cuda_version": getattr(torch.version, "cuda", None),
            "cuda_available": bool(torch.cuda.is_available()),
            "device_count": int(torch.cuda.device_count()) if torch.cuda.is_available() else 0,
        }
    except Exception:
        return {
            "installed": False,
            "version": None,
            "cuda_version": None,
            "cuda_available": False,
            "device_count": 0,
        }


def find_comfyui_candidates(explicit: str | None) -> list[str]:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    home = Path.home()
    for rel in [
        "ComfyUI",
        "ComfyUI_windows_portable/ComfyUI",
        "Desktop/ComfyUI",
        "AI/ComfyUI",
    ]:
        candidates.append(home / rel)
    if platform.system() == "Windows":
        for drive in ("C:", "D:", "E:"):
            candidates.append(Path(f"{drive}/ComfyUI"))
            candidates.append(Path(f"{drive}/ComfyUI_windows_portable/ComfyUI"))

    found: list[str] = []
    seen: set[str] = set()
    for cand in candidates:
        try:
            if (cand / "main.py").is_file() and (cand / "models").is_dir():
                resolved = str(cand.resolve())
                if resolved not in seen:
                    seen.add(resolved)
                    found.append(resolved)
        except OSError:
            continue
    return found


def recommend_tier(gpus: list[dict[str, Any]], ram_total_gb: float | None, disk_free_gb: float) -> dict[str, Any]:
    warnings: list[str] = []
    if not gpus:
        return {
            "tier": "unsupported",
            "reason": "未检测到 NVIDIA GPU（nvidia-smi 不可用）。MiniMax H3 Ref2VA 强烈建议 NVIDIA 显卡。",
            "warnings": warnings,
        }
    max_vram = max(g["vram_total_gb"] for g in gpus)
    if max_vram >= 23.0:
        tier = "24gb"
        min_disk = 80.0
    elif max_vram >= 15.0:
        tier = "16gb"
        min_disk = 60.0
    elif max_vram >= 11.0:
        tier = "12gb"
        min_disk = 60.0
    else:
        tier = "insufficient_vram"
        min_disk = 60.0
        warnings.append(f"最大显存仅 {max_vram} GB，低于 12 GB 最低建议档位，极易 OOM。")

    if ram_total_gb is not None and ram_total_gb < 30.0:
        warnings.append(f"系统内存为 {ram_total_gb} GB，低于 32 GB 建议值，卸载阶段可能出现严重卡顿。")
    if disk_free_gb < min_disk:
        warnings.append(f"目标路径剩余磁盘仅 {disk_free_gb} GB，建议至少预留 {int(min_disk)} GB。")

    return {
        "tier": tier,
        "max_vram_gb": max_vram,
        "recommended_min_disk_gb": min_disk,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe local hardware and ComfyUI environment for H3 swap.")
    parser.add_argument("--path", default=".", help="Directory on target disk to measure free space.")
    parser.add_argument("--comfy-dir", default=None, help="Optional explicit ComfyUI directory to check.")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON only.")
    args = parser.parse_args()

    target_path = Path(args.path).expanduser().resolve()
    disk = shutil.disk_usage(target_path)
    disk_free_gb = round(disk.free / (1024.0 ** 3), 2)
    disk_total_gb = round(disk.total / (1024.0 ** 3), 2)

    gpus = probe_gpus()
    ram = probe_ram_gb()
    torch_info = probe_torch()
    ffmpeg_path = shutil.which("ffmpeg")
    ffprobe_path = shutil.which("ffprobe")
    comfy_candidates = find_comfyui_candidates(args.comfy_dir)
    rec = recommend_tier(gpus, ram["total_gb"], disk_free_gb)

    report = {
        "os": platform.platform(),
        "system": platform.system(),
        "arch": platform.machine(),
        "python": sys.version.split()[0],
        "gpus": gpus,
        "ram": ram,
        "disk": {
            "checked_path": str(target_path),
            "total_gb": disk_total_gb,
            "free_gb": disk_free_gb,
        },
        "torch": torch_info,
        "tools": {
            "ffmpeg": ffmpeg_path,
            "ffprobe": ffprobe_path,
        },
        "comfyui_candidates": comfy_candidates,
        "recommendation": rec,
    }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    print("=== MiniMax H3 ComfyUI 环境自检 ===")
    print(f"系统 / 架构 : {report['os']} ({report['arch']})")
    print(f"Python      : {report['python']}")
    if gpus:
        for idx, gpu in enumerate(gpus):
            print(
                f"GPU [{idx}]     : {gpu['name']} | VRAM {gpu['vram_total_gb']} GB "
                f"(可用 {gpu['vram_free_gb']} GB) | 驱动 {gpu['driver_version']}"
            )
    else:
        print("GPU         : 未检测到 NVIDIA GPU (nvidia-smi 不可用)")
    print(f"系统内存    : 总计 {ram['total_gb']} GB / 可用 {ram['available_gb']} GB")
    print(f"磁盘剩余    : {disk_free_gb} GB / {disk_total_gb} GB ({target_path})")
    print(
        f"PyTorch     : installed={torch_info['installed']} version={torch_info['version']} "
        f"cuda={torch_info['cuda_version']} available={torch_info['cuda_available']}"
    )
    print(f"ffmpeg      : {ffmpeg_path or '缺失 (请安装 ffmpeg)'}")
    print(f"ComfyUI 扫描: {comfy_candidates or '未在常见路径发现'}")
    print(f"推荐档位    : {rec['tier']}")
    for warn in rec["warnings"]:
        print(f"[提示] {warn}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
