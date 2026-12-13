# Comfy工作流与本机权重只读审计

日期：2026-12-13  
审计范围：用户明确授权读取的两份Comfy工作流、`ComfyUI/models`下的权重文件名/大小及已安装自定义节点源码；未启动ComfyUI、未加载模型、未提交队列、未读取旧工作流的ShowText结果作为证据。

## 1. 关键结论

V0-LU应以本机已存在的 **Qwen3.5-9B原生Comfy VLM路线** 为统一基准：图片调用 `CLIPLoader → TextGenerateV2`；视频调用 `LoadVideo → GetVideoComponents → ReaVideoBreakdown`。图片和视频共享同一权重与`type=minimax`，视频镜头切分、镜头内帧采样、画面读取、提示词生成及运动量测由不同职责完成。

用户提供的“H3本地提示词增强器”使用另一套QwenTE/llama.cpp节点和Qwen3.8-VL 27B GGUF+mmproj，可作后续可选提示词整理研究；它不是现成的视频拆镜/时间线引擎，不应在V0主链增加第二次推理。

这项结构核验把模型路线收敛为可实现的候选，但尚未证明LVW当前候选已真实调用成功或语义质量合格。真实运行前仍需核对目标Comfy服务的节点注册、模型存在/hash、当前候选、媒体、预算与有限运行授权。

## 2. 用户提供的反推工作流

来源文件（Windows）：`C:\ComfyUI-aki-v2\ComfyUI\user\default\workflows\00_整合包对比\备份\Comfyui反推视频工作流.json`  
SHA-256：`374bd6d152fbc03e2a6e32ddd67270c92499b0d09bcca643619bc76ac8b07003`

工作流的核心边为：

```text
LoadVideo
  └─ GetVideoComponents.images ──> ReaVideoBreakdown.images
CLIPLoader(Qwen3.5-9B-abliterated_int8_convrot.safetensors, type=minimax)
  └─> ReaVideoBreakdown.clip
ReaVideoBreakdown
  ├─ video_md
  ├─ breakdown_json
  ├─ prompts（逐镜头提示词）
  ├─ summary / shot_count
  └─ keyframes
```

### 实际职责拆分

- `GetVideoComponents`解码视频并输出图像批次、实际FPS及音频/元信息。用户提供的GUI JSON中FPS输出没有连到反推节点；应复用本机反推skill的API图，把真实分析副本FPS接入节点，不能依赖25 FPS默认值。
- `ReaVideoBreakdown`先用帧差/镜头检测切分，再在每个镜头采样有限帧交给Comfy原生VLM文本编码器生成描述与逐镜头video prompt。输出结构化JSON、文本、镜头数与关键帧。
- 其OpenCV运动字段是图像位移/缩放量测的近似，不是相机传感器数据，也不能将主体移动等同于摄影机运动。
- 当前GUI JSON中保存了`ShowText`旧显示内容和一条无效null link；这些不是当前运行结果或验收证据。只复用节点图结构/参数，不读取这些历史显示值。
- 用户提供的JSON保存为`reader_input_mode`默认legacy，且FPS未接线。安装源码还提供`timestamped_images`和`minimax_native_video`输入模式，但本次不假设它们已被当前目标工作流采用；若后续选用，必须明确核对时间基准、模型模板兼容和真实结果，不偷偷改路由。
- 视频分析不包含音频理解。稀疏采样可能遗漏短动作；展示范围应标明分析副本帧率、采样数及其限制。

本机反推skill的API workflow进一步确认FPS连接、中文输出和参数：`frames_per_shot=3`、`max_length=2048`、`temperature=0.2`、`language=zh`、`max_side=512`，来源为`C:\ComfyUI-aki-v2\ComfyUI\user\default\workflows\02_视频与图片提示词反推\skills\comfy-media-prompt-reverse\assets\video_api.json`。这些是参考初值，不等于LVW运行配置已验证。

只读来源指纹：`video_api.json` SHA-256 `16c3b8023324e7c339b8cac5a9477ab2016c5a9f3cf1605c0fd314d47ffe0adb`；`image_api.json` SHA-256 `676cb5426263fab735d6d4a8fea914705e56813b1faf10d957665f8b813f5680`。两份文件来自本机 skill 资产目录；生成/执行前仍须以目标运行端工作流和当前候选重新绑定。

## 3. 图片工作流

本机同一反推skill的`image_api.json`使用：

