---
name: h3-swap-comfyui-deploy
description: 在本机部署、验证、运行或交接 ComfyUI 原生 MiniMax H3 Ref2VA 人物替换与换装工作流（Pika H3 Flex 6 步加速 + H3 Character Swap v1.5）；覆盖硬件自检、模型下载与 SHA-256 校验、内置 golden-demo 新手保底首通、素材预处理、六段式提示词生成、5 秒冒烟验收与抽帧对比，以及本机性能摸顶与进阶拓展指南。仅使用开源 ComfyUI 原生节点与公开权重。
---

# MiniMax H3 换人 / 换装（ComfyUI 原生）本地部署与运行手册

目标是让用户（或接手的下一个本机智能体）在 **独立开源 ComfyUI** 中跑通一条可复现的 **5 秒（124 帧）人物替换 / 换装** 流程，并通过抽帧对比图完成真实出片验收；跑通之后还要实测摸出这台电脑的日常档与画质上限，并按用户目标继续拓展。**绝不把“文件已下载”或“API 提交成功”说成部署完成。**

执行原则：
- 仅使用本机终端与文件工具，涉及下载大文件、安装/升级软件、启动服务前须向用户说明并遵守授权；安装本 Skill 不代表用户已自动授权下载 40 GB+ 权重或覆盖旧环境。
- 每完成一个关键阶段，把状态写入工作目录的 `workspace_state.json`（格式见 `references/handoff.md`），方便随时断点续跑或交接给另一个智能体。
- 不做网络代理教程；若用户在中国大陆且 Hugging Face 直连较慢，可在下载命令前提示使用可选镜像环境变量 `HF_ENDPOINT=https://hf-mirror.com`。

---

## 第一步：环境自检与硬件分档

在当前 Skill 目录下运行环境探测脚本：

```bash
python3 scripts/probe_env.py --json
```

根据输出核对以下项，能自动查到的不要反复问用户：
1. **GPU 与显存（VRAM）**：仅推荐使用 NVIDIA GPU。
   - **12 GB VRAM**：选 `12gb` 档（`minimax_h3_ref2va_pruned_w6a8` + `qwen3vl_nvfp4_awq` + `video_vae_int8`）。
   - **16 GB VRAM（默认推荐）**：选 `16gb` 档（`minimax_h3_ref2va_pruned_int8_convrot` + `qwen3vl_nvfp4_awq` + `video_vae_int8`）。
   - **24 GB+ VRAM**：选 `24gb` 档（`minimax_h3_ref2va_pruned_int8_convrot` + `qwen3vl_nvfp4_awq` 或 `qwen3vl_int8_convrot` + `video_vae_fp16`）。
2. **系统内存（RAM）**：建议 ≥ 32 GB（24 GB 显存以下运行时依赖 ComfyUI 自动 offload）。
3. **磁盘剩余空间**：目标盘至少预留 **60 GB**（高配档建议 **80 GB+**），另注意下载缓存盘空间。
4. **基础工具**：检查 `ffmpeg`、Python 3.10+、PyTorch + CUDA（注意 `nvidia-smi` 的 CUDA 版本不等于 Python 中 `torch.version.cuda`，脚本会分开报告）。
   - `int8_convrot` 主模型优先使用支持 CUDA 12.8 / 13.0 的较新 PyTorch 与 ComfyUI；若环境不支持 `int8_convrot`，改用同仓库 `minimax_h3_ref2va_pruned_fp8_scaled.safetensors`。
5. **现有 ComfyUI**：若本机已有健康 ComfyUI，先确认版本是否包含原生 `MiniMaxH3ReferenceToVideo`、`ManualSigmas`、`LoadVideo`、`GetVideoComponents`、`CreateVideo`、`SaveVideo`（建议 **ComfyUI ≥ 0.37.0** 或最新主分支）。**不要覆盖旧安装**；版本过旧或依赖冲突时，在独立新目录安装一套干净 ComfyUI。

把探测结果与推荐档位汇报给用户，确认安装目录后再进入第二步。

---

## 第二步：准备 ComfyUI（纯原生节点，零强制插件）

本 Skill 的默认工作流（`assets/workflow-ui.json` 与 `assets/workflow-api.json`）**100% 使用 ComfyUI 原生节点**，不需要安装任何私有或第三方自定义节点。

