# 本机性能摸顶与后续拓展手册

本手册写给**正在协助本机用户的 AI 智能体**。目标不是把参数表背给用户听，而是在 Phase 1 `golden-demo` 与 Phase 2 自有素材都跑通之后，用实测把这台电脑的可用上限摸清楚，再按用户真正想做的事，一次只推进一条拓展路线。

静态硬件分档（12 GB / 16 GB / 24 GB）只决定**安全起步点**。同一档显存里，32 GB 内存和 64 GB 内存、后台开着浏览器/剪辑软件和清空后台、PCIe 带宽和 SSD 页面文件速度，都会把“还能不能再升一档”拉开很大差距。因此本机最佳性能必须实测，禁止按显存数字直接替用户拍板。

相关文件：
- 分步执行仍以 [`../SKILL.md`](../SKILL.md) 为准；
- 断点状态写入 [`handoff.md`](handoff.md) 规定的 `workspace_state.json`；
- 模型与可选二段放大器见 [`models.md`](models.md)；
- 已验证与待验收边界见 [`verification-status.md`](verification-status.md)；
- 出片失败先查 [`troubleshooting.md`](troubleshooting.md)，提示词边界见 [`prompting.md`](prompting.md)。

---

## 第一部分：本机最佳性能摸顶指南（实测驱动，绝不瞎猜）

### 1. 核心原则

1. **静态分档是安全起步点，不是这台电脑的最终最佳性能。**  
   入门档 12 GB、均衡档 16 GB、高配档 24 GB+ 只用来选权重组合和默认测试规格（通常是 `480×864`、5 秒 124 帧）。摸顶必须在这台机器、这次后台负载下重新量。
2. **严格单变量阶梯探顶。**  
   Phase 1 `golden-demo` 通过后，每次只升一个变量：分辨率/超分、时长帧数、或模型精度。绝不同时改两项。用户不满意时，也一次只退回一个变量。
3. **绝不让用户盲目反复试错。**  
   智能体先给出本档要测什么、要盯哪 3 个指标、碰到哪条红线就停；测完立刻给出“升 / 停 / 退回”结论，再问要不要进入下一档。
4. **参考数字不能代替本机实测。**  
   仓库里已记录的 RTX 3060 12 GB + 32 GB RAM 数字，只用来判断“这台机器是否明显偏离同类经验”。ComfyUI 原生工作流仍须以本机真实出片为准，详见 [`verification-status.md`](verification-status.md)。
5. **摸顶用已验收素材，不拿用户未通过的新素材当性能实验。**  
   优先复用 Phase 1 保底包，或 Phase 2 已经抽帧通过的那一条 5 秒素材。提示词、`swap_strength`、seed 在同一轮阶梯里保持不变。

### 2. 必采样的 3 个本机实测指标

每一档真实出片都必须记下下面 3 个数。缺任何一个，这一档就不能写入 `performance_profile`。

| 指标 | 含义 | 为什么必须记 |
| :--- | :--- | :--- |
| **单段端到端耗时**（秒 / 分钟） | 从提交任务到本地拿到 MP4 的墙钟时间 | 用来判断日常档是否“等得起”，以及是否出现非线性暴涨 |
| **峰值 VRAM**（MiB） | 跑片期间 `nvidia-smi` 看到的最高已用显存 | 用来判断显存是否已经贴顶；12 GB 卡上接近 12 GB 时要格外盯系统内存 |
| **跑片期间系统最小可用物理内存** `min_free_ram_gb` | 整段渲染里，系统剩余物理内存的最低值 | 12–16 GB 显存机依赖按阶段 offload，这是真正的生死线 |

`min_free_ram_gb` 看的是**系统还剩多少物理内存**，不是“这张卡标称多少显存”。RTX 3060 12 GB + 32 GB RAM 跑通 `golden-demo` 时，渲染中最低可用内存约 **5.3 GB**；这条经验说明：即使显存峰值已经到约 11.5 GB，只要系统内存还留有余量，5 秒保底规格仍可完成。

#### 2.1 观测命令（只读，不改系统）

