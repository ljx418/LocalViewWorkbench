# RC-FINAL 隔离离线独审08（真实加载暂未准入）

你是独立审查者，非实现者。使用独立Orca上下文，候选只读，不修改候选后签通过。以冻结规范、实际源码和机器证据复算；实现者收据/本提示中的结果文字仅作导航，不作为证明。不签Stage PASS或人工体验。

## 权威与隔离

主仓库：`/mnt/c/workspace/videoworkline/localviewworkbench`，包名`LVW_Prompt_Service_MasterPack_v2.0.0`（以下P）。先读该路径P/AGENTS.md、docs37/38、plans/execution-control.json及plans/packets/rc-review07/contract.json、interface-and-fault-plan.md、fixture-adaptation-01.json、source-correction-01/02/03.md。候选=`b3b7a67fbcf0dc951ecdb5457dc18f5bea813ad9`，资源基线=`1f55a4687a392c002538e135863ad71ec87b3376`。你的既有工作区HEAD可能旧，绝不把它当候选，也不reset/checkout/清理工作区。

候选隔离副本及精确SHA映射以主仓库`P/reports/resource-cleanup/independent-review-08/offline/root-ack.json`为准，pack_root是`/tmp/lvw-rc07-independent08-ejypfrsb/LVW_Prompt_Service_MasterPack_v2.0.0`。候选源984个文件和补充测试分开标注，补充Oracle不是候选Git代码。副本运行数据、pytest根和证据均新鲜独立，不复用实现者上下文/数据库。

## 本轮允许的唯一执行

先审查ACK、runner哈希、工具绑定及命令，确认没有候选import先行。只能执行一次：

```
/usr/bin/python3 -B /mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0/reports/workflow-rebaseline-2026-11-15/opt-b-14-trusted-stop-cancel/bounded_exec.py /mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0/reports/resource-cleanup/independent-review-08/offline/request.json
```

runner已封存固定64候选节点+146既有+5主控API负例；核对同集合，不能仅比215这个数字。它允许固定Python管道peer/Git夹具，拒绝网络/任意原生进程，子进程回收记录有原始日志；是合作式guard，不是OS sandbox。执行器退出非零必须查原始失败，不改脚本包装/重试或减测试。除上述命令外只能只读Git、源码/JSON/AST/日志/哈希，不直接import候选/pytest/native/PowerShell/Ollama/GPU/浏览器，不安装下载、不碰全局模型预算或真实私有媒体。

## 独审问题

1. 对照独审07旧报告及root真实旧基线复现`next-profile/baseline-result.json`/baseline-check-03，分别复算07-1监测不丢迟到结果、07-2不向拒绝根写控制文件、07-3命名Git完整成员及删除成员拒绝。基线probe exit0表示复现缺陷，不能当产品PASS。
2. 源码逐路径复算C1–C5与完整原生准入状态表：协议身份/顺序/error/reader drain；尚未监听、停止中、退出帧先于wrapper退出、未协调终态均不得公开ready/新job/租约；保留合法清理、外部服务及正常代际。
3. 验证新profile真实调用接线：监测及时终止但不取消清理；三次最终资源与listener absent；失败0/1/2动作均保留reservation；成功精确2debit且prepared durable先于settle；claim/prepared/terminal写失败不假绿；逐代早期身份+原wrapper退出+终态Job-empty匹配；provider实际使用已验证authority实例；工具漂移在claim/reserve/start前拒绝；完整命名Git集合含helper/source/dist/template/sample。
4. 检查测试是否只验证helper存在/错误类型而没驱动生产owner，是否减少旧节点/负例/阈值，是否把Linux peer当Windows原语。新增真机证据见`next-profile/native-probe-01/run03/{root-ack,result,prepared,terminal}.json`及controller与raw帧，另检查probe.py本身是否证明六项义务和清理。两个CPU原生代际不是Ollama加载，不是模型质量证明；宽ACL/junction既有根拒绝不覆盖创建后ACL竞争。先前run/run02的准备失败保留，不能抹去或拼正例。
5. 独立复算主控离线215和组合299收据：`next-profile/cpu-feedback-05/`、`next-profile/cpu-composition-01/`。组合299不是完整295或正式189/29出门；Pillow弃用提示与已修复的asyncio transport warning区分，不因warning名字自动裁决。
6. **当前真实加载仍未完成。** `next-profile/real-preflight-01/received/receipt.json`显示原生/模型动作均0，GPU资源准入失败、controller已reaped、reservation保留。不可复活run/误判PASS。本轮只能给离线源码/证据结论；无论是否发现代码问题，都明确列“真实加载+UI组合与最终出门仍待”，不以旧1f55的22项拼接新候选。
7. 归档及当前预算/源身份边界：真实候选用Git archive隔离，GIT_DIR只用于原仓库命名对象读取；authority ROOT.parent.parent必须指向原累计ledger，不允许另起空ledger。检查实际root-ack/sealer和收到的原始收据是否一致。不得为审查方便创建新生产授权或执行真实运行。

## 输出

只写主仓库`P/reports/resource-cleanup/independent-review-08/`下`review.md`、`findings.json`、`review-receipt.json`及上述offine执行器自己生成的文件；不修改其它文件/候选/Git索引，不自行commit/push。每条发现含严重级别、冻结义务、文件/行、触发、预期/实际、最小复算与原始证据。源码问题一次完整汇总，区分真实缺陷、准备器问题和未完成覆盖；不能泛泛“看起来无问题”。

记录candidate SHA、规范/guard指纹、独立执行命令/退出码/实际节点与清理、07三项逐条结论、Fatal/Major/Minor以及未验证边界。可能结论为CHANGES_REQUIRED或OFFLINE_REVIEW_CLEAN_PENDING_REAL_VALIDATION；后者不等于最终独审/Stage PASS。若明确缺陷，worker_done outcome failed并附报告；否则可succeeded表示本轮离线审查任务完成，仍保留真实验证阻塞。审批拒绝/额度错误立即停止，不循环或切换模型。结束后worker_done，由Orca回收窗口。
