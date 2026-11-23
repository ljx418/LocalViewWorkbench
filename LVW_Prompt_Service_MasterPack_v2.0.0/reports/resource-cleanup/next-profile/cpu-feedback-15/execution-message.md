CPU15 ROOT ACK：原Task task_8a1f96ceb8f3 / dispatch ctx_fe422181d8b5。已核对CPU14原始37节点30PASS/7FAIL，431子进程全部回收，其中2个guard强制回收；旧失败不改写。根因说明是诊断，7项修正尚未证明，不直接认定“非产品缺陷”或关闭Major。

你在CPU14后未等root反馈即提交源码，与冻结候选要求不一致。本次保留WIP并经root静态审阅后单独重新冻结候选d831a44ee518b68afb8bfb47d4f4d46c056c06cf，不追认额外执行/通过；后续失败或成功都先汇报等root解冻，不能边运行边修改或自行提交新候选。下一次需要修复时root会明确发源码反馈。

本次仅一次8节点：CPU14的7个失败节点+健康生产run夹具。root已从当前候选AST literal重新计算peer SHA 8c6c3e9abe67121a8980d08b609b720d8b1f1e99bae8358af47a4a2712260f7a。GPU hold持续ACTIVE：不探测/占用/卸载GPU，不启动真实模型/浏览器/重解码，不触碰他人进程。sequential pytest、BLAS/OMP/MKL各1线程；wall240，0真实模型/native/GPU/服务/网络/原累计账动作，不是OS sandbox。不跑完整387，也不将CPU14的30通过拼接成新候选全绿。

先校验本目录seal.json的controller/request/ACK SHA、ACK有效期、资源hold及输出目录未存在。精确命令只执行一次：
python3 -B /mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0/reports/workflow-rebaseline-2026-11-15/opt-b-14-trusted-stop-cancel/bounded_exec.py /mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0/reports/resource-cleanup/next-profile/cpu-feedback-15/request.json

不得额外collect/import/repro/重跑、改source/收据tip/ACK/guard。429或审批拒绝立即停。读取真实controller receipt/stdout/stderr和证据根fixture-children.json，报告actual outcomes、目标注入是否到达、所有子进程回收及forced次数。被其他错误提前遮挡不算功能证明。无论结果，保持候选冻结、向root status/merge_ready回报，原Task保持开放，不提前worker_done。GPU仍等待用户明确空闲通知，CPU成功不解除该hold。

Placement: this machine (local), original visible ClaudeCode window; user GPU hold remains active.