先在跑片前记一次空闲基线，再在跑片期间每 2 秒采一次，结束后取峰值 VRAM 与最小可用内存。

**Linux**

```bash
# 空闲基线：显存
nvidia-smi --query-gpu=name,memory.used,memory.total,utilization.gpu --format=csv

# 空闲基线：系统可用内存（GB）
awk '/MemAvailable:/ {printf "free_ram_gb=%.2f\n", $2/1024/1024}' /proc/meminfo

# 跑片期间循环采样（另开一个终端；Ctrl+C 结束）
min_free=999
peak_vram=0
while true; do
  free_gb=$(awk '/MemAvailable:/ {printf "%.2f", $2/1024/1024}' /proc/meminfo)
  vram=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits | head -n1 | tr -d ' ')
  awk -v a="$free_gb" -v b="$min_free" 'BEGIN{exit !(a<b)}' && min_free=$free_gb
  [ "$vram" -gt "$peak_vram" ] && peak_vram=$vram
  echo "$(date +%T) free_ram_gb=$free_gb min_free_ram_gb=$min_free vram_used_mib=$vram peak_vram_mb=$peak_vram"
  sleep 2
done
```

**Windows PowerShell**

```powershell
# 空闲基线：显存
nvidia-smi --query-gpu=name,memory.used,memory.total,utilization.gpu --format=csv

# 空闲基线：系统可用物理内存（GB）
$os = Get-CimInstance Win32_OperatingSystem
"{0:N2}" -f ($os.FreePhysicalMemory / 1MB)

# 提交内存（页面文件压力的旁证；只读）
Get-Counter '\Memory\Committed Bytes','\Memory\Commit Limit','\Memory\Available MBytes'

# 跑片期间循环采样（另开一个 PowerShell；Ctrl+C 结束）
$minFree = 999.0
$peakVram = 0
while ($true) {
  $os = Get-CimInstance Win32_OperatingSystem
  $free = [math]::Round($os.FreePhysicalMemory / 1MB, 2)
  $vram = [int]((nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits).Trim())
  if ($free -lt $minFree) { $minFree = $free }
  if ($vram -gt $peakVram) { $peakVram = $vram }
  Write-Host ("{0} free_ram_gb={1} min_free_ram_gb={2} vram_used_mib={3} peak_vram_mb={4}" -f (Get-Date -Format HH:mm:ss), $free, $minFree, $vram, $peakVram)
  Start-Sleep -Seconds 2
}
```

**单段端到端耗时**

- 提交前记下开始时间，脚本打印“渲染完成，已下载成片”后再记下结束时间。
- Linux 可用：`/usr/bin/time -f 'elapsed_sec=%e' python3 scripts/run_comfy_swap.py ...`
- Windows PowerShell 可用：`Measure-Command { python3 scripts/run_comfy_swap.py ... }`，再把 `TotalSeconds` 记下来。

采样时顺便看一眼：浏览器、剪辑软件、其他占显存/内存的程序是否开着。同一档对比必须在相近后台负载下进行，否则数字不可比。

### 3. 四条硬性止损红线

触发**任意一条**立即停手，退回上一档并锁定，不再往上试。把该失败档写入 `hard_limits`，避免以后任何智能体再拿用户的时间去撞同一堵墙。

1. **`min_free_ram_gb < 3.0`**：或 Windows 提交内存飙升、系统明显卡顿、硬盘灯狂闪、页面文件被大量读写。12–16 GB 显存机一旦掉进这条线，优先保系统还能动，而不是继续加分辨率或加帧。
2. **耗时非线性暴涨**：例如单帧耗时较上一档翻倍以上。这通常说明已经掉进内存交换悬崖，继续加码只会更慢，不会更好。
3. **OOM、推理中断、黑帧/花屏，或进程被系统终止。**
4. **肉眼画质收益边际递减**：耗时翻倍，但抽帧对比里的脸、衣服、手部和背景提升很弱。这时应把上一档定为画质上限，而不是继续堆规格。

退回后要向用户说清楚：停在哪一档、触发了哪条红线、实测数字是多少。不要用“再试一次说不定就过了”鼓励用户继续撞红线。

