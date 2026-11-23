原Task/Run继续，root已审查7fdf源码并核对9873e5f7导航交付。只授权CPU25同候选完整418离线CPU回归一次（183+原13套235），不先逐节点再重复全量。
先核对seal.json的ACK/request/controller三项SHA、有效期和候选，随后仅执行：
/usr/bin/python3 -B /mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0/reports/workflow-rebaseline-2026-11-15/opt-b-14-trusted-stop-cancel/bounded_exec.py /mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0/reports/resource-cleanup/next-profile/cpu-feedback-25/request.json
原执行器硬限290/1/1已静态核对，request290/0.5/1；单线程CPU，0模型/0native/0正式checkpoint，原账不访问，GPU hold继续。禁止额外import/collect/repro/测试/包装，禁止改源码/收据/执行器/guard/封存副本。首次429或审批拒绝即停，不重试或换路线。
生产stop断言保留，观测须在fixture cleanup前取得。缺少显式transport.close本身不等于实际未关闭，不预判结果，以真实Oracle为准。不抑制stderr，不把夹具善后当生产证明。
汇总实际收集/所有结果/退出码/原始stderr与子进程管道清理，一次报告全部失败。通过且清理证据完整后直接隔离独审，不再常规owner重跑；若有新阻断先集中根因裁决，不自行修源或扩大矩阵。原4Major/189/29/预算不变，不签Stage PASS。保持Task开放，不worker_done，执行后源与收据保持冻结。
Placement: this machine (local), original visible ClaudeCode window.
