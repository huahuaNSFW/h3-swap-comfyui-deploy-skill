# 智能体断点交接协议（`workspace_state.json`）

当一个本机智能体完成部分步骤（例如完成环境探测和模型下载）后暂停，另一个智能体接手时，**应先读取工作目录中的 `workspace_state.json`**，避免重复下载 40 GB 模型或丢失已经验收通过的种子、权重与提示词。

## 标准 Schema

```json
{
  "schema_version": "1.0",
  "updated_at": "2026-12-25T22:30:00+08:00",
  "stage": "smoke_5s_passed",
  "env": {
    "os": "Windows 11",
    "gpu": "NVIDIA GeForce RTX 4080",
    "vram_gb": 16.0,
    "ram_gb": 64.0,
    "tier": "16gb",
    "comfyui_dir": "/path/to/ComfyUI",
    "comfyui_server": "http://127.0.0.1:8188",
    "comfyui_version_ok": true
  },
  "models": {
    "verified_tier": "16gb",
    "all_required_sha256_ok": true,
    "base_model": "minimax_h3_ref2va_pruned_int8_convrot.safetensors",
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
  "notes": [
    "5s smoke test passed at 480x864; ready to extend to 10s (243 frames)."
  ]
}
```

## `stage` 阶段枚举

1. `probed`：已完成硬件探测与档位选择。
2. `comfyui_ready`：ComfyUI 已安装/核对并确认包含原生 H3 节点。
3. `models_verified`：所选档位全部必需模型已通过体积与 SHA-256 校验。
4. `media_prepared`：源视频与参考图已通过 `prep_media.py` 预处理。
5. `smoke_5s_passed`：5 秒（124 帧）测试已真实出片并通过 `make_compare_strip.py` 抽帧验收。
6. `extended_10s_passed`：10 秒（243 帧）扩展测试已通过。

## 接手智能体必做动作

- 读取 `workspace_state.json` 后，不要重跑已达标的模型下载；仅用 `verify_models.py` 做快速存在性复查即可。
- 严禁在未记录 `notes` 的情况下悄悄修改 `accel_lora` 或同时叠加多个加速补丁。