### 4. 标准阶梯探测顺序（按投入产出比排序）

默认顺序是 **L0 → L1 → L2 → L3**。前一档没有通过抽帧验收、或已经碰到红线，就不要进入下一档。

#### L0：保底甜点起步（必须先有）

- 规格：竖屏 `480×864`（横屏 `864×480`）、5 秒 124 帧、6 步 `lcm`、Pika H3 Flex `1.0`。
- 动作：Phase 1 `--golden-demo` 真实出片并通过与 `expected_compare.jpg` 的对照后，立刻把本机实测写入 L0 基线。
- 同类参考（不是本机保证）：RTX 3060 12 GB + 32 GB RAM 上，保底包实测约 **5 分 39 秒（338.9 秒）**，峰值显存约 **11.5 GB**，渲染中最低可用内存约 **5.3 GB**。该次实测走的是本地玉作引擎，不是本仓库 ComfyUI 原生工作流；本机 ComfyUI 必须自己再量一遍。
- 通过标准：成片存在、抽帧对照成立、`min_free_ram_gb ≥ 3.0`、无 OOM。L0 失败时先按 [`troubleshooting.md`](troubleshooting.md) 修环境，不要开始摸顶。

把 L0 记为：

```text
label=L0_golden_demo
resolution=480x864
frames=124
elapsed_sec=<本机实测>
peak_vram_mb=<本机实测>
min_free_ram_gb=<本机实测>
verdict=pass 或 fail
```

#### L1：画质升级（优先原生二阶段潜空间超分，慎拉一阶段高分辨率）

L0 通过后，画质升级的第一选择是 **H3 原生二阶段潜空间超分**，把成片抬到约 `0.98 MP` / 竖屏 `736×1312`（`736` 与 `1312` 都是 16 的倍数）。同类 12 GB 机器上的参考经验是：5 秒大约 **7 分钟** 量级可出高清成片，性价比通常高于把一阶段主扩散直接拉到高分辨率。这个“约 7 分钟”只是参考，必须以本机 L1 实测为准。

执行时注意：

1. 先确认可选权重已下载并校验：`minimax_h3_latent_upscaler_3d_v1_bf16.safetensors`（约 690 MB），放置目录 `ComfyUI/models/latent_upscale_models/`。它在 [`models.md`](models.md) 与 `assets/models.json` 中标记为可选，5 秒冒烟验收默认不启用。
2. 本仓库默认的 `assets/workflow-api.json` 与 `scripts/run_comfy_swap.py` **只跑一阶段** `480×864` 工作流，脚本不会自动打开二段放大。L1 需要在 ComfyUI 网页界面按本机已安装的 H3 潜空间放大节点接线，或在用户明确同意后另存一份带二段放大的工作流；节点类名以本机 `/object_info` 实际返回为准，不要凭记忆编造。
3. **不要**把 `--width 736 --height 1312` 直接塞进当前一阶段脚本，并把它说成“已经做了潜空间超分”。一阶段硬拉主扩散分辨率，显存和内存压力通常明显高于“低分辨率主扩散 + 二段潜空间放大”。
4. 一阶段输入仍建议保持已验收的 `480×864`、124 帧；L1 只增加“是否做二段潜空间超分”这一个变量。
5. L1 出片后继续抽帧：5 秒仍看 `1.0s / 2.5s / 4.2s`（Phase 2 自有素材可用 `1.0s / 2.5s / 4.0s`），确认脸、衣服、背景没有因为放大而漂。

**显式避坑：12–16 GB 显存 + 32 GB 内存的普通机器，不要盲目追 4K 外部视频超分模型（如 RelayVSR 等）。**

原因要直接告诉用户：

- 这类 2x 外部超分本身就可能吃满 **10–12 GB** 显存；
- 还会再堆出很高的系统内存峰值，百帧级 4K 很容易突破 **30 GB RAM**；
- 外部超分通常看不到换装参考图，容易把已经对齐的面部一致性重新做坏；
- 在内存余量有限时，应果断停在 `736×1312` 这一级潜空间超分，并把真实限制讲清楚：这台机器当前更适合稳定高清，而不是 4K 成片。

