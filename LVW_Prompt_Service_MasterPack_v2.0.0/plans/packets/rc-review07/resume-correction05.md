# 原Claude上下文恢复：集中纠偏05

用户2026-11-23明确：“额度已恢复 继续原Claude”。继续原Task `task_8a1f96ceb8f3` / Run `run_f2cd2a2d7fcd`，不新建业务Task、不重置预算。工作区当前HEAD `aaf413f6c6e78a2bb8dc47327a0ffa3a83f4f514`，仅`.claude/`为root管理的临时配置，不add/改动它。无需重做已完成CPU06/07反馈。

**现在只执行独审09集中纠偏05。** 原Task标题和spec中的“三项”是历史范围；当前未关闭项是09-1至09-5，不按旧数量重新实现。先读取以下主仓库权威文件（工作区版本较旧，禁止用旧副本覆盖它们）：

1. `/mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0/plans/packets/rc-review07/source-correction-05.md`（本轮文件范围、架构、五项Oracle及停止边界）。
2. 同主仓库 `reports/resource-cleanup/independent-review-09/{review.md,findings.json}`。
3. 同主仓库 AGENTS.md、docs/37_DELIVERY_EFFICIENCY_SPEC.md 的ADR-19增量、docs/adr/ADR-19-PERSONAL-MVP-DELIVERY.md。先发简短read ACK，列本轮五义务与SOURCE_ONLY边界，然后集中源码实现。

主控327/327、独审54/54只证明旧候选已执行集合，不证明五Major已关闭。先新增真实生产调用方健康成功链+关键反例源码，再最小修复现有owner。尤其drain后装配终态、后续帧/磁盘严格身份、实际七工具/只读账结构、真实目录枚举失败及run/ASGI调用方，不能只写helper测试或用字面两次计数替代真实隔离账debit。具体以source-correction-05为准，不扩Harness平台、不接持久化。

ADR-19批准后续有界自检，但**当前包仍SOURCE_ONLY**：允许静态文本/AST/JSON和显式源码提交，禁止候选导入、pytest/build、模型/GPU/服务/浏览器、预算账动作或环境探测。提交源码后root会用既有执行器冻结候选/guard/节点/隔离根/预算与新ACK；没有新ACK不得自测，也不用重新询问已批准的自检意图。若有可复用的精确自检节点，在收据中列出即可。不要另造自检平台。

一个当前packet加未关闭义务表/证据索引即可，历史只按需查。交付准确source-receipt（真实SHA顺序、节点、生产owner→Oracle→负例→清理、风险和NOT_RUN），不宣告Major关闭或StagePASS。不得修改主仓库坐标、公共合同/分母、历史证据/manifest、root执行器或原累计账。

首次429或审批拒绝立即停止、原始错误/WIP汇报，不循环重试、不换路由/包装、不要求Codex接手。完成worker_done回原Task/Run；按Orca当前注入的coordinator句柄回复，不沿用旧终端handle。

Placement: this machine (local), the user named it.
