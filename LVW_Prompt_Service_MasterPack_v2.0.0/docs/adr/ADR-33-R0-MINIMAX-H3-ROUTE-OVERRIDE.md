# ADR-33：R0 与 V0-S3 新候选采用本机 MiniMax H3 NVFP4 路线

- 日期：2026-12-12
- 状态：产品路线已批准；适配器候选已完成离线实现、定向 CPU 检查及独立只读复核；尚未部署或由共享 Comfy 进程加载，未运行质量集或通过 R0/S3。
- 覆盖对象：ADR-23 对 R0/Q01 与 V0-S3/Q16 新候选的默认模型范围。
- 批准事件：`reports/r0-route-reconciliation-01/adr23-alternate-model-decision-02.approval.json`
- 被批准决策包 SHA-256：`27bf1e920d253e52342f50a58da2f278ea0b438d3cffe2b4a6ba2c4ad41e68ea`

## 精确范围

新 R0/Q01 与 V0-S3/Q16 候选使用本机已有文件：

`C:\ComfyUI-aki-v2\ComfyUI\models\text_encoders\qwen3vl_32b_heretic_minimax_h3_nvfp4.safetensors`

参考 SHA-256：`a166c7bbbe66a22065159e478335fee4a633c4a3e3bb34c8e8ac4cc91bf4996f`。此值来自批准包；每次真实运行前仍须从实际文件重新计算。不得下载、替换模型或把 H3 文件宣称为 Qwen3.5-9B。

本路线批准原因是 Qwen3.5-9B 在旧 Q01 运行中 NO-GO，且 MiniMax H3 使用不同的本机权重和原生视频 tokenizer 输入。新模型能否降低幻觉、改善动作理解或通过固定质量门槛尚未验证。

## 适配义务

MiniMax tokenizer 不消费 ReaVideo `videos=` 参数。H3 视频候选必须使用其原生输入：

`minimax_ref_items=[{"type":"video","data":frames,"timestamps":analysis_copy_times}]`

ReaVideo 候选 `minimax-native-video-01` 为附加 reader mode，不改变旧的 `legacy` 或 `timestamped_images` 行为。新 mode 必须在调用 `generate` 前验证：

- 分析副本帧数、时间值、顺序和镜头局部时间基有效；
- tokenizer 输出实际绑定的 temporal video block 数量正确；
- 每个 temporal block 的两帧与输入顺序、内容精确匹配；奇数帧按 MiniMax temporal patch 要求重复末帧，并记录该补齐；
- 任一缺帧、错序、错误模式或绑定不可读均 fail-closed，不调用 `generate`，不静默退回静态图片。

MiniMax tokenizer 将相邻帧组成 temporal pair，并将两帧给定时间的平均值写作视频时间锚点。该时间以分析副本镜头首帧为零点，不是源文件 PTS。输入稀疏，不能据此声称整段连续动作均被观察。下游处理如无法从 Comfy 公开结果核验，须报告 unknown。

候选工作流同时绑定 H3 checkpoint 文件名、`CLIPLoader.type=minimax` 与视频 `reader_input_mode=minimax_native_video`。图片候选使用相同 H3 checkpoint 与 MiniMax loader，但走明确的图像输入。

## 兼容与历史

- ADR-23 其他产品原则、MVP 结构、安全约束及原 1 Agent·天预算历史保持不变；原文留作历史决策记录。
- 旧 Qwen3.5 权重、legacy 工作流、旧 Q01 运行、失败结果、NO-GO、固定分母和收据均保留；不与新 H3 campaign 混合计分。
- 当前 execution-control 坐标不因模型路线批准或候选代码而增加 R0/S3 完成数。
- 本 ADR 不批准 H3 模型质量 PASS、R0/S3 Gate0 激活、Stage PASS、V0 人工签署或发布。

## 共享 Comfy 边界

复用用户管理且可能共享的 loopback ComfyUI。LVW 不清队列、不插队、不取消他人任务、不调用全局 interrupt/free、不卸载模型、不停止或重启既有服务。适配器部署文件不会令已运行进程自动加载新代码。需要重载时，必须停在 Windows 操作者部署门槛；不得由 LVW 自动重启或误报节点已生效。

## 当前实现候选与门槛

实现包位于 `integrations/comfyui/minimax-native-video-01/`，包含节点源码候选、H3 图工作流候选、CPU 检查、哈希绑定部署/回滚脚本。CPU 结果只能证明本机 tokenizer 源码结构和适配器输入绑定；不能证明 Comfy 节点已注册、checkpoint 可加载、模型质量或真实逐镜头体验。

后续真实运行仍须按当前母授权签发新有限子收据，绑定候选、实际模型哈希、Comfy 与节点版本、工作流哈希、样本、loopback 端口、预算与清理责任。Q01 仍为 12 图+6 视频、阈值 10/12、5/6、关键幻觉 0；最多一次新完整有效尝试。旧失败不能重放，也不能用于降低门槛。