若本机没有可用的 H3 潜空间放大节点，或 L1 触发红线：锁定 L0 为当前画质上限，进入 L2 或直接定型，不要改去下载来路不明的 4K 超分整合包。

#### L2：单段时长升级

L0 稳定、且用户确实需要更长单段时，再测 10 秒（243 帧）。一次只改时长，分辨率与超分策略保持在已锁定的那一档。

```bash
python3 scripts/prep_media.py \
  --video /path/to/raw_source.mp4 \
  --ref /path/to/raw_portrait.png \
  --out-dir ./work/prep_10s \
  --duration 10 \
  --width 480 \
  --height 864

python3 scripts/run_comfy_swap.py \
  --server http://127.0.0.1:8188 \
  --workflow assets/workflow-api.json \
  --ref ./work/prep_10s/ref_grey.png \
  --video ./work/prep_10s/src_480x864_24fps_243f_mute.mp4 \
  --prompt-file ./work/prompt_5s.txt \
  --width 480 --height 864 --frames 243 \
  --swap-strength 0.85 \
  --seed 1489 \
  --out ./work/out_10s.mp4

python3 scripts/make_compare_strip.py \
  --source ./work/prep_10s/src_480x864_24fps_243f_mute.mp4 \
  --ref ./work/prep_10s/ref_grey.png \
  --output ./work/out_10s.mp4 \
  --times 1.0,3.5,6.5,9.5 \
  --out ./work/compare_10s.jpg
```

10 秒必须同时核验两点：

1. `min_free_ram_gb` 是否仍在 `3.0` 以上，且耗时没有非线性暴涨；
2. 抽帧 `1.0s / 3.5s / 6.5s / 9.5s`，看后半段人物的脸、发型、衣服是否漂移。

若 10 秒碰到任意红线，或后半段已经漂回原视频，**坚决锁定 5 秒分段**。长视频改走第二部分的路线 A，用多段 5 秒拼接，而不是继续加长单段。

#### L3：量化 / 精度升级（仅 16 GB+ / 24 GB+ 显存，或 64 GB+ 内存再考虑）

12 GB 显存且只有 32 GB 内存的机器，默认停在当前已验证权重，不主动升精度。只有同时满足下面至少一条，才把 L3 列为可选项：

- 显存 ≥ 16 GB，且 L0/L1/L2 的 `min_free_ram_gb` 仍宽裕；
- 或系统内存 ≥ 64 GB，offload 后仍能留出明显高于 3.0 GB 的余量。

可尝试的单变量方向（每次只动一项）：

- 主模型：`w6a8` → `int8_convrot` → `fp8` / `bf16`；
- 视频 VAE：`video_vae_int8` → `video_vae_fp16`。

升精度前先按 [`models.md`](models.md) 核对目标权重大小、SHA-256 与档位建议。12–16 GB 机器不要为了“看起来更高级”去换 `bf16` 主模型或更大的文本编码器。L3 一旦触发红线，立即退回并写入 `hard_limits`。

### 5. 双档位定型与持久化

探顶完成后，不要只丢一句“你这台还能再高一点”。必须向用户给出两档结论，并写入工作目录 `workspace_state.json` 的 `performance_profile`（完整字段见 [`handoff.md`](handoff.md)）。

向用户口头汇报时，用下面这种结构：

1. **日常主力档（`daily_sweet_spot`）**  
   稳、快、不明显卡住浏览器或其他日常软件。适合高频测动作、换穿搭、批量跑分段。通常就是 L0 的 `480×864` + 5 秒 124 帧；若本机 L1 也很稳、用户又愿意多等几分钟，也可以把“日常可接受的最高画质”写进这一档，但必须附上实测耗时。
2. **画质上限档（`quality_ceiling`）**  
   重要成品 / 发布稿专用。写明实测耗时、峰值显存、最小可用内存，以及是否需要提前关掉占内存的软件。
3. **本机红线（`hard_limits`）**  
   明确记下已经验证不可越过的配置，例如“10 秒 243 帧时 `min_free_ram_gb` 掉到 2.4，已退回 5 秒”“未启用 4K 外部超分，因为 32 GB 内存余量不够”。

