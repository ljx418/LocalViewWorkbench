# 原输入时基任务接续：集中纠偏与接线

在原可见Claude工作区 /home/administrator/orca/workspaces/LocalViewWorkbench/lvw-wf-mvp-01 接续042ba841597dfb7929097b2710983c7ff61ed56e。先核对HEAD和WIP，不reset/clean、不丢弃他人改动。原run/task/失败/账本保留。

用户已批准方案A，Agent小时从现在起仅估算与复盘指标，原30分钟/8小时不再触发停止；保留历史超时。新批准原文及范围见root包 reports/wf-mvp-a-01/temporal-input-01/option-a-continue.approval.json。所有模型次数、生产时长、429/审批拒绝、安全、清理和无进展停止条件仍有效。本包预计实现自检约1–2小时，只是估计。

读取root包同目录 independent-review/review.md 与 receipt.json，按TR-M1–4一次修正，不再重新规划制度。root包路径 /mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0。四项是一个集中包，不是四次交接。

1. timestamped_images在任何默认/转换前拒绝缺失、非有限、非正FPS；不要把旧25fps默认当可信分析时间。reader拒绝首帧非零或明确一致地标注偏移，数量/范围/单调/空输入有界。legacy语义保留。
2. 元数据记录实际成功的images/videos分支，区分reader局部的抽样/复制与下游未知行为。不承诺未测下游无重复。
3. 新模式拒绝Qwen会绕过模板/图片注入的控制前缀或特殊控制token；优先受控普通文本，不改Comfy核心。用实际安装tokenizer源码的有界AST/CPU替身验证有效图片绑定数及顺序，明确替身不能证明模型语义，不只检查FakeClip收到images参数。不加载权重。
4. 安装/回滚先完整校验目标、两个基线及候选hash；备份不可覆写，拒绝未知/混合状态，显式支持可识别的中断恢复。先在私有临时目录验证重复安装/第二文件缺失或被替换/中断恢复，不修改本机插件。不要扩建通用安装平台。

允许修改原 integrations/comfyui/temporal-reader-01/；lvw/backend/app/workflows/video.json仅显式选择reader_input_mode=timestamped_images；lvw/backend/app/engine_preview.py仅增加此模式对应注册能力检查/提交前拒绝及必要兼容元数据保留，不能重构媒体/任务/清理owner；lvw/tests/test_video_prompt_inputs.py及必要既有engine_preview相关测试仅对应模式能力门。报告放reports/wf-mvp-a-01/temporal-input-02/。生产提示词只保留现有ce版本，不针对参考视频答案改写。保留生成参数、frames_per_shot=3、max_side512及既有分析副本profile。图片路径不变，服务缺少新模式时视频明确不可用、不静默legacy降级。

直接自检：生产reader与节点的正常/关键负例、部署恢复临时目录行为、实际公开入口提交图和缺能力拒绝；运行相关既有快速测试一次，有失败在同一工作上下文修复，不反复跑全套GPU。类型/构建仅在确实影响UI时做，本包不改UI。原许可证与raw/人工稿边界保留。输出真实命令、退出码、patch/hash、候选SHA、工时与未决风险。精确git add+单个提交，不推送、不自签StagePASS。

本次实现+CPU交付后root将封存新候选和run05实际工具/模型/样本/端口/清理，再实施受控部署和一次真实运行；这是内部技术准入，不再找用户重复批准。worker本轮不得安装本机插件、启动模型/GPU/服务/浏览器、执行旧run04工具或消耗新尝试；不要擅自写runner/授权/账本。有限真实运行已获母范围及本方案授权，准备齐全后由root负责实际执行和独审安排。

首次429或真实审批拒绝立即停，不循环、不切供应商或root自动接手。连续两轮同路线无新证据停止并集中说明，不因取消Agent工时硬门限允许无限返工。公共合同/Schema/DB不改。READY_FOR_REVIEW后worker_done并关闭窗口。

Placement: this machine (local), the user named it.
