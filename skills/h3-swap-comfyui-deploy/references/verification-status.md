# 验证状态透明表

为了不把“本地实测通过的经验”和“基于上游公开模板组装的新链路”混为一谈，本仓库逐项标明验证状态（核对日期：**2026-12-25**）。

## A. 已在本地实测验证过的部分

以下经验均已在本地 MiniMax H3 推理测试（5 秒 124 帧与 10 秒 243 帧）中跑通并做过抽帧对比验收：
- **素材预处理规范**：`ffmpeg` 转 24 fps、静音、裁成 16 的倍数（`480×864`）、遵循 `17k + 5` 帧网格（124 帧 / 243 帧）；参考图单人清晰照铺 `#808080` 纯灰底优于三视图。
- **补丁组合与权重**：
  - `Pika H3 Flex (1.0)` 单独做 6 步加速（`lcm` + 6 步 knots 曲线），绝不叠加 `Turbo` / `DMAD`；
  - `h3_character_swap_v1.5.safetensors` 权重 `0.75` 适合保衣换人，`0.85` 配合换装提示词可稳定完成整套换装（脸 + 发型 + 衣服）。
- **六段式提示词边界**：保留六段英文结构名与 `<Picture 1>` / `<Video 1>` / `<Subject 1>` 标签，换装时在 `retention_analysis` 加 `Exclude` 并在 `detailed_description` 用对照句式写明光影融合。
- **抽帧验收方法**：先抽 `1.0s / 2.5s / 4.0s` 横向对比图确认身份稳定性与服装边界，通过后再扩 10 秒。

## B. 已实时核验的上游公开源（模型与脚本）

- **全部模型 URL、精确字节数、SHA-256**：2026-12-25 直接调用 Hugging Face API 核验：
  - `Comfy-Org/MiniMax-H3`
  - `akatz-ai/MiniMax-H3-Character-Swap-LoRA`
  - `Pika-Labs/Pika-H3-Flex`
  - `Alissonerdx/Minimax-H3-ComfyUI`
  - `fal/MiniMax-H3-Realism-People-LoRA`
  - `MATLOWAI/MiniMax-H3-Motion-Adapter`
- **6 个 Python 脚本（`scripts/*.py`）**：已在本机通过 `python3 -m py_compile` 语法校验，以及基于合成测试视频/图片的冒烟运行校验（`probe_env.py`、`verify_models.py`、`prep_media.py`、`make_compare_strip.py`、`prompt_builder.py`、`run_comfy_swap.py --dry-run`）。

## C. 尚待在全新独立 ComfyUI 实例中端到端实跑的部分

- **`assets/workflow-ui.json` 与 `assets/workflow-api.json` 的真实出片渲染**：
  - 所有节点类名（`UNETLoader`、`CLIPLoader`、`VAELoader`、`LoraLoaderModelOnly`、`LoadImage`、`LoadVideo`、`GetVideoComponents`、`MiniMaxH3ReferenceToVideo`、`BasicGuider`、`RandomNoise`、`KSamplerSelect`、`ManualSigmas`、`SamplerCustomAdvanced`、`VAEDecode`、`VAEDecodeAudio`、`CreateVideo`、`SaveVideo`）及 API 输入键名均 100% 取自 Comfy-Org 官方 `video_pika_h3_flex_ref2va.json` 与 `akatz-ai` 公开原生工作流；
  - 但本仓库打包环境无本地 GPU ComfyUI 实例，因此 **尚未在全新 ComfyUI 中执行实际端到端视频渲染**。接手部署的本机智能体必须按 `SKILL.md` 第六步跑通 5 秒测试、打开真实 MP4 并生成抽帧对比图，方可向用户宣告部署验收完成。
  - 若目标 ComfyUI 版本对 `CreateVideo` / `SaveVideo` 或 `LoadVideo` 的参数名有细微版本变动，接手智能体应查询本机 `http://127.0.0.1:8188/object_info` 后仅修正对应字段并记录到 `workspace_state.json`。