`benchmark_runs` 里保留每一档的原始记录，字段至少包括：`label`、`resolution`、`frames`、`elapsed_sec`、`peak_vram_mb`、`min_free_ram_gb`、`verdict`。以后接手的智能体应先读这些记录，不要让用户把同一档再跑一遍。

定型后把 `stage` 更新为 `performance_profiled`。若用户暂时不想摸顶，也要把 L0 基线写进去，并在 `notes` 里注明“用户选择先停在 L0”。

---

## 第二部分：首通之后的拓展路线图（从“跑通一次”走向“长期生产力”）

Phase 1 与 Phase 2 都跑通后，智能体要**主动问用户下一步最想做哪一件事**。一次只推进一条路线，先给这条路线的最短执行清单，等用户看完结果再问要不要换下一条。禁止把四条路线的细节一次性倒给用户。

建议原话：

> 5 秒自有素材已经验收通过。接下来你更想先做哪一件：A. 把多段拼成 30 秒或 1 分钟成片；B. 把这一条的画质和换装再抠干净；C. 固定一个角色形象，做多套穿搭；D. 把流程收成你自己以后能反复用的目录和一键脚本？我们一次只做一条。

### 路线 A：长视频全流程制作（30 秒 / 1 分钟+ 完整成片）

适合已经能稳定跑通单段、现在要出完整作品的用户。

#### A1. 切段策略

1. 先看完整原片，**先查切镜点**。优先在转场、动作停顿、人物短暂停住的地方下刀。
2. 单段时长只用本机已经锁定的规格：5 秒 124 帧，或已经通过 L2 的 10 秒 243 帧。
3. **严禁把硬切镜包进同一段。** 一段里如果出现镜头切换，人物和背景很容易一起崩。
4. 每一段都单独走 `prep_media.py`：24 fps、静音、宽高为 16 的倍数、帧数满足 `17k + 5`。用 `--start` 指定该段起点。
5. 给每段单独建目录，例如 `work/segments/seg01/`、`work/segments/seg02/`，避免互相覆盖。

#### A2. 低清快测 → 高清定稿（两步省时法）

1. 先用日常主力档（通常是 `480×864`）把每一段都跑出来，只确认动作、换装和 `Exclude` 是否正确。
2. 某一段不满意时，**只重跑这一段**，并主动更换 `--seed`；不要把已经通过的其他段一起重跑。
3. 全部低清段都抽帧通过后，再按需对成品段改跑画质上限档。这样用户不用在还没确认动作时，就为高清规格空等。

#### A3. 无人值守排队 + 无损拼接合音

1. 按 `seg01`、`seg02`、`seg03`… 顺序提交，一段完成并确认输出文件存在后，再提交下一段。提交前可用 `--dry-run` 检查该段工作流补丁。
2. 每段都生成抽帧对比图。5 秒看 `1.0 / 2.5 / 4.0`，10 秒看 `1.0 / 3.5 / 6.5 / 9.5`。有一段没过，就先修这一段，不要先拼接。
3. 全部通过后，用 `ffmpeg` 做无重编码拼接。先写一份只含本机路径的列表文件 `concat.txt`：

```text
file 'seg01_out.mp4'
file 'seg02_out.mp4'
file 'seg03_out.mp4'
```

```bash
ffmpeg -f concat -safe 0 -i concat.txt -c copy ./work/outputs/final_silent.mp4
```

4. 生成阶段继续保持静音，避免音画长度漂移。成片画面锁定后，再把**原视频的高清音轨**回填。先从原片抽出音频，再封装回去：

```bash
ffmpeg -i /path/to/original_source.mp4 -vn -c:a copy ./work/outputs/original_audio.m4a

ffmpeg -i ./work/outputs/final_silent.mp4 -i ./work/outputs/original_audio.m4a \
  -c:v copy -c:a copy -map 0:v:0 -map 1:a:0 -shortest \
  ./work/outputs/final_with_audio.mp4
```

若原片音轨不是可直接复制的 `AAC / M4A`，再单独转一次音频，画面轨继续 `-c:v copy`。回填后抽查开头、中段、结尾，确认口型或动作节奏没有整体错位。

