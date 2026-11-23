# Review14收束裁决：早期HTTP合同一次完整核对

原Task/Run/GPU hold/预算不变。root核对CPU28独审26PASS、28children全reaped/forced0/stderr0；公开job终态映射及先前内部owner/claim/漏项义务均保留关闭。独审现仅早期HTTP六节点：error.details结构和真实无job证据。当前生产输出正确，缺口在测试。保留review14原Major，不回改历史或假签通过。

## 停止逐字段补洞，按已有完整Error合同收束

仅现test模块及必要导航SOURCE_ONLY：

1. 保留POST原始HTTP状态和完整JSON错误响应，不能丢弃顶层字段后自己赋job_id=None来证明没job。按现有contracts/openapi.json的Error对象合同一次校验所需/允许键与类型：顶层error/request_id（禁止额外字段，request_id字符串1–128）；error的code/message字符串、retryable布尔、details对象，四字段必需且无额外字段。可复用已有纯CPU验证工具，不增加依赖或平台；不把missing/null/details={}用or{}折叠。此为既有合同检查，不增新公共字段/规则。
2. 每个现有早期变体保留HTTP409、RESOURCE_RELEASE_PENDING及实际owner消息/原因。occupied_lease须details恰好{}，其他按真实owner reason对象；不伪造消息、不要求新增原因。取POST前后真实service.jobs键/数量快照，证明真实入口未创建新任务；响应也无data/job_id/id等合同外字段。不要用fixture构造None当证据。原lease同对象、无publish/send/ledger及精确guard原因不变。
3. 已有post-await20节点及其终态映射、claim、peer custody均不改。HTTP返回结果结构修改要核对调用者，避免间接影响后再反复修；给真实影响范围。原183/418/189/29不变，不新增/删除/skip节点。

## 本轮推进边界

根因是早前局部payload提取+通用归一化隐藏合同差异，且review按内部决策/任务终态/HTTP逐轮发现。root现一次明确既有完整Error合同与真实无job副作用，非继续扩错误矩阵。交付一次集中静态核对，随后独审合并执行六个早期节点（不用实现者重复跑、不重复26/42/418）。若再出现同环节同根因，暂停机械修复，先完成架构/门禁适用性裁决，不继续自动扩大要求。安全/合同/独审不静默豁免。

只做AST/JSON/hash静态检查，0pytest/import/collect/repro/build/GPU/native/model/browser/network/原账。等root ACK；首次429/审批拒绝停，不重试或换路线。原Task开放，不worker_done。Stage及Major仅root结合独审裁决。

Placement: this machine (local), original visible ClaudeCode window.
