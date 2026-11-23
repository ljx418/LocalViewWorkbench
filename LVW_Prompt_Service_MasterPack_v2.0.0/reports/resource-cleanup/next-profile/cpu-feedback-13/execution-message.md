CPU13 ROOT ACK：原Task task_8a1f96ceb8f3 / dispatch ctx_fe422181d8b5，只执行候选6a34ee4e342ea73a82cce1135eeb591394cc1e21的一次封存36节点（健康实际run +35新节点）CPU批次。原351保留，完整386本轮不跑，后续另封存。

先校验同目录seal.json的controller/request/ACK SHA，候选/工具/989输入字节由既有runner在导入前重核；执行前确认root-ack.json尚未过期，controller输出目录未存在。精确执行一次：
python3 -B /mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0/reports/workflow-rebaseline-2026-11-15/opt-b-14-trusted-stop-cancel/bounded_exec.py /mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0/reports/resource-cleanup/next-profile/cpu-feedback-13/request.json

wall240秒、term grace0.5、kill grace1；仅隔离SQLite、Python peer、离线Git；0真实模型/GPU/native exe/浏览器/网络listener/下载/原累计账动作；不是OS sandbox。只运行上述命令，不另外collect/import/repro/重跑。新ACK只升级这一次CPU运行，其余仍SOURCE_ONLY；审批拒绝/429/越界立即停，不包装或重试。

读取真实controller receipt、stdout/stderr、CPU证据根fixture-children.json（不在controller下），报告实际collection/outcomes/exit/子进程回收。失败时按收据总结所有根因和未执行项，未有新源码反馈/ACK前不自行改候选或重试。成功同样只证明当前36项，不自签Major关闭或Stage PASS。保持候选tip冻结，向root status/merge_ready回报并留在原Task，不提前worker_done。root随后核对原始结果并安排完整386及独审。

Placement: this machine (local), original visible ClaudeCode window.
