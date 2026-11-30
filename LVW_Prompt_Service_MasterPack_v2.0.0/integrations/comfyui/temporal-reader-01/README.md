# temporal-reader-01 · 带时间戳的镜头输入（分发包）

变更ID `CHANGE-TEMPORAL-INPUT-01` 的第一步：**只做源码与 CPU 准备**。
本包**没有安装、没有修改本机插件、没有启动任何服务/浏览器/模型/GPU**，本机
`/mnt/c/ComfyUI-aki-v2/ComfyUI/custom_nodes/ComfyUI-ReaVideoBreakdown/` 只读。

## 为什么是这个模式

本机已核实的代码事实：

- `rea_clip/vlm.py:188` 调 `clip.tokenize(user, videos=[batch], ...)`，没有 fps、没有时间戳。
- `comfy/text_encoders/qwen35.py:1254` 调 `self.video_embeds(v, kwargs.get("fps", 24))`：
  没有 fps 时默认 **24**。
- `qwen35.py:1227-1239` 的 `video_embeds` 按 **约 2 fps** 再取帧，且 `temporal_patch_size=2`
  相邻两帧合成一个时间片；3 个输入帧最终配对为 `[0,1]`、`[2,2]`，文字时间标记约 0.0/0.1 秒。
- 分析副本的 8 fps 不等于模型输入时基正确：**帧已经被抽过一次，模型又按 2 fps 再抽一次**。

当前视频 tokenizer 不能直接接收"每个非均匀采样帧的真实时间"，单传原视频 fps 仍会错配
已经抽过的帧再抽样。因此本包先提供**显式有序图片序列 + 逐帧时间表**这一最小方案：
它保留模型实际看到的帧，不再让模型猜时基；后续是否实现完整原生视频时标适配，
等真实证据再决定——**不先改 Comfy 核心 tokenizer、不换模型、不扩平台**。

## 模式

`reader_input_mode`（节点的可选输入，默认 `legacy`，**旧默认不变**）：

- `legacy`：与本包之前完全一致——镜头帧作为一个 video batch 传给模型，模型自行按视频路径采样。
  其限制（无逐帧时基、模型侧二次采样）在此明确登记，不被掩盖。
- `timestamped_images`：新候选。节点对每个镜头计算
  `time = (frame_index - shot.start_frame) / analysis_fps`，
  这是**分析副本**的时间（不是源片 PTS），随帧一起送给 reader。

`rea_clip/vlm.py` 的 `read_shot` 新增两个可选参数 `input_mode` 与 `frame_times_seconds`：

- 新模式下**不再二次均匀重采样、不复制短镜头帧凑数**；`max_frames` 超限直接报错。
- 逐帧时间必须在 `generate` 之前校验：数量与帧一致、finite、非负、单调不减、在镜头时长内；
  缺失/不一致/非法值一律拒绝，**不使用 24 默认值推算**。
- 送入方式为 `tokenize(images=[batch[i:i+1] ...])`（同一顺序），**不传 videos**；
  新模式下 `tokenize` 抛 `TypeError` 时**稳定报错**，不静默回落到 legacy。
- 提示文本列出 `Frame1=0.000s; Frame2=0.130s; ...`，并说明这是采样图序列、时间来自分析副本、
  不是源片 PTS。
- 结果附 `reader_input` 元数据（模式、发送方式、时间性质、帧数、时间列表、是否重采样/复制），
  **由生产代码生成，不由模型自述**；原始 VLM 文字、既有 rec、原 motion 估计与 unverified 来源保留。

## 候选 API 图片段（本包使用的接口）

`clip.tokenize(prompt, images=[...], system_prompt=..., skip_template=False, min_length=1, thinking=False)`
——即 `comfy_extras/nodes_textgen.py::TextGenerateV2` 的图片分支，本包只使用这一段，
不新增接口、不改 tokenizer 签名、不改权重与全局配置。

## 本轮修正（TR-M1..TR-M4）

- **TR-M1**：新模式需要真实有限的分析副本帧率，`fps` 缺失、非有限或非正时**在提交前拒绝**，
  旧的 25 fps 默认只留给 legacy；reader 要求时间的**首帧为 0**（时间以镜头起点为原点），
  分析副本中的偏移用单独的 `time_offset_seconds` 声明，并同时写进提示文本与元数据。
- **TR-M2**：元数据记录**真正成功的那条分支**（legacy 回落 images 时 `sent_as=images`），
  reader 局部的抽样/复制与下游未知的处理分开记录（`reader_local_*` 与
  `downstream_sampling="unknown"`），不再无范围地声称没有复制。
- **TR-M3**：新模式拒绝带控制前缀或控制 token 的提示（`<|im_start|>`、`<|vision_start|>` 等），
  并在 `generate` 之前**核对有效图片绑定数与顺序**：绑定的图片数必须等于送出的图片数，
  且顺序一致，否则拒绝而不是无声地送出一个没有画面的回答。
  `tests/installed_tokenizer_stand_in.py` 用 AST 读取本机安装的 tokenizer 源码，
  执行真实Qwen35ImageTokenizer模板和绑定方法，以仅映射视觉标记的CPU基类核对数量与顺序；**它不证明模型语义**。
- **TR-M4**：`deploy.py` 在写任何字节之前先校验目标、两个基线与候选哈希；
  备份**只在缺失时创建、永不覆写**；未知或无法由精确manifest解释的混合状态拒绝；
  中断的安装由状态文件识别，可以补完或回滚。部署行为只在**私有临时目录**里验证过。

## CPU 证明（`tests/test_temporal_reader.py` 与 `tests/test_deploy.py`）

驱动的是**候选包里的生产函数**（`read_shot` 与 `ReaVideoBreakdown.analyze`），用 FakeClip 与 CPU numpy 图像：

1. 真实三帧/三个不同时间按序到达 `tokenize(images=...)`，没有 videos、没有 fps24 路径，元数据同源；
2. 不规则间隔保留（0.000/0.130/0.500s），短镜头不复制帧，非法/缺时间在 `generate` 之前拒绝；
3. 新模式 `tokenize` TypeError 不触发 legacy 回退，`generate` 次数为 0；
4. legacy 调用语义保持（仍是 `videos=[batch]`，其 TypeError 回落到 images 的旧行为仍在），
   生成参数与输出解析未改写。

**假件边界**：FakeClip 只证明"送了什么"，不证明任何模型质量；未加载 torch/CUDA/模型，
未安装本机插件，未跑 Comfy。

## 目录

- `baseline/`：本机原 `nodes.py` 与 `rea_clip/vlm.py` 的原样副本与基线哈希。
- `candidate/`：带补丁的节点源码副本（仅必要节点源码，含原 LICENSE）。
- `patches/`：对基线的最小 unified patch（`nodes.py.patch`、`vlm.py.patch`）。
- `tests/`：CPU 测试（reader/节点、`installed_tokenizer_stand_in.py`、部署）。
- `deploy.py`：两文件的安装与回滚（哈希绑定、备份不覆写、拒绝未知状态、中断可恢复）。
- `logs/`：真实命令与退出码日志。`receipt.json`：本包收据。
