# MiniMax H3 换人 / 换装提示词与素材规范

本手册整合了 `FX-FeiHou` 中文六段式规范、`Alissonerdx` 角色替换细节要求，以及我们在本地 `Swap v1.5 + Pika H3 Flex` 实测中验证过的换装边界经验。

## 一、为什么不能只写“把人换成图 1”？

1. **H3 Ref2VA 强依赖固定六段式结构与规范标签**：必须保留以下 6 个英文段落名和 `<Picture 1>`、`<Video 1>`、`<Subject 1>` 标签（大小写、空格和编号必须精确；**不要**写成 `@图片1` 或 `[Picture 1]`）。正文用**中文或英文**都可以。
2. **泛称必然漏细节**：只写“the character”或“图中的人”时，模型极易沿用原视频的发型、项链或上衣。必须把目标人物的**脸型、发型发色、服装款式材质与颜色**具体列出来。
3. **换装成败取决于明确边界**：必须用三处配合把旧造型“挡在门外”：
   - `subject_definitions` 与 `retention_analysis`：写全目标服装并标 `fully_preserved from <Picture 1>`；
   - `retention_analysis`：把 `<Video 1>` 标为 `weak_reference`，并加 `Exclude` 点名剔除原脸、旧发型、旧上衣、旧配饰（如项链/帽子）；
   - `detailed_description`：用 `Instead of ...` / “不再是……而是……” 对照句式写明换前换后，并描述新服装材质如何承接原视频的环境光（冷光/暖光/窗光/棚拍漫射光）。

## 二、六段固定字段速查

| 字段名（保留英文） | 必填要点 |
| :--- | :--- |
| `subject_definitions:` | 定义 `<Subject 1>`（来自 `<Picture 1>` 的五官、发型、衣服），声明不复制参考图姿势与灰底；另起一行具体写出 `<Video 1>` 的场景、陈设、光线方向与色调，写明“背景全部来自 `<Video 1>`，保持原样”。 |
| `summary:` | 以 `[video editing + reference generation]` 开头，一句话总述从第一帧到最后一帧完成替换，标明留什么、换什么。 |
| `retention_analysis:` | 分两行：`<Subject 1> (throughout [Shot 1]): ... fully_preserved from <Picture 1>`；`<Video 1> (throughout [Shot 1]): ... weak_reference from <Video 1>. Exclude ...`。 |
| `detailed_description:` | 以 `[Shot 1]` 开头，强调“从第一帧起就已是 `<Subject 1>`”，写出换前换后对照、新服装褶皱与光线融合、人物跟随原片动作节奏。 |
| `overall_soundscape:` | 一句话描述安静环境底噪或轻微动作声（静音预处理工作流中保持简短克制即可）。 |
| `non_diegetic_music:` | 写 `N/A`。 |

## 三、三种典型场景怎么选模板？

1. **只换脸 + 发型，保留原视频衣服** → `assets/prompt-templates/face_hair_swap.txt` + `Swap v1.5 = 0.75`
   - 把原视频服装明确写进 `<Video 1>` 的保留项里，`Exclude` 只剔除原人物的脸和旧发型。
2. **脸 + 发型 + 衣服整套替换** → `assets/prompt-templates/full_outfit_swap.txt` + `Swap v1.5 = 0.85`
   - 把参考图衣服完整写进 `<Subject 1>`，`Exclude` 点名剔除原视频旧上衣、外套、领口或配饰，`detailed_description` 写清光影融合。
3. **双人/多人画面中只换其中一人** → `assets/prompt-templates/two_person_target.txt`
   - 用 **“位置 + 原外观 + 动作”三元组**锁定目标（例如“画面左侧身穿白色夹克、面向镜头挥手的人”），同时单独交代另一位未被替换人物的特征，声明“保持原貌，不串扰”。

## 四、素材挑选与预处理铁律（已实测）

- **参考图（`<Picture 1>`）**：
  - **单人清晰照优先于三视图拼图**：三视图拼图信息分散，实测容易造成面部发糊或比例漂移。
  - **中性纯灰底 `#808080`**：带完整实景背景的照片容易被 H3 当作关键帧整张照搬；建议去背景后铺 `#808080` 纯灰底（`scripts/prep_media.py` 可自动把透明 PNG 合成到 `#808080`）。
- **源视频（`<Video 1>`）**：
  - **先切 5 秒（124 帧）验通，再拉长到 10 秒（243 帧）**：遵循 H3 帧数网格 `17k + 5`（24 fps）。
  - **分辨率必须为 16 的倍数**（推荐竖屏 `480×864` 或横屏 `864×480`，先在低分辨率验稳身份与换装，再考虑高分辨率或二段放大）。
  - **必须静音预处理**：先用 `prep_media.py` 剥离原音轨，避免音频长度不一致引发截断或节奏漂移。
