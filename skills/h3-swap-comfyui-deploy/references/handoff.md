# 智能体断点交接协议（`workspace_state.json`）

当一个本机智能体完成部分步骤（例如完成环境探测和模型下载）后暂停，另一个智能体接手时，**应先读取工作目录中的 `workspace_state.json`**，避免重复下载 40 GB 模型或丢失已经验收通过的种子、权重与提示词。若文件里已有 `performance_profile`，也必须先读本机已经锁定的日常档、画质上限和红线，**不要让用户把同一档再摸一遍**。

## 标准 Schema

```json
{
  "schema_version": "1.1",
  "updated_at": "2026-12-26T12:00:00+08:00",
  "stage": "performance_profiled",
  "env": {
    "os": "Windows 11",
    "gpu": "NVIDIA GeForce RTX 3060",
    "vram_gb": 12.0,
    "ram_gb": 32.0,
    "tier": "12gb",
    "comfyui_dir": "/path/to/ComfyUI",
    "comfyui_server": "http://127.0.0.1:8188",
    "comfyui_version_ok": true
  },
  "models": {
    "verified_tier": "12gb",
    "all_required_sha256_ok": true,
    "base_model": "minimax_h3_ref2va_pruned_w6a8.safetensors",
    "text_encoder": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
    "video_vae": "minimax_h3_video_vae_int8_convrot.safetensors",
    "audio_vae": "minimax_h3_audio_vae_fp32.safetensors",
    "accel_lora": "pika_h3_flex_ref2va_v1_bf16.safetensors",
    "swap_lora": "h3_character_swap_v1.5.safetensors"
  },
  "last_run": {
    "mode": "full_outfit",
    "source_video": "./work/prep/src_480x864_24fps_124f_mute.mp4",
    "ref_image": "./work/prep/ref_grey.png",
    "prompt_file": "./work/prompt_5s_outfit.txt",
    "width": 480,
    "height": 864,
    "frames": 124,
    "seed": 1489,
    "accel_strength": 1.0,
    "swap_strength": 0.85,
    "output_video": "./work/out_5s.mp4",
    "compare_strip": "./work/compare_5s.jpg",
    "qa_passed": true
  },
  "performance_profile": {
    "daily_sweet_spot": {
      "label": "L0_daily",
      "resolution": "480x864",
      "frames": 124,
      "latent_upscale": false,
      "elapsed_sec": 339,
      "notes": "稳、快，适合高频测动作、换穿搭和批量分段。"
    },
    "quality_ceiling": {
      "label": "L1_latent_upscale",
      "resolution": "736x1312",
      "frames": 124,
      "latent_upscale": true,
      "elapsed_sec": 420,
      "close_memory_hogs_first": true,
      "notes": "重要成品再用；跑前先关掉占内存的浏览器或剪辑软件。"
    },
    "hard_limits": [
      "10s_243f_rejected: min_free_ram_gb dropped below 3.0; locked to 5s segments",
      "external_4k_upscale_not_attempted: 32GB RAM headroom insufficient"
    ],
    "benchmark_runs": [
      {
        "label": "L0_golden_demo",
        "resolution": "480x864",
        "frames": 124,
        "elapsed_sec": 339,
        "peak_vram_mb": 11533,
        "min_free_ram_gb": 5.3,
        "verdict": "pass"
      },
      {
        "label": "L1_latent_upscale",
        "resolution": "736x1312",
        "frames": 124,
        "elapsed_sec": 420,
        "peak_vram_mb": 11840,
        "min_free_ram_gb": 3.8,
        "verdict": "pass"
      },
      {
        "label": "L2_10s",
        "resolution": "480x864",
        "frames": 243,
        "elapsed_sec": 910,
        "peak_vram_mb": 11902,
        "min_free_ram_gb": 2.4,
        "verdict": "fail_redline_ram"
      }
    ]
  },
  "notes": [
    "5s smoke test passed at 480x864.",
    "Local ladder locked daily_sweet_spot to 480x864 / 124f; 10s hit RAM redline."
  ]
}
```

上面示例里的耗时、显存和内存数字只用来说明字段怎么填。每台机器必须写入**本机实测值**，不能把示例数字或另一台电脑的经验直接抄进去。摸顶方法见 [`tuning-and-expansion.md`](tuning-and-expansion.md)。

## `performance_profile` 字段说明

| 字段 | 含义 |
| :--- | :--- |
| `daily_sweet_spot` | 日常主力档：稳、快、不明显卡住其他日常软件。至少写清 `resolution`、`frames`、是否启用潜空间超分、实测 `elapsed_sec`。 |
| `quality_ceiling` | 画质上限档：重要成品 / 发布稿专用。除规格与实测耗时外，写明是否需要提前关掉占内存软件。 |
| `hard_limits` | 本机已验证不可越过的配置列表。后来的智能体看到后应直接遵守，不要再拿用户时间去撞同一条红线。 |
| `benchmark_runs` | 每一档原始实测。每条至少包含 `label`、`resolution`、`frames`、`elapsed_sec`、`peak_vram_mb`、`min_free_ram_gb`、`verdict`。 |

`verdict` 建议使用：`pass`、`fail_redline_ram`、`fail_redline_time`、`fail_oom_or_corrupt`、`fail_quality_plateau`、`skipped`。

Phase 1 `golden-demo` 通过后，即使还没做完整阶梯，也应先把 L0 写入 `benchmark_runs`。用户若暂时不摸顶，可只保留 L0，并在 `notes` 里说明。

旧文件若仍是 `schema_version` `1.0` 且没有 `performance_profile`，接手后按实测补写，并把版本更新为 `1.1`。

## `stage` 阶段枚举

1. `probed`：已完成硬件探测与档位选择。
2. `comfyui_ready`：ComfyUI 已安装/核对并确认包含原生 H3 节点。
3. `models_verified`：所选档位全部必需模型已通过体积与 SHA-256 校验。
4. `media_prepared`：源视频与参考图已通过 `prep_media.py` 预处理。
5. `smoke_5s_passed`：5 秒（124 帧）测试已真实出片并通过 `make_compare_strip.py` 抽帧验收。
6. `extended_10s_passed`：10 秒（243 帧）扩展测试已通过。
7. `performance_profiled`：已完成本机性能摸顶，并写入 `daily_sweet_spot`、`quality_ceiling` 与 `hard_limits`。

`extended_10s_passed` 不是必经阶段。若 10 秒碰到红线，应锁定 5 秒分段，仍可进入 `performance_profiled`。

## 接手智能体必做动作

- 读取 `workspace_state.json` 后，不要重跑已达标的模型下载；仅用 `verify_models.py` 做快速存在性复查即可。
- 若已有 `performance_profile.benchmark_runs`，先复用其中的 L0 与已通过档位；只有用户明确要求、或硬件/后台负载发生明显变化时，才重测。
- 严禁在未记录 `notes` 的情况下悄悄修改 `accel_lora` 或同时叠加多个加速补丁。
- 严禁无视 `hard_limits` 再次尝试已经失败的 10 秒、高分辨率一阶段硬拉、4K 外部超分或更高精度权重。