### 路线 B：画质与换装效果精调（单变量排障与微调表）

适合“已经能出片，但这一条还不够像、不够干净”的用户。先对照下表，**一次只改一个变量**，改完用同一 seed 或明确记录的新 seed 重跑，再抽帧对比。更完整的失败症状仍查 [`troubleshooting.md`](troubleshooting.md) 与 [`prompting.md`](prompting.md)。

| 现象 | 常见根因 | 优先改哪一个变量 |
| :--- | :--- | :--- |
| 换装不彻底，旧衣服或旧配饰还在 | `Exclude` 没点名旧衣旧配饰，或 `swap_strength` 偏低 | 先强化提示词 `Exclude`，把旧上衣、外套、项链、帽子逐一点名；仍不干净时，再把 `swap_strength` 从 `0.75` 提到 `0.85–0.90` |
| 只想换脸和发型，原衣服却被改掉 | 走了整套换装权重，或保留项没写清原服装 | 改用保衣换人：`swap_strength 0.75`，并把原视频衣服写进保留项 |
| 人脸发糊、不像参考图 | 参考图是三视图、侧脸过暗、背景太杂 | 换成正面清晰、单人、`#808080` 纯灰底参考图；不要用三视图拼图当主参考 |
| 第 1 秒闪回原脸，或后半段漂回原造型 | 换前换后边界不清，或 10 秒单段超出本机稳定时长 | 先补全 `retention_analysis` 与 `Exclude`；若发生在 10 秒后半段，退回 5 秒分段 |
| 手部崩坏、快速动作穿帮 | 原片动作过快、手部大面积出画或严重运动模糊 | 先换一段动作更干净、镜头更稳的素材；素材无法更换时，再换 `--seed` 重抽 |
| 动作发僵、颜色怪异、画面崩坏 | 叠加了第二个加速 LoRA，或采样参数被改掉 | 只保留 Pika H3 Flex `1.0`，确认 `lcm` 与 6 步 `ManualSigmas` |
| 画面清楚了但电脑开始卡死 | 这一档已经逼近本机红线 | 退回 `daily_sweet_spot`，把该规格写入 `hard_limits`，不要靠关提示继续硬扛 |

精调时继续遵守：固定种子便于对比；想看新的随机结果时必须显式更换 `--seed`；同一轮不要同时改参考图、提示词和权重。

### 路线 C：打造固定 IP 形象与多穿搭参考图库（自媒体 / 内容矩阵）

适合已经有一条满意成片、接下来要反复出同一角色的用户。

1. **先定母版。** 选一张特征鲜明、正面清晰的“母版脸 + 发型”参考图，做成 `#808080` 纯灰底。后续所有穿搭图都从这张脸衍生，避免每条视频换一张脸。
2. **再建图库。** 围绕同一张脸，准备多套不同穿搭 / 风格的中性灰底参考图，放入固定目录 `refs/`。与原视频服装在颜色、剪裁上反差越明显，整套换装的视觉冲击通常越强；但每张图仍须是单人清晰照，不要拼三视图。
3. **固定角色描述段。** 把该 IP 的脸型、发型、五官、常用妆造写成固定的 `subject_definitions` 基础段。每次新视频只替换场景段和动作段，以及本条要穿的衣服。
4. **一条视频只换一套主造型。** 先用日常主力档确认这条视频的动作和 `Exclude`，再决定要不要上画质上限档。
5. **命名要可检索。** 例如 `refs/ip_master_grey.png`、`refs/ip_outfit_red_sweater_grey.png`、`prompts/ip_base_subject.txt`。这样下一个智能体不用重新猜哪张才是母版脸。

这条路线的验收标准不是“又出了一条新视频”，而是：换了穿搭和场景之后，抽帧里仍能认出是同一张母版脸、同一发型。

### 路线 D：交还掌控权——把流程做成用户自己顺手的工具

适合已经跑通、但不想以后每次换素材都重新找智能体手敲命令的用户。目标是把本机已经锁定的参数交还给用户。

#### D1. 固定工作目录

在用户指定的工作根目录建立：

