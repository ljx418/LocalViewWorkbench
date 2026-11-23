# 纠偏06 CPU13反馈：封存摘要失配与两个夹具缺陷

同一Task `task_8a1f96ceb8f3` / dispatch `ctx_fe422181d8b5` / Run `run_f2cd2a2d7fcd`。输入候选 `6a34ee4e342ea73a82cce1135eeb591394cc1e21`。原始证据 `reports/resource-cleanup/next-profile/cpu-feedback-13/` 保持不变。一次36节点：20PASS/16FAIL，controller exit1/约40.51s，254子进程全部reaped，forced0；不是Stage通过。

## root封存责任与恢复路线

root误沿用旧ACK的PEER_SOURCE摘要7a3ac843…，而本候选新增identity_drift/protocol_error模式后的真实摘要为a641334504e54f6a8064855131a309810d8d1b1c4586e71b3e88e523575b2cd7。14个节点被guard在启动peer前拒绝，不是已复现14个产品缺陷。旧ACK/失败不回改；下一次从最终候选的AST literal静态提取PEER_SOURCE，重新计算UTF-8字节SHA并审阅peer源码，禁止从历史ACK复制此摘要。候选文件映射与peer脚本是两种不同绑定，必须同时刷新。runner本身的白名单/摘要检查不放宽。

先一次修下述夹具，再封存新候选，不对现候选只修ACK后空耗一轮。仍SOURCE_ONLY：不pytest/import/collect/build/native/model/GPU/browser/network/原账动作，不复用已消费CPU13 ACK；原351与35新增节点全部保留，固定189/29不变。仅允许本轮相关test_cleanup_review07.py、baseline-reproduction.md、source-receipt.json；无证据不改生产owner。

## 两处夹具修正与一个Oracle强化

1. NTFS路径测试：subprocess.check_output内部调用run，当前无区分fake_run把wslpath返回值错误地替换为ACL JSON。**不能按消息建议委派真实wslpath**：当前CPU guard只允许Git/Python peer，wslpath及PowerShell均是禁止的真实native命令。应在外部边界分别模拟wslpath映射回答和PowerShell ACL回答，同时让实际native_runtime.windows和profile.ntfs_root_facts执行；匹配精确argv，拒绝/暴露意外命令。断言原WSL输入、固定预期Windows映射、PowerShell脚本中的同一根（精确路径而非仅含C:或wsl），映射失败返回unknown。不要固定mock windows函数为True来绕过路径规则。
2. sealer ledger_structure测试：坏ledger故意只有run/calls，拒绝后不得再SELECT不存在active。证明实际目标拒绝marker和无副作用后，用该结构真正存在的字段或COUNT(*)证明无预留行。其他case保留calls/active断言，不删负例/不放松拒绝与零副作用要求。
3. archive_write虽原始统计PASS，实际被上游peer拒绝→账不存在→归档异常误满足，不能当作义务通过。强化其Oracle：证明健康体到达两次真实隔离debit、对应provider ledger存在且写归档的注入点确实触发，并记录预期写错误；无提前run错误，仍retain且不settle。其他10-4最终事实负例同样断言其应有的健康前置，不只排除AssertionError（RuntimeError等上游错误同样不能冒充目标）。这延续纠偏06“真正到达最终谓词”要求，不是新产品范围。

修改后准确NOT_RUN收据汇报：最小源码commit、导航tip、精确节点/PEER_SOURCE实际SHA、静态检查。未经新root ACK不执行任何用例。原Task保持开放，等待受控定向反馈；首次429/审批拒绝即停。root不会依据当前20个PASS或文字说明关闭Major。静态预计完整386，最终collection仍由受控执行事实确定。

Placement: this machine (local), original visible ClaudeCode window.