```text
LoadImage → TextGenerateV2.images.image1
CLIPLoader(Qwen3.5-9B-abliterated_int8_convrot.safetensors, type=minimax)
  → TextGenerateV2.clip
TextGenerateV2.prompt → ShowText
```

提示要求以中文、JSON格式返回可见观察、构图/机位、正向与负向提示建议及不确定项；明确禁止猜身份、焦距、对白或画外事件。LVW应把模型原始文本与可编辑人工稿分开，解析失败时保留原文并给出状态，不得用“修好JSON”覆盖模型原始输出。

文件：`C:\ComfyUI-aki-v2\ComfyUI\user\default\workflows\02_视频与图片提示词反推\skills\comfy-media-prompt-reverse\assets\image_api.json`。图像API图的权重和CLIP类型与视频skill API图一致。

## 4. 提示词增强工作流（非V0主路由）

来源文件（Windows）：`C:\ComfyUI-aki-v2\ComfyUI\user\default\workflows\98-学习中的工作流\BV1HQ1azoEFp-S3+ 10Eros Max V1+ Singularity V2\MiniMax H3 本地提示词增强器.json`  
SHA-256：`6f6e20bf263392f406709ff08761c6b13848bc77e245d3d7f08498dda85e0851`

节点关系：`MultiImageLoader → QwenTE_ImageInfer`；`QwenTE_ModelLoader → QwenTE_ImageInfer`；`QwenTE_SkillLoader(H3视频提示词编写) → QwenTE_ImageInfer`，并将用户文本作为提示词输入。GUI输出经过ShowText展示。

- 模型为本机`models/LLM/qwen3.8/Huihui-Qwen3.8-27B-abliterated-Q4_K.gguf`和配套`mmproj-model-bf16.gguf`，由`comfyUI-llama-TE`经llama.cpp加载；并非上述Qwen3.5-9B原生Comfy CLIP路线。
- 节点最多接收多张图片并依据Skill与输入文本生成/改写提示词；它可以研究为未来人工显式调用的整理步骤，但会额外增加模型动作、耗时和二次改写幻觉风险。
- 不能用这个图片提示词增强器代替视频镜头分割、时序连接或每镜头真实时间依据；V0不把它串在反推主链中。
- 节点没有视频输入；图片批次也不自动形成有序时间视频语义。

## 5. 本机相关视觉/语言权重盘点

只读文件盘点位置：`C:\ComfyUI-aki-v2\ComfyUI\models`。大小是磁盘文件大小；模型格式名和文件存在不代表已由LVW兼容调用。

| 文件/权重 | 大小（约） | 可见用途/当前结论 |
|---|---:|---|
| `text_encoders/Qwen3.5-9B-abliterated_int8_convrot.safetensors` | 9.47 GB | 两份反推API图实际引用；V0主候选，仍待运行核验 |
| `text_encoders/qwen3vl_8b_bf16.safetensors` | 17.53 GB | 视觉文本编码器候选；提供工作流未引用，不优先于已有9B完整图 |
| `text_encoders/qwen3vl_4b_fp8_scaled.safetensors` | 5.24 GB | 视觉文本编码器候选；提供工作流未引用 |
| `text_encoders/qwen3vl_32b_heretic_minimax_h3_nvfp4.safetensors` | 15.68 GB | 此前在当前Comfy 32B文本生成路径结构不匹配；不重复旧失败运行 |
| `text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors` | 15.69 GB | 同一当前路径结构不匹配；文件存在不改变结果 |
| `text_encoders/qwen3vl_32b_minimax_h3_int8_convrot_uncensored.safetensors` | 26.36 GB | 同一当前路径结构不匹配；文件名“uncensored”不证明当前节点兼容 |
| `text_encoders/Sulphur-3/qwen3vl_32b_minimax_h3_w4a8_int8down.safetensors` | 19.34 GB | 未见两份参考图引用；需单独证实节点兼容，不作为当前V0路线 |
| `models/LLM/qwen3.8/Huihui-Qwen3.8-27B-abliterated-Q4_K.gguf` + `mmproj-model-bf16.gguf` | 约16.81+0.93 GB | QwenTE提示词增强路径明确引用；与VLM CLIP视频节点的接口不同 |
| `models/LLM/Qwen3.5-4B-Q4_K_M.gguf` + `mmproj-Qwen3.5-9B-Uncensored-HauhauCS-Aggressive-BF16.gguf` | 约2.74+0.92 GB | 名称暗示兼容不够；未在参考工作流中引用，不可仅凭文件名组配 |
| `text_encoders/qwen_3_4b.safetensors`、`models/LLM/Qwen3-14B-Q4_K_M.gguf` | 8.04 / 9.00 GB | 未证明能接收目标视觉输入；不符合V0视觉模型资格 |