```text
h3-swap-work/
  inputs/      用户丢进来的原视频
  refs/        灰底参考图，含 IP 母版
  prompts/     六段式提示词
  prep/        prep_media.py 的输出
  outputs/     成片、抽帧对比图、拼接结果
  workspace_state.json
```

路径尽量用纯英文、无空格，减少 Windows 控制台乱码。

#### D2. 按本机锁定档位封装一键脚本

脚本里写死这台机器的 `daily_sweet_spot`（需要时再做一个 `quality_ceiling` 入口），不要每次再问分辨率和帧数。脚本至少自动完成：预处理 → 跑片 → 抽帧对比 → 如有原音轨则合音。

Linux / macOS 示例（按本机路径改 `SKILL_DIR`、`COMFY`、分辨率和帧数）：

```bash
#!/usr/bin/env bash
set -euo pipefail
SKILL_DIR="/path/to/skills/h3-swap-comfyui-deploy"
ROOT="$(cd "$(dirname "$0")" && pwd)"
VIDEO="${1:?把源视频路径作为第一个参数}"
REF="${2:?把灰底参考图路径作为第二个参数}"
PROMPT="${3:?把提示词文件路径作为第三个参数}"

python3 "$SKILL_DIR/scripts/prep_media.py" \
  --video "$VIDEO" --ref "$REF" --out-dir "$ROOT/prep" \
  --duration 5 --width 480 --height 864

python3 "$SKILL_DIR/scripts/run_comfy_swap.py" \
  --server http://127.0.0.1:8188 \
  --workflow "$SKILL_DIR/assets/workflow-api.json" \
  --ref "$ROOT/prep/ref_grey.png" \
  --video "$ROOT/prep/src_480x864_24fps_124f_mute.mp4" \
  --prompt-file "$PROMPT" \
  --width 480 --height 864 --frames 124 \
  --swap-strength 0.85 --seed 1489 \
  --out "$ROOT/outputs/out_5s.mp4"

python3 "$SKILL_DIR/scripts/make_compare_strip.py" \
  --source "$ROOT/prep/src_480x864_24fps_124f_mute.mp4" \
  --ref "$ROOT/prep/ref_grey.png" \
  --output "$ROOT/outputs/out_5s.mp4" \
  --times 1.0,2.5,4.0 \
  --out "$ROOT/outputs/compare_5s.jpg"
```

Windows 可做成 `.bat` 或 `.ps1`，逻辑相同：先 `prep_media.py`，再 `run_comfy_swap.py`，再 `make_compare_strip.py`。若用户要自己改 seed 或换装权重，只把这两个值留成可选参数，其余本机红线内的参数继续锁定。

#### D3. 网页界面速查卡

若用户更想在 ComfyUI 里手点：

1. 把 `assets/workflow-ui.json` 拖进 ComfyUI 浏览器窗口；
2. 提醒不要叠加其他加速 LoRA；
3. 另写一页只含**本机锁定参数**的速查卡，至少包括：模型路径、参考图路径、源视频路径、分辨率、帧数、seed、Pika H3 Flex 权重、Swap v1.5 权重、输出目录 `ComfyUI/output/video/`。

交付时告诉用户：以后换素材，只需替换 `inputs/` 和 `refs/` 里的文件，再运行这一条脚本或按速查卡操作。智能体的角色从“每次代跑”转为“用户卡住时再接手”。

---

## 智能体执行时的收尾清单

摸顶或拓展告一段落时，向用户报告并写回 `workspace_state.json`：

- [ ] L0 基线的耗时、峰值 VRAM、`min_free_ram_gb`；
- [ ] `daily_sweet_spot`、`quality_ceiling`、`hard_limits`；
- [ ] 每一档 `benchmark_runs` 的原始数字与 `verdict`；
- [ ] 用户这轮选择的拓展路线，以及已经交付的成片 / 脚本 / 速查卡路径；
- [ ] 下一次只需用户自己执行的最短步骤。

没有真实出片和抽帧对比，不要把某一档写成 `quality_ceiling`。没有写入 `hard_limits`，就不要让下一个智能体重新从高规格开始试。