验收 ComfyUI 是否具备所需原生节点的方法（启动 ComfyUI 后查 `/object_info`）：
- 必需节点：`UNETLoader`、`CLIPLoader`、`VAELoader`、`LoraLoaderModelOnly`、`LoadImage`、`LoadVideo`、`GetVideoComponents`、`MiniMaxH3ReferenceToVideo`、`BasicGuider`、`KSamplerSelect`、`ManualSigmas`、`RandomNoise`、`SamplerCustomAdvanced`、`VAEDecode`、`VAEDecodeAudio`、`CreateVideo`、`SaveVideo`。
- 若 `/object_info/MiniMaxH3ReferenceToVideo` 返回 404，说明 ComfyUI 版本过旧，需在独立目录更新到支持 MiniMax H3 的最新正式版，并同步同一 Python 环境下的 `requirements.txt`。

---

## 第三步：下载并校验公开模型权重

所有权重的公开 Hugging Face 地址、目标子目录、精确字节数与 SHA-256 均记录在 `assets/models.json`，详细选型说明见 `references/models.md`。

先运行校验脚本查看缺哪些文件，并自动生成下载命令：

```bash
python3 scripts/verify_models.py --comfy-dir /path/to/ComfyUI --tier 16gb --print-commands
```

严格遵守三条规则：
1. **必做体积与 SHA-256 校验**：HTTP 200 不等于下载成功（可能是几十字节的 LFS 指针或错误页）。下载后重跑 `verify_models.py --verify-sha256`，直到该档位全部 `required` 文件显示 `OK`。
2. **严禁叠加同类加速 LoRA**：`Pika H3 Flex`、`MiniMax H3 Turbo (4-step / 8-step)`、`DMAD` 属于同类步数蒸馏加速补丁，**同一条工作流里只能启用其中一个**。本 Skill 默认基准为：
   - `pika_h3_flex_ref2va_v1_bf16.safetensors`（或 Pika 官方同构文件 `pika_h3_flex_ref2va_comfy_bf16.safetensors`）：`strength_model = 1.0`
   - `h3_character_swap_v1.5.safetensors`：保衣换人 `strength_model = 0.75`，连同衣服一起换 `strength_model = 0.85`（最高可试到 `1.0`）
3. **不私下分发权重**：所有链接均为公开 Hugging Face 官方/作者仓库；若 `main` 发生上游更新导致哈希变化，先向用户报告再决定是否采用新版本。

---

## 三段式上手：先保底首通，再换自己的素材，最后摸清本机上限并拓展

对新手来说，最重要的是**先 100% 成功一次**。新手失败时最难判断的是“环境/模型装错了”，还是“自己的素材或提示词没写好”。因此本 Skill 把首次出片拆成前后衔接的阶段，**第一阶段没通过之前，不要碰用户自己的视频、参考图或提示词**。Phase 1 与 Phase 2 都通过后，再进入 Phase 3：用实测锁定本机性能档位，并按用户目标做下一步拓展。

### Phase 1：保底首通（强制先跑 `assets/golden-demo/`）

仓库自带一套已经实测跑通的新手保底包 `assets/golden-demo/`：

| 文件 | 内容 |
| :--- | :--- |
| `demo_source_5s.mp4` | 已预处理好的 5 秒源视频：`480×864`、24 fps、124 帧、静音、固定机位、无切镜；短卷发、白色短袖露脐上衣、浅蓝牛仔裤的女生在明亮客厅跳舞 |
| `demo_ref.jpg` | 中性灰底正面参考图：齐刘海乌黑长直发、酒红色长袖罗纹高领毛衣、黑色高腰百褶裙配细黑腰带 |
| `demo_prompt.txt` | 固定的六段式整套换装提示词，一个字都不用改 |
| `demo_config.json` | 锁定的起步参数，以及 RTX 3060 12GB 的实测耗时 |
| `expected_compare.jpg` | 实测成片的标准对比图，用来对照自己跑出来的结果 |

执行方式（在 Skill 目录下）：

```bash
# 1) 先 dry-run，确认内置素材与锁定参数能正确写入工作流
python3 scripts/run_comfy_swap.py --golden-demo --dry-run

# 2) 真实提交到本机 ComfyUI（默认 http://127.0.0.1:8188）
python3 scripts/run_comfy_swap.py --golden-demo --server http://127.0.0.1:8188 --out ./work/golden_demo_out.mp4

# 3) 生成抽帧对比图
python3 scripts/make_compare_strip.py \
  --source assets/golden-demo/demo_source_5s.mp4 \
  --ref assets/golden-demo/demo_ref.jpg \
  --output ./work/golden_demo_out.mp4 \
  --times 1.0,2.5,4.2 \
  --out ./work/golden_demo_compare.jpg
```