另有大量图像/视频扩散、VAE、LoRA、超分、TTS、ASR和人脸模型。它们不是提示词反推主模型，不能被误列为替代VLM。完整读取范围仍可由用户授权，但本次不需要对每个无关生成权重逐一解包。

## 6. 方案冻结建议（按本次用户决定更新）

1. V0-LU主候选固定为参考API工作流已经选用的`Qwen3.5-9B-abliterated_int8_convrot.safetensors` + `type=minimax`：图片`TextGenerateV2`，视频`ReaVideoBreakdown`；避免先测试另一个没有被参考图绑定的8B模型。
2. 从参考API图移植节点关系与参数，不复制历史GUI节点显示内容；视频必须传真实FPS，LVW仅轮询/取消自己的prompt_id，不控制用户Comfy进程或共享队列。
3. Qwen3.8-27B QwenTE路线只记录为可选后续提示词整理研究。V0先要求基础模型输出可编辑，不引入第二次推理。
4. 所有模型文件在真实任务启动前按文件路径、体积、SHA-256及Comfy节点`object_info`重新绑定。既有sealed证据已记录该9B权重SHA-256 `e7ba909fd9d9e2557eb566e00ffb34226706f3e7425dc3f187246382edc282f6`、大小9,471,076,556 B，本轮未重算；真实运行前须现场重新计算并核对。本轮未执行真实推理。
5. 模型和提示词不因成人/裸露类别拒绝；提示语只基于画面可见事实，未知留空，不推断身份、年龄、同意状态或镜头外情节。无拒答/精度承诺。

## 7. 与LVW当前工作树的差异（只读核对）

当前dirty worktree里`lvw/backend/app/engine_preview.py`定义了：

- 默认profile `comfy-minimax-h3-32b-v1`，工作流根目录直接读取`workflows/image.json`和`video.json`；模型指向H3 32B。
- legacy profile `comfy-qwen35-9b-v1`，读取`workflows/legacy_qwen35/{image,video}.json`；其9B workflow已复用上方API图节点和权重。
- legacy视频图为中文，使用`timestamped_images`、真实FPS，镜头最多3帧且含逐帧观察/依据提示；实现会先探测live `object_info`是否支持所需输入模式。

本轮读取的本地代码SHA（仅作为脏工作树观测，不是候选冻结manifest）：

| 文件 | SHA-256 |
|---|---|
| `lvw/backend/app/engine_preview.py` | `616156bbf639524aeed4cbc71a5c08d45e5a951b6e56d1a026ec2a0d1c5761f3` |
| `lvw/backend/app/workflows/legacy_qwen35/image.json` | `e16490b46ea86a87963a8a793c5f03a2ec060d51bffca70b19a52ba25b1dd66b` |
| `lvw/backend/app/workflows/legacy_qwen35/video.json` | `ccbe9892dd38d56c857a577d20aa235c9c982f025f181b49e37d324b8c086c29` |

所以实施重点是审核`comfy-qwen35-9b-v1`现成配置、把它明确设为V0-LU默认候选并确保UI不误报H3就绪，而不是复制一套全新反推适配器。候选文件和未提交内容必须先按单包冻结；不改当前execution-control来假装已切换。

## 7. 状态与待验证项

- **已设计/有依据**：两个API工作流、节点职责、引用权重、采样/输出结构；Comfy插件源码接口与输出字段。
- **未实现确认**：LVW当前candidate是否准确构造同等图、是否加载这两个工作流所需custom nodes、前端模型状态是否真实、结果是否与本次history绑定。
- **未验证**：9B对图片/视频的真实运行、成人素材是否拒答、输出准确度、冷启动耗时、60秒负载。
- **不得宣称**：V0-LU机器验收已通过、Q01/Q16通过、用户已签V0，或H3提示词增强路径已经集成。

## 8. 审计范围与复核边界

两份用户指定工作流、两份参考API图、已安装`ComfyUI-ReaVideoBreakdown`源码和本机相关模型文件目录均做了静态只读检查。GUI工作流哈希与API图哈希已记录；没有对全部权重逐一计算内容哈希，没有启动ComfyUI、加载权重、发送prompt或执行LVW真实媒体链。权重兼容性仅按工作流引用关系与现有LVW脏工作树候选配置判断，不能替代运行验证或独立审查。
