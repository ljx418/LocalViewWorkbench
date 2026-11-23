CPU18 ROOT ACK：原Task task_8a1f96ceb8f3 / dispatch ctx_fe422181d8b5，只对候选1efbb1ef31fee9b7f6a29762fc713d13c194a333执行一次4节点：三处CPU17失败的终态fixture，加test_07_2_pipe_stop_produces_a_known_terminal（真实runtime.start/close，避免延迟协议注入干扰诊断）。root已核对三fixture使用实际private tmp_path及生产root_privacy_facts，不改断言。当前peer摘要由本候选AST重新计算。

你报告的transport来源是静态可疑路径，原stderr尚未关联具体peer，不能表述为已确认生产泄漏。此次对小集合开启PYTHONASYNCIODEBUG=1、PYTHONWARNINGS=always::ResourceWarning、PYTHONTRACEMALLOC=1；检查warning里peer PID、打开pipe、创建栈/节点线索。不得因未重现就宣布历史stderr已关闭，亦不得未经root反馈改生产owner。原CPU17失败/stderr保留。

先校验本目录seal.json的controller/request/ACK SHA、ACK有效期、GPU hold ACTIVE与输出目录未存在。精确执行一次：
python3 -B /mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0/reports/workflow-rebaseline-2026-11-15/opt-b-14-trusted-stop-cancel/bounded_exec.py /mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0/reports/resource-cleanup/next-profile/cpu-feedback-18/request.json

仍为顺序低资源CPU，BLAS/OMP/MKL各1线程、wall240/term0.5/kill1；0真实GPU/模型/native exe/浏览器/网络/真实累计账动作。GPU hold保持，不能探测/卸载GPU或触碰他人进程。不跑完整387，不追加collect/import/repro/重跑，不改source/导航tip/ACK/guard。首次429/审批拒绝即停，不绕路。

报告controller真实exit/耗时、CPU证据根fixture-children.json的实际collection/outcomes/reap/forced、stdout/stderr完整位置及新增资源诊断。三旧fixture必须真正到达原Oracle；关闭日志噪声不能替代资源关闭事实。不用这4项与384旧证据拼接整候选全绿。

无论成功/失败保持候选冻结，以status/merge_ready汇报后等root；原Task保持开放，不提前worker_done，不宣告StagePASS或Major关闭。未定位的stderr如实保留，下一步由root集中决定，不无限试跑。

Placement: this machine (local), original visible ClaudeCode window under active user GPU hold.