`--golden-demo` 会自动使用保底包里的参考图、源视频和提示词，并套用 `demo_config.json` 的锁定参数（`480×864`、124 帧、seed `1489`、Swap v1.5 `0.85`、Pika H3 Flex `1.0`），不需要、也不应该再手动传 `--ref` / `--video` / `--prompt-file`。

**Phase 1 验收：**
- [ ] `./work/golden_demo_out.mp4` 真实存在，`ffprobe` 显示 `480×864`、24 fps、124 帧、约 5.17 秒。
- [ ] 把 `./work/golden_demo_compare.jpg` 与 `assets/golden-demo/expected_compare.jpg` 并排对照：三个时间点（1.0s / 2.5s / 4.2s）里的人物都已换成参考图的脸、齐刘海长黑直发、酒红色高领毛衣和黑色百褶裙；原视频的短卷发、白色短袖露脐上衣和浅蓝牛仔裤不再出现；客厅背景、固定机位和舞蹈动作保持不变。

参考基准：`expected_compare.jpg` 的成片在本地 RTX 3060 12GB 上用时 **338.9 秒（约 5 分 39 秒）**。不同显卡会有差异，耗时更长不等于失败。

- **通过**：说明显卡、内存、模型、节点和工作流都正常。把对比图给用户看，确认“第一次已经成功”。同时把这次 `golden-demo` 的**本机实测**记为 L0 基线：单段端到端耗时、峰值 VRAM、跑片期间系统最小可用物理内存 `min_free_ram_gb`。观测命令与写法见 `references/tuning-and-expansion.md`，并写入 `workspace_state.json` 的 `performance_profile.benchmark_runs`。然后再进入 Phase 2。
- **不通过**：问题出在环境、模型或节点，而不是用户素材。一次只改一个变量，按 `references/troubleshooting.md` 排查（模型文件与 SHA-256、ComfyUI 版本与原生节点、LoRA 是否叠加、显存/内存不足），修好后重跑 `--golden-demo`。**不要**在这时改用用户自己的素材去试。

### Phase 2：替换成用户自己的素材

只有 Phase 1 通过后，才处理用户自己的素材：
1. 按第四步用 `prep_media.py` 预处理用户的源视频与参考图；
2. 按第五步用 `prompt_builder.py` 生成用户自己的六段式提示词；
3. 按第六步提交 5 秒测试并抽帧验收，参数沿用 Phase 1 已验证的锁定参数（整套换装 `swap_strength 0.85`，只换脸和发型保留原衣服用 `0.75`）。

这时如果效果不理想，用户已经知道环境没问题，只需要调整自己的参考图、视频片段或提示词。Phase 2 的 5 秒自有素材验收通过后，进入 Phase 3，不要在用户还没看到自己的成片时就开始堆高规格或长视频。

---

## 第四步：素材预处理（成败分水岭）

**本步骤属于 Phase 2，只在 Phase 1 保底首通通过后执行。** **不要直接把未经处理的原视频或带复杂背景的参考图丢进 H3。** 用内置脚本统一预处理：

```bash
python3 scripts/prep_media.py \
  --video /path/to/raw_source.mp4 \
  --ref /path/to/raw_portrait.png \
  --out-dir ./work/prep \
  --duration 5 \
  --width 480 \
  --height 864
```

脚本会自动执行并强制落实以下已验证铁律：
- **源视频**：
  - 统一转为 **24 fps**；
  - 裁切并缩放到 **16 的倍数**（竖屏默认 `480×864`，横屏可用 `864×480`）；
  - **先切 5 秒 / 124 帧**（遵循 H3 帧数网格 `17k + 5`：5 秒 = `124` 帧，10 秒 = `243` 帧）；
  - **剥离原音频（静音）**，避免音视频长度漂移或把不需要的原声带进参考条件。
- **参考图**：
  - 优先使用 **单人正面/微侧清晰照**，不要把三视图拼图当主参考图（三视图容易导致面部发糊或身份漂移）；
  - 若背景复杂，建议抠图后放到 **纯中性灰底 `#808080`**（脚本会对带透明通道的 PNG 自动合成到 `#808080` 灰底，并按需要补齐干净画布）。

---

## 第五步：组装六段式提示词

