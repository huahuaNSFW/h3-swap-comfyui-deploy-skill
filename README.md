# H3 Character Swap ComfyUI Deploy Skill

让本机 AI 智能体（Codex / Claude Code / Cursor 等）帮助用户从零部署并运行 **ComfyUI 原生 MiniMax H3 换人 / 换装（Ref2VA）工作流**：自检显卡与内存、核对兼容 ComfyUI 版本、按硬件档位下载并校验公开权重、预处理参考图与源视频、组装 H3 六段式提示词、跑通 5 秒验收测试并生成抽帧对比图。

100% 开源独立方案：仅使用 **ComfyUI 原生节点** 与 **公开 Hugging Face 权重**，无需任何闭源壳程序、不绑定特定桌面客户端、不包含模型权重或 Python 运行时。安装本 Skill 本身不会改动你的本地环境。

## 给 AI 使用

把本仓库的 [`skills/h3-swap-comfyui-deploy`](skills/h3-swap-comfyui-deploy) 整个文件夹放进你的本地智能体 Skill 目录（例如 Codex 使用 `~/.codex/skills/`，其他工具按各自规范放置，保持 `SKILL.md`、`agents/`、`assets/`、`scripts/`、`references/` 相对路径不变）。

然后直接把下面这段话发给你的本机智能体：

> 请先读取本仓库的 `skills/h3-swap-comfyui-deploy/SKILL.md`，按步骤自检我的电脑硬件和现有 ComfyUI 环境，按显存档位帮我下载并校验公开模型，预处理素材后先跑通一条 5 秒换人测试并做抽帧对比验收；不要覆盖我已有的环境。

没有 Skill 功能的智能体也可以直接读取 [`SKILL.md`](skills/h3-swap-comfyui-deploy/SKILL.md) 并调用 `scripts/` 下的独立 Python 脚本。需要本机终端、文件读写和联网能力；涉及下载、安装与服务启动时须遵守用户授权。

## 硬件档位一览

MiniMax H3 Ref2VA 属于大参数音视频模型（主模型 + 32B 多模态文本编码器 + 双 VAE），**强烈建议 NVIDIA GPU + 充足系统内存（用于按阶段 offload）**。

| 档位 | 推荐显卡显存 | 建议系统内存 | 推荐权重组合（均为公开权重） | 预计下载体积 | 典型测试规格 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **入门档（12 GB）** | 12 GB VRAM | ≥ 32 GB RAM | `ref2va_pruned_w6a8` + `qwen3vl_nvfp4_awq` + `video_vae_int8` + `audio_vae_fp32` + `Pika H3 Flex` + `Swap v1.5` | ~37.2 GB | `480×864`，5 秒（124 帧） |
| **均衡档（16 GB，默认推荐）** | 16 GB VRAM | ≥ 32–48 GB RAM | `ref2va_pruned_int8_convrot` + `qwen3vl_nvfp4_awq` + `video_vae_int8` + `audio_vae_fp32` + `Pika H3 Flex` + `Swap v1.5` | ~42.2 GB | `480×864`，5 秒 → 10 秒（243 帧） |
| **高配档（24 GB+）** | 24 GB+ VRAM | ≥ 48–64 GB RAM | `ref2va_pruned_int8_convrot`（或 `bf16`）+ `qwen3vl_int8_convrot`（或 `nvfp4_awq`）+ `video_vae_fp16` + `audio_vae_fp32` + `Pika H3 Flex` + `Swap v1.5` | ~44.6–56.0 GB | `480×864` / `768×1344`，5–10 秒 |

> 注意：下载体积不等于显存占用；ComfyUI 运行时会自动按阶段卸载文本编码器与主模型，因此系统可用内存（RAM）与磁盘剩余空间（建议至少预留 **60–80 GB**）同样关键。

## 验证透明度说明

本仓库严格区分「已在本地实测验证过的经验」与「基于公开上游文档/模板组装、尚待在新 ComfyUI 实例实跑验证的部分」，详见 [`references/verification-status.md`](skills/h3-swap-comfyui-deploy/references/verification-status.md)：

| 模块 | 状态 | 说明 |
| :--- | :--- | :--- |
| 全部模型 URL、精确字节数与 SHA-256 | **已实时核验** | 2026-12-25 直接通过 Hugging Face API 核对 |
| 素材预处理规范（24fps、静音、16 倍数、`#808080` 中性灰底） | **已实测验证** | 已在本地 H3 Swap v1.5 + Pika H3 Flex 5 秒 / 10 秒测试中验证 |
| 补丁组合与权重（`Flex 1.0` + `Swap v1.5 0.75/0.85`，严禁叠加同类加速补丁） | **已实测验证** | 已验证保衣换人（0.75）与整套换装（0.85）效果 |
| 六段式提示词填空结构（含 `Exclude` 与 `Instead of` 换装边界） | **已实测验证** | 对齐 `FX-FeiHou` 中文正文规范与 `Alissonerdx` 细节要求 |
| 独立 Python 工具脚本（探测/校验/预处理/对比图/提示词/API 提交） | **已语法与冒烟验证** | 已在本机通过 `py_compile` 与合成素材冒烟测试 |
| ComfyUI 原生 `workflow-ui.json` / `workflow-api.json` 端到端出片 | **待接手 AI 实跑验收** | 节点类名与输入键 100% 取自 Comfy-Org 与 `akatz-ai` 官方公开工作流，尚未在全新 ComfyUI 环境中实际渲染成片 |

## 目录结构

- `skills/h3-swap-comfyui-deploy/SKILL.md`：智能体分步执行手册（自检 → 装环境 → 下模型 → 预处理 → 提示词 → 5 秒验收 → 抽帧对比 → 10 秒扩展 → 交接）。
- `skills/h3-swap-comfyui-deploy/agents/openai.yaml`：智能体平台元数据。
- `skills/h3-swap-comfyui-deploy/assets/models.json`：全套模型清单（URL、目录、字节数、SHA-256、档位）。
- `skills/h3-swap-comfyui-deploy/assets/workflow-ui.json`：基于 Comfy-Org 原生 `Pika H3 Flex Ref2VA` 与 `akatz-ai` 原生换人结构组装的界面工作流。
- `skills/h3-swap-comfyui-deploy/assets/workflow-api.json`：供脚本与智能体直接调用 `/prompt` 的原生 API 工作流。
- `skills/h3-swap-comfyui-deploy/assets/prompt-templates/`：三种场景的六段式提示词模板（保衣换人、整套换装、双人指定替换）。
- `skills/h3-swap-comfyui-deploy/scripts/`：6 个零第三方重依赖的跨平台 Python 脚本（`probe_env.py`、`verify_models.py`、`prep_media.py`、`make_compare_strip.py`、`prompt_builder.py`、`run_comfy_swap.py`）。
- `skills/h3-swap-comfyui-deploy/references/`：模型矩阵、提示词手册、验证状态、排错清单与智能体断点交接协议。

## 合规与许可

- 本 Skill 的功能测试与全部示例仅使用普通穿着的虚构或授权成年人物素材，不用于未成年人不当内容、未经同意的私密影像或规避平台安全保护。
- 来源核对日期：**2026-12-25**。上游仓库 `main` 分支可能更新，下载前请重新核对修订版与哈希。
- MiniMax H3 主模型与衍生 LoRA（含 Pika H3 Flex、H3 Character Swap v1.5）均遵循上游 **MiniMax H3 Community License Agreement** 与各自仓库许可证；本仓库不重新分发任何模型权重。
