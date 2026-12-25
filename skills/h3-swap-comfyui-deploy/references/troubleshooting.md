# 排错清单（症状 → 根因 → 修复）

| 症状 | 常见根因 | 修复做法 |
| :--- | :--- | :--- |
| **OOM 爆显存 / 系统内存卡死（RAM thrash）** | 12–16 GB 显存下选了 `bf16` 或 `qwen3vl_int8`，或一次跑 10 秒 / 768p 以上高分辨率 | 切回 `qwen3vl_nvfp4_awq` + `ref2va_pruned_w6a8`（12 GB）或 `int8_convrot`（16 GB），先降回 `480×864` + `124` 帧（5 秒）；关闭浏览器多余显存占用。 |
| **第 1 秒闪回原脸，或后半段发型/衣服漂回原视频** | 提示词没写清换前换后边界，或 `Swap v1.5` 权重偏低 | 检查 `retention_analysis` 是否把 `<Video 1>` 标成 `weak_reference` 并写全 `Exclude` 剔除旧发型/旧衣服；把 `Swap v1.5` 从 `0.75` 提到 `0.85`（换装时）再测。 |
| **人物五官发糊、不像参考图、身份漂移** | 参考图用了三视图拼图、分辨率太低或背景太杂乱 | 换成**单人正面/微侧清晰照**，抠图后放上 `#808080` 中性纯灰底（用 `scripts/prep_media.py`）。 |
| **动作发僵、画面崩坏、色彩怪异** | 同时启用了两个步数蒸馏加速 LoRA（如 `Pika H3 Flex + Turbo` 或 `Flex + DMAD`），或没用 6 步 `ManualSigmas` | 只保留 **1 个**加速 LoRA（`Pika H3 Flex = 1.0`），确认采样器为 `lcm`、`ManualSigmas` 为 `1.0, 0.972973, 0.923077, 0.8, 0.571429, 0.333333, 0.0`、`BasicGuider`。 |
| **报 `MiniMaxH3ReferenceToVideo` 或 `LoadVideo` 节点不存在** | ComfyUI 版本过旧（低于 0.37.0）或依赖未同步 | 不要覆盖旧环境，在独立目录安装/更新最新正式版 ComfyUI，并用该目录自带 Python 重新安装 `requirements.txt`。 |
| **报 `int8_convrot` CUDA kernel / 算子不支持** | 当前 PyTorch / CUDA 版本过旧 | 优先升级到支持 CUDA 12.8/13.0 的 PyTorch；若暂不升级，把主模型换为 `minimax_h3_ref2va_pruned_fp8_scaled.safetensors`。 |
| **报分辨率不合法或边缘裁切错位** | 输入视频宽高不是 16 的倍数，或帧数不符合 `17k + 5` 网格 | 始终通过 `scripts/prep_media.py` 预处理（默认 `480×864`、`24 fps`、`124` 或 `243` 帧）。 |
| **双人视频里把另一个人的脸/衣服也改了** | 提示词只写“把人换成图 1”，没有锁定目标 | 改用 `two_person_target.txt` 模板，用“位置 + 原外观 + 动作”三元组锁定目标，并单独写出另一位人物“保持原貌”。 |
| **生成视频长度漂移或音画不同步** | 源视频带变帧率（VFR）或原音轨长度与画面不一致 | 用 `prep_media.py` 强制恒定 `24 fps` 并剥离原音轨（静音）后再送入工作流。 |
| **下载的模型只有几 KB / 加载报 safetensors header 错误** | 下到了 Hugging Face LFS 指针文件或网页错误页 | 运行 `verify_models.py --verify-sha256`，按提示重新用 `hf download` 或 `curl -L` 下载。 |
| **Windows 路径中文/空格或控制台乱码** | 路径含特殊字符或 PowerShell 默认编码非 UTF-8 | 工作目录和 ComfyUI 路径尽量用纯英文无空格路径；PowerShell 中运行前设置 `$env:PYTHONUTF8="1"`。 |
| **重跑脚本时瞬间秒出旧视频（缓存命中）** | 固定 `seed` 下所有输入完全一致，ComfyUI 直接返回缓存 | 对比调参时一次只改一个变量；想看新随机结果请显式更换 `--seed`。 |