**不要只写一句“把人换成图 1”。** MiniMax H3 Ref2VA 高度依赖固定的六段英文结构名与 `<Picture 1>`、`<Video 1>`、`<Subject 1>` 标签（正文可用**中文**或英文，详见 `references/prompting.md`）。

使用提示词生成脚本从模板填空：

```bash
# 示例 A：只换脸和发型，保留原视频衣服
python3 scripts/prompt_builder.py \
  --mode face_hair \
  --subject-desc "短卷发棕发波波头、圆润脸型、自然淡妆的成年东亚女性" \
  --source-scene "自然柔光室内排练房，浅灰墙面与木地板，固定中近景机位" \
  --source-motion "面向镜头轻快转头、微笑并随着节奏抬手摆动" \
  --keep-outfit "原视频中的米白色针织开衫与深蓝牛仔裤" \
  --exclude-source "原人物的脸部五官、长直黑发" \
  --out ./work/prompt_5s.txt

# 示例 B：脸 + 发型 + 衣服整套替换
python3 scripts/prompt_builder.py \
  --mode full_outfit \
  --subject-desc "齐下巴深棕短卷发、自然淡妆的成年东亚女性，身穿浅蓝牛津布衬衫与卡其色背带裙" \
  --source-scene "自然光室内摄影棚，柔和冷白漫射光，简洁白墙背景" \
  --source-motion "原地自然转身、微笑并轻轻整理衣角" \
  --exclude-source "原人物的脸部五官、长直黑发、原黑色卫衣与银色项链" \
  --lighting-match "浅蓝衬衫与卡其裙褶皱自然承接摄影棚柔和冷白漫射光" \
  --out ./work/prompt_5s_outfit.txt
```

核心边界（已验证）：
- 换装时必须在 `retention_analysis` 里把目标人物的脸/发型/衣服标为 `fully_preserved`，把 `<Video 1>` 标为 `weak_reference`，并显式写 `Exclude` 点名剔除原衣服与旧配饰；
- 在 `detailed_description` 里用对照句式写清“不再是原造型，而是目标造型”，并交代新衣服面料如何融入原片光线。

---

## 第六步：跑通 5 秒冒烟验收与抽帧对比

本节命令用于 **Phase 2** 的用户自有素材。首次部署时，请先按上文 Phase 1 用 `--golden-demo` 完成保底首通。

### 1. API 自动化提交（智能体首选）

先做 `--dry-run` 检查工作流补丁后的节点参数是否正确，再真实提交到本机 ComfyUI（默认 `http://127.0.0.1:8188`）：

```bash
python3 scripts/run_comfy_swap.py \
  --server http://127.0.0.1:8188 \
  --workflow assets/workflow-api.json \
  --ref ./work/prep/ref_grey.png \
  --video ./work/prep/src_480x864_24fps_124f_mute.mp4 \
  --prompt-file ./work/prompt_5s.txt \
  --width 480 --height 864 --frames 124 \
  --swap-strength 0.75 \
  --seed 1489 \
  --out ./work/out_5s.mp4
```

基准采样参数（Pika H3 Flex 6 步契约，已在 `workflow-api.json` 中配好）：
- `sampler_name`: `lcm`
- `ManualSigmas`: `1.0, 0.972973, 0.923077, 0.8, 0.571429, 0.333333, 0.0`（对应官方 knots `1000/750/500/250/100/40/0` 叠加 `video shift = 12`）
- `BasicGuider`（等效 CFG 1.0）
- 固定种子（例如 `1489`）便于单变量对比；重跑新变化时必须主动修改 `--seed`。

### 2. 生成抽帧对比图并人工/视觉验收

```bash
python3 scripts/make_compare_strip.py \
  --source ./work/prep/src_480x864_24fps_124f_mute.mp4 \
  --ref ./work/prep/ref_grey.png \
  --output ./work/out_5s.mp4 \
  --times 1.0,2.5,4.0 \
  --out ./work/compare_5s.jpg
```

**验收清单（必须逐项确认，缺一项不算通过）：**
- [ ] 输出 MP4 真实存在且 `ffprobe` 显示有效视频流、分辨率 `480×864`、`24 fps`、约 `5.17` 秒。
- [ ] 打开 `compare_5s.jpg`：1.0s、2.5s、4.0s 三帧均已稳定切换为目标人物脸型与发型，没有在第 1 秒闪烁回原脸。
- [ ] 换装模式下，原片旧衣服与旧配饰彻底消失，新服装褶皱与光影自然，手部遮挡无明显穿帮。
- [ ] 原视频的背景、机位与主体动作节奏保持一致。

