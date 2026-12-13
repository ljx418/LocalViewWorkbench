# ADR-31：A13 复用 LVW 生产入口的薄型 campaign 协调器

- 日期：2026-12-08
- 状态：路线已由用户批准；实现、运行、R0 与 V0-S3 均未通过
- 批准依据：用户在本轮明确回复“按方案A继续推进”
- 关联安全边界：`ADR-30-SHARED-USER-MANAGED-COMFY.md`
- 具体决定记录：`reports/plan-change-a13-scheme-a-2026-12-08/decision-record.md`

## 决定

A13 只协调固定质量 campaign、预算和收据，推理必须复用 LVW 已有公开生产链：`POST /api/v1/media` → `POST /api/v1/engine-previews` → `GET /api/v1/engine-previews/{id}`。`engine-preview` 的 LVW owner 继续负责 loopback endpoint、Comfy 提交、`prompt_id`、对应 history/结果、共享服务非干扰及 LVW-owned cleanup。

A13 不实现第二套 Comfy connector、history 读取器、任务状态机、队列管理器或全局清理器。它不得直接向 Comfy `/prompt`、`/history`、`/queue`、`/interrupt`、`/free` 发请求，不得清除共享队列、取消无关任务、停止/重启共享 ComfyUI 或卸载用户模型。通过 LVW 公开入口不可达的状态不得由 A13 私下补读并冒充生产结果。

有限运行资格继续由当前预算权威签发；A13 只消费与本次候选、固定样本、模型/工作流、loopback 服务身份、预算和清理责任绑定的新鲜子收据。不得复制/重实现发行权威或建立第二份 ledger。运行时 OOM、服务崩溃、结果身份不匹配或清理歧义时立即停止并保留部分证据，不自动重试、换模型或缩小分母。

## 固定合同与历史

- Q01 固定集合为 12 图 + 6 视频，门槛为至少 10/12 图、5/6 视频、关键幻觉 0。
- S3-Q16 固定集合为 10 图 + 6 视频，门槛为至少 8/10 图、5/6 视频、关键幻觉 0。
- 两套集合、评分、失败和通过结论互相独立。它们当前无哈希重叠只允许评估是否共用一次服务启停与清理 campaign；不能合并分母、分数或结论。是否共用推理只有在输入、模型、工作流、提示、profile、输出映射和评分绑定逐项一致时才允许；不一致则分别执行并预先列出动作/时间预算。
- A12 的 17 项执行、I07 `MEDIA_LIMIT_EXCEEDED`、关键幻觉失败及 `NOT_DETERMINABLE` 数值可用率保留为不可改写 NO-GO。
- 旧 C13–C16 候选、测试次数、原始失败与 `CHANGES_REQUIRED` 审查均保留。C16 并未成为 A13 合格实现。
- V3 portability 延期、用户管理 ComfyUI 的 ADR-30 安全边界、资源准入政策与现有累计预算不由本 ADR 重新解释或放宽。

## 证据和实现要求

实施前记录公开入口 DTO/状态语义、固定样本清单哈希、候选源码身份、模型与工作流身份、loopback 服务身份、预算 authority/child receipt 的精确字节哈希及清理 owner。身份链须单向绑定，避免 execution-control 与索引互相嵌入对方摘要形成哈希循环；旧摘要不一致必须作为当前 blocker 显式处理，不能以新摘要静默覆盖历史。

A13 只需证明调用公共 LVW 路径、关联返回的 preview id、读取真实终态及本次 LVW result、准确处理忙碌/等待/失败/未知/取消晚到、只处理本批媒体并写出可复核收据。`BUSY` 不得忽略；缺少状态或身份字段按未知/阻断处理；只有服务明确终态和与本次 id 匹配的结果才能记为完成。

现阶段仅准备和实现可离线验证的薄协调器。Gate0、候选和运行绑定、有限预算、清理责任以及本机授权收据全部满足之前，禁止真实模型/Comfy campaign。本文不激活 Stage、不产生 Gate0 PASS、不授权新运行、不改变任何产品分母或阈值。
