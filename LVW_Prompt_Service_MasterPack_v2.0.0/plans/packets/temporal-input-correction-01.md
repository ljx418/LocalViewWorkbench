# 输入时基纠偏：第一步源码与CPU包

用户2026-11-30在动作概述/精细动作技术分析后批准“继续按顺序推进”。顺序：核实/修正实际输入时基与二次采样→动作概述真实验证→选定镜头的密集帧局部试验→仍不足才评估新组件。不得解释为批准降质量、下载/换模型或重放旧run04。

本次先完成第一步可复用实现。沿原可见Claude工作区，HEAD应为ce277fcd8ec0f0ef58e63743973437a6de5f8ac8；主3ea46db5与该候选差异保留，不checkout/reset/clean。原Run/Task链、失败、8小时Agent账本与母授权累计量不清零。原live run04已终态，禁止执行原run04及其sealer。

## 已核实代码事实

本机 /mnt/c/ComfyUI-aki-v2/ComfyUI/custom_nodes/ComfyUI-ReaVideoBreakdown/nodes.py 对镜头均匀取frames_per_shot帧并传read_shot；rea_clip/vlm.py调用clip.tokenize(videos=[batch])没有fps/timestamps；本机comfy/text_encoders/qwen35.py的视频处理缺fps时默认24，并内部按约2fps二次取帧。3输入帧最终配对[0,1],[2,2]，文字时间标记约0.0/0.1秒。分析副本8fps不等于模型输入时基正确；源码推导不是已验证的唯一误识别根因。

## 最小设计与权限边界

不改Comfy核心tokenizer、权重、全局配置，不引入新模型/框架/运行平台。原legacy视频调用模式保留并明确登记其限制。为原Rea节点增加可选reader_input_mode，旧默认legacy不变；新候选timestamped_images为显式有序图片序列，不冒充原生video embedding，不通过TypeError静默选择。

为何先用该模式：当前视频tokenizer不能直接接收每个非均匀采样帧的真实时间；单传原视频fps仍会错配已经抽过的帧并再抽样。显式多图+逐帧时间表可最小化保留模型实际观察，后续再按证据决定是否实现完整原生视频时标适配，而不是先改核心或无限扩平台。

- nodes.py选择每镜头帧时，同步计算time=(frame_index-shot.start_frame)/analysis_fps，传入read_shot；这里是分析副本的时间，不叫源PTS。
- read_shot新增可选frame_times_seconds及input_mode；新模式必须验证数量与帧一致、finite/单调非负/在镜头范围内，拒绝缺失/不一致/非法值。只允许0秒起始的局部时间或明确标注偏移，不能使用24默认值推算。
- 新模式按同一顺序传images=[batch[i:i+1]...]，文本列出Frame1/2/...及其时间、明确是采样图序列；不传videos，不进行第二次均匀重采样、不复制短镜头帧凑数。超max_frames拒绝或明确经caller采样后绑定，不能偷偷再抽。图像尺寸保持现有界限，不改模型生成参数。
- 在结果中附reader_input元数据：模式、分析时间性质、帧数、时间列表、重复/重采样情况。保留原始VLM文字、既有rec、原motion估计及unverified来源，不把未知动作补成事实。输入元数据为生产代码直接生成，不由模型自述。
- legacy代码不自动切到新模式，原fallback行为仅legacy可保留；新模式不支持时稳定报错，不偷偷改成其他输入。不能仅写占位符/README宣布正确。

## 允许文件与交付

在产品包 integrations/comfyui/temporal-reader-01/ 内形成可审查的分发包：原节点两个文件的基线hash、最小unified patch或明确的新文件、安装/回滚说明、候选API图片段、少量CPU测试、日志与收据。保留原许可证。只复制/准备必要节点源码，不复制Comfy、模型或大媒体。实际本机插件文件本轮只读，**不安装/不修改**。

产品backend、frontend、原固定图、schema/DB/Job、授权/清理owner、原run与收据均禁止改动。可以在reports/wf-mvp-a-01/temporal-input-01内写交付说明。本轮不要修前端、重构模板、写通用执行器或安排GPU运行。

## CPU验收与时间

本次最多30活跃Agent分钟，计入既有8小时剩余量，停止条件是真实上限而非事后如实报告；若到点，交付已有工作和未完成项，不继续超时。root本轮另保守计提900秒，不增加原8小时。确认总余量不足则在CPU前停止并报告。

复用实际reader函数，通过可控FakeClip/CPU图像证明：
1. 真实三帧/三个不同时间按序到达tokenize(images=...)，无videos/fps24路径；metadata同源。
2. 不规则时间间隔保留，不等距重构；短镜头不复制帧；非法/缺时间在generate之前拒绝。
3. 新模式tokenize TypeError不触发legacy回退，generate为0；无模型调用的假件测试不能声称质量通过。
4. 旧legacy调用语义保持；实际生成参数、输出解析和未核实motion不被改写。

不要运行纯常量存在测试替代生产调用。无需导入全Comfy或加载torch/CUDA/模型；通过局部注入测试同一生产函数，明确假件边界。核对原Qwen算法可用AST抽取/纯CPU形状假件，不能以另写一份算法证明其运行已正确。

首次429/审批拒绝立即停，不自动切供应商或root接手。本轮模型/GPU/服务/API/浏览器/下载/外部请求/本机插件写入均0。后续真实验证需root绑定实际补丁安装状态、候选、样本、模型及剩余母预算后派生有限子收据；旧包没有新尝试，不能偷用旧run槽位。

提交单个源码候选（精确add、不推送），交付真实命令与退出码、生产函数驱动证明、基线/补丁/候选hash、实际耗时、未决点。只READY_FOR_REVIEW，worker_done后关闭窗口，不自签StagePASS。
Placement: this machine (local), the user named it.
