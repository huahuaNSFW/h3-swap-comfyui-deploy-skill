# 模型选型、显存档位与补丁兼容矩阵

来源核对日期：**2026-12-25**（全部精确字节数与 SHA-256 均见 `assets/models.json`）。上游 `main` 分支可能更新，下载前请先核对。

## 一、硬件分档矩阵

| 档位 | 显卡显存 | 建议内存 | 主模型 (`models/diffusion_models/`) | 文本编码器 (`models/text_encoders/`) | 视频 VAE (`models/vae/`) | 合计体积（含音频 VAE + 双 LoRA） |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **12 GB 入门档** | 12 GB | ≥ 32 GB | `minimax_h3_ref2va_pruned_w6a8.safetensors` (15.98 GB) | `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` (15.69 GB) | `minimax_h3_video_vae_int8_convrot.safetensors` (2.81 GB) | **~37.2 GB** |
| **16 GB 均衡档（推荐）** | 16 GB | ≥ 32–48 GB | `minimax_h3_ref2va_pruned_int8_convrot.safetensors` (20.97 GB) | `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` (15.69 GB) | `minimax_h3_video_vae_int8_convrot.safetensors` (2.81 GB) | **~42.2 GB** |
| **24 GB+ 高配档** | 24 GB+ | ≥ 48–64 GB | `minimax_h3_ref2va_pruned_int8_convrot.safetensors` (20.97 GB) | `qwen3vl_32b_minimax_h3_int8_convrot.safetensors` (27.14 GB) | `minimax_h3_video_vae_fp16.safetensors` (5.21 GB) | **~56.0 GB** |

> 通用必选小件：`minimax_h3_audio_vae_fp32.safetensors`（605 MB）、`pika_h3_flex_ref2va_v1_bf16.safetensors`（1.96 GB）、`h3_character_swap_v1.5.safetensors`（155 MB）。
> 磁盘预算：除模型本身体积外，**请至少多留 20 GB** 给 ComfyUI 运行时、下载临时文件、素材与输出视频（即入门/均衡档预留 ≥ 60 GB，高配档预留 ≥ 80 GB）。

### 特殊兼容说明
- `qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors`：Comfy-Org 官方明确说明 **不需要 Blackwell (RTX 50) 显卡**即可运行，是 12–24 GB 显存最省内存的选择。
- `minimax_h3_ref2va_pruned_int8_convrot.safetensors`：Comfy-Org 官方建议配合较新 PyTorch（CUDA 12.8 / 13.0）。若你的旧版 PyTorch 报 INT8 kernel 错误，可改用同仓 `minimax_h3_ref2va_pruned_fp8_scaled.safetensors`（20.96 GB）。

## 二、LoRA 兼容与严格互斥铁律

### 1. 加速补丁（严禁叠加！）
以下加速 LoRA 属于**同一互斥组（`step_distill_accel`）**，一条工作流里**只能开启一个**：
- **默认推荐**：`pika_h3_flex_ref2va_v1_bf16.safetensors`（Comfy-Org 版）或 `pika_h3_flex_ref2va_comfy_bf16.safetensors`（Pika-Labs 原仓版）。两份为同构 BF16 ComfyUI 适配文件，**二选一**即可，权重固定 `1.0`，必须搭配：
  - `KSamplerSelect = lcm`
  - `ManualSigmas = 1.0, 0.972973, 0.923077, 0.8, 0.571429, 0.333333, 0.0`（官方 knots `1000/750/500/250/100/40/0` 叠加 `video shift = 12`）
  - `BasicGuider`（等效 CFG 1.0）
- **不可同时串联**：`MiniMax H3 Turbo 4-step / 8-step`、`DMAD`。把两个步数蒸馏 LoRA 叠在一起会导致画面发糊、动态崩坏或过度饱和。

### 2. 换人补丁（二选一，不叠加）
- **默认推荐（已实测）**：`akatz-ai/MiniMax-H3-Character-Swap-LoRA` → `h3_character_swap_v1.5.safetensors`（155 MB）
  - **保衣换人（只换脸 + 发型）**：权重 `0.75`
  - **整套换装（脸 + 发型 + 衣服全换）**：权重 `0.85`（上游默认可到 `1.0`；过高时若动作发僵则回退到 `0.80–0.85`）
- **可选替代**：`Alissonerdx/Minimax-H3-ComfyUI` → `minimax_h3_character_swap_v1.1_ref2va_fro.safetensors`（80 MB，动态秩 SVD 提取版，作者建议权重 `1.0`）。**不要与 `Swap v1.5` 同时启用。**

### 3. 可选增强补丁（基准验收通过后再试）
- `fal/MiniMax-H3-Realism-People-LoRA`（`h3-realism-people-t2v-i2v-r2v.safetensors`，131 MB）：增强人像真实质感，建议低权重 `0.3–0.5`。
- `MATLOWAI/MiniMax-H3-Motion-Adapter`（`minimax_h3_motion_adapter_pilot_r16.safetensors`，63 MB）：动态微调。
- `Comfy-Org/MiniMax-H3` → `minimax_h3_latent_upscaler_3d_v1_bf16.safetensors`（690 MB）：二段潜空间放大器，5 秒冒烟验收阶段无需下载。

## 三、中国大陆下载提示

若直连 Hugging Face 较慢，可先在终端设置镜像环境变量，再运行 `verify_models.py --print-commands` 给出的 `hf download` 或 `curl` 命令：

```bash
# Linux / macOS
export HF_ENDPOINT=https://hf-mirror.com

# Windows PowerShell
$env:HF_ENDPOINT="https://hf-mirror.com"
```

下载完成后务必运行 `python3 scripts/verify_models.py --comfy-dir <ComfyUI目录> --tier <档位> --verify-sha256` 逐一校验字节数与 SHA-256。
