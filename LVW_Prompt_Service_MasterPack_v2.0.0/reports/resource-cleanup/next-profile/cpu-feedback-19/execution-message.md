CPU19 ROOT ACK：原Task task_8a1f96ceb8f3 / dispatch ctx_fe422181d8b5，候选冻结1efbb1ef31fee9b7f6a29762fc713d13c194a333。root已核对CPU18四项实际通过、1peer正常回收/forced0、stderr0字节；三旧fixture达到原Oracle，但历史CPU17 transport异常只在小集合未重现，不是已关闭。

现准一次完整387离线CPU复验（原351+36新增，152候选节点+13原套件235），新私有根/DB/输出，989候选输入和当前AST peer摘要重核。不与CPU17的384或CPU18的4个通过拼接。

本次同一完整运行保留PYTHONASYNCIODEBUG=1、PYTHONWARNINGS=always::ResourceWarning、PYTHONTRACEMALLOC=1，以保留可能的peer PID、节点/创建栈、管道线索；不另拆诊断批次、不改测试事件循环组织、不屏蔽stderr。真实进程reap与管道transport关闭分开判断。若警告未重现，只能写“当前完整运行未重现”；历史失败仍保留，供独审评估，不凭此修改生产owner或宣称根因已修。

先核对本目录seal.json的controller/request/ACK SHA、ACK有效期、GPU hold ACTIVE及controller输出目录未存在。精确执行一次：
python3 -B /mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0/reports/workflow-rebaseline-2026-11-15/opt-b-14-trusted-stop-cancel/bounded_exec.py /mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0/reports/resource-cleanup/next-profile/cpu-feedback-19/request.json

GPU hold不变：0真实GPU探测/回收/模型/native exe/浏览器/重解码/网络/原累计账动作，不触碰他人进程。顺序pytest，BLAS/OMP/MKL各1线程；wall240/term0.5/kill1；不是OS sandbox，不是正式Stage真实完整checkpoint。不额外collect/import/repro/重跑，不修改source/导航tip/ACK/guard；首次429/审批拒绝立即停。

报告实际387 collection/outcomes/exit/耗时、所有子进程reap/forced、stdout/stderr及ResourceWarning/创建栈线索；失败一次集中汇总。无论结果候选保持冻结，以status/merge_ready回报后等root，原Task开放、不提前worker_done，不自行修源码或追加测试。独审、真实验证、人工签署仍独立，不自签StagePASS。CPU成功不解除GPU hold。

Placement: this machine (local), original visible ClaudeCode window under active user GPU hold.