若任一项不达标，一次只改一个变量（先查提示词 `Exclude`，再微调 `swap_strength` 在 `0.75–0.90` 间，或更换更清晰的灰底单人参考图），并查 `references/troubleshooting.md`。

---

## Phase 3：本机性能摸顶与后续拓展（跑通之后把服务做到位）

Phase 1 与 Phase 2 都通过后，静态硬件分档只说明“安全起步点”，还不是这台电脑的最终最佳性能。按 `references/tuning-and-expansion.md` 继续，不要凭 12 GB / 16 GB / 24 GB 标签直接替用户加分辨率、加时长或换更高精度权重。

### 第七步：记录 L0 基线，并可选做单变量性能摸顶

1. **确认 L0 已落盘。** Phase 1 `golden-demo` 通过时，就必须记下本机真实的端到端耗时、峰值 VRAM、`min_free_ram_gb`。若当时漏记，现在用同一保底包补测一次，不要改用用户尚未验收的新素材做基线。
2. **询问用户要不要摸顶。** 摸顶是可选项，但智能体必须主动提出。用户同意后，严格按手册做单变量阶梯：L0 保底 → L1 优先原生二阶段潜空间超分 → L2 再考虑 10 秒 → L3 仅在 16 GB+ / 24 GB+ 显存或 64 GB+ 内存时考虑升精度。每次只升一个变量。
3. **碰到红线立即停。** `min_free_ram_gb < 3.0`、耗时非线性暴涨、OOM / 黑帧 / 进程被杀、或画质收益边际递减，任意一条成立就退回上一档并锁定。
4. **定型并写入状态。** 向用户给出两档结论，并写入 `workspace_state.json` 的 `performance_profile`：
   - `daily_sweet_spot`：日常主力档；
   - `quality_ceiling`：画质上限档，附实测耗时，以及是否需要先关掉占内存软件；
   - `hard_limits`：已验证不可越过的配置；
   - `benchmark_runs`：每一档的 `label`、`resolution`、`frames`、`elapsed_sec`、`peak_vram_mb`、`min_free_ram_gb`、`verdict`。

10 秒扩展不再默认自动执行。只有用户需要更长单段、且 L2 实测同时满足内存安全线和 `1.0s / 3.5s / 6.5s / 9.5s` 抽帧一致性时，才把 10 秒写入可用档；否则锁定 5 秒分段，长视频改走切段拼接。

如需让用户在网页界面手动操作：把 `assets/workflow-ui.json` 拖进 ComfyUI 浏览器窗口，提醒用户**不要叠加其他加速 LoRA**，并告知模型放置路径与输出目录（`ComfyUI/output/video/`）。界面参数以本机已锁定的 `daily_sweet_spot` 为准。

### 用户第一条自有视频通过后：主动给出 4 条拓展路线

Phase 2 的第一条自有 5 秒视频抽帧通过后，主动询问用户下一步最想做哪一件，**一次只推进一条**：

1. **长视频切段拼接合音**：按本机锁定的单段时长切分，先查切镜点，低清快测后再高清定稿，最后 `ffmpeg` 拼接并回填原音轨；
2. **画质与换装精调**：按手册里的“现象 → 根因 → 优先改哪一个变量”表，单变量排障；
3. **固定 IP 与多穿搭参考图库**：先定母版脸，再围绕同一张脸做 `#808080` 灰底穿搭图库；
4. **一键自助工具化**：建立 `inputs/`、`refs/`、`outputs/`，按本机锁定档位封装脚本，或交付只含本机参数的界面速查卡。

用户选定后，只展开这一条的执行清单，做完再问要不要换下一条。具体步骤、命令和避坑说明以 `references/tuning-and-expansion.md` 第二部分为准。

---

## 第八步：交接与收尾

把最终验收通过的参数、模型路径、素材路径、输出路径，以及本机性能结论写入 `workspace_state.json`（见 `references/handoff.md`），向用户报告：
1. 本机实测硬件与所选档位；
2. 已校验通过的模型与路径；
3. 5 秒测试成片路径、抽帧对比图路径与验收结论；
4. L0 基线，以及已锁定的 `daily_sweet_spot`、`quality_ceiling`、`hard_limits`（若用户暂未摸顶，至少报告 L0，并说明可以下一步再测）；
5. 下次更换新素材时只需运行的 3 条命令，或已经交付的一键脚本 / 界面速查卡路径；
6. 下一步可选的 4 条拓展路线，并请用户只选一条继续。
