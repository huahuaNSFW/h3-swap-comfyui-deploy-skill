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

- **内置新手保底包 `assets/golden-demo/`（2026-12-26）**：在本地 RTX 3060 12GB（32GB 内存，Windows）上，通过本地玉作（tela engine 0.5.26）的本地 API，用 MiniMax H3 Ref2VA + Pika H3 Flex 1.0 + H3 Character Swap v1.5 0.85 渲染了 `demo_source_5s.mp4` + `demo_ref.jpg` + `demo_prompt.txt` 的 5 秒整套换装。
  - 参数：`480×864`、124 帧、24 fps、`lcm`、6 步、CFG 1、`shift=12/3`、knots `1.0,0.972973,0.923077,0.8,0.571429,0.333333,0.0`、`spark=on`、`crf=18`、seed `1489`、无音频。
  - 实测耗时：**338.9 秒（约 5 分 39 秒）**；其中编码 86.6 秒、采样 175.5 秒、解码 9.2 秒。
  - 资源：渲染前可用内存约 20.8 GB，渲染中最低约 5.3 GB，结束后约 7.9 GB；显存峰值约 11.5 GB。
  - 结果：成片 `480×864`、24 fps、124 帧、5.17 秒。抽帧检查 1.0s / 2.5s / 4.2s，人物已整体换成参考图的脸、齐刘海长黑直发、酒红色高领毛衣和黑色百褶裙，原视频的短卷发、白色短袖露脐上衣和浅蓝牛仔裤不再出现，客厅背景与舞蹈动作保持一致。对比图即 `expected_compare.jpg`。
  - 注意：这次实测走的是本地玉作引擎，**不是**本仓库的 ComfyUI 原生 `workflow-api.json`。

## B. 已实时核验的上游公开源（模型与脚本）

- **全部模型 URL、精确字节数、SHA-256**：2026-12-25 直接调用 Hugging Face API 核验：
  - `Comfy-Org/MiniMax-H3`
  - `akatz-ai/MiniMax-H3-Character-Swap-LoRA`
  - `Pika-Labs/Pika-H3-Flex`
  - `Alissonerdx/Minimax-H3-ComfyUI`
  - `fal/MiniMax-H3-Realism-People-LoRA`
  - `MATLOWAI/MiniMax-H3-Motion-Adapter`
- **`run_comfy_swap.py --golden-demo`（2026-12-26）**：已通过 `python3 -m py_compile`，`--help` 正常列出该选项；`--golden-demo --dry-run` 能自动定位保底包素材并写入锁定参数（`480×864`、124 帧、seed 1489、Swap 0.85、Flex 1.0）。不带 `--golden-demo` 且缺少素材参数时会给出明确报错。该选项尚未在真实 ComfyUI 服务上提交过任务。
- **6 个 Python 脚本（`scripts/*.py`）**：已在本机通过 `python3 -m py_compile` 语法校验，以及基于合成测试视频/图片的冒烟运行校验（`probe_env.py`、`verify_models.py`、`prep_media.py`、`make_compare_strip.py`、`prompt_builder.py`、`run_comfy_swap.py --dry-run`）。

## C. 尚待在全新独立 ComfyUI 实例中端到端实跑的部分

- **用 `--golden-demo` 在全新 ComfyUI 中跑通保底包**：保底包的成片来自本地玉作引擎；同一组素材和参数通过本仓库 ComfyUI 原生工作流提交，仍待在干净的 ComfyUI 实例中首次实跑，并与 `expected_compare.jpg` 对照。

- **`assets/workflow-ui.json` 与 `assets/workflow-api.json` 的真实出片渲染**：
  - 所有节点类名（`UNETLoader`、`CLIPLoader`、`VAELoader`、`LoraLoaderModelOnly`、`LoadImage`、`LoadVideo`、`GetVideoComponents`、`MiniMaxH3ReferenceToVideo`、`BasicGuider`、`RandomNoise`、`KSamplerSelect`、`ManualSigmas`、`SamplerCustomAdvanced`、`VAEDecode`、`VAEDecodeAudio`、`CreateVideo`、`SaveVideo`）及 API 输入键名均 100% 取自 Comfy-Org 官方 `video_pika_h3_flex_ref2va.json` 与 `akatz-ai` 公开原生工作流；
  - 但本仓库打包环境无本地 GPU ComfyUI 实例，因此 **尚未在全新 ComfyUI 中执行实际端到端视频渲染**。接手部署的本机智能体必须按 `SKILL.md` 第六步跑通 5 秒测试、打开真实 MP4 并生成抽帧对比图，方可向用户宣告部署验收完成。
  - 若目标 ComfyUI 版本对 `CreateVideo` / `SaveVideo` 或 `LoadVideo` 的参数名有细微版本变动，接手智能体应查询本机 `http://127.0.0.1:8188/object_info` 后仅修正对应字段并记录到 `workspace_state.json`。
