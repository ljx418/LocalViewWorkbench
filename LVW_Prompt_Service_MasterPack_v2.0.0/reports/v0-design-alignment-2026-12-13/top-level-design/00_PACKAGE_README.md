# LocalViewWorkbench 本机反推产品顶层设计包

- 设计版本：LVW-V0-LOCAL-USABLE-DESIGN-01
- 日期：2026-12-13
- 状态：产品方向已批准；两份参考工作流已完成只读核验；执行合同尚未激活
- 依据：用户对 A–D 的明确决定；本机仓库、执行账本和已封存证据的只读核对

## 资产目录

- 01_DECISIONS.md：用户决定和本包建议
- 02_PRD.md：V0-LU、V1及后续产品范围
- 03_ARCHITECTURE.md：架构、模块owner、模型资格与共享服务边界
- 04_INTERACTION_SPEC.md：端到端页面与状态/失败交互
- 05_IMPLEMENTATION_ROADMAP.md：V0–V3完整大纲、任务依赖和Workpack
- 06_ACCEPTANCE_PLAN.md：新门槛、旧质量结果和人工验收
- 07_AGENT_GOVERNANCE.md：角色、单写入者、Claude交接检查
- 08_ARCHITECTURE_AUDIT_AND_MIGRATION.md：差距、风险与正式文件迁移
- 09_CURRENT_FACTS.md：2026-12-13执行事实快照
- 11_PROPOSED_ADR-V0-LOCAL-USABLE.md：经用户批准的V0-LU决策记录，等待overlay门禁激活
- 12_COMFY_WORKFLOW_AND_WEIGHT_AUDIT.md：用户授权的两份Comfy工作流、节点实现及本机权重只读审计
- 13_USER_APPROVAL_EVENT.json：用户授权与决策的版本化记录
- 14_LATEST_COORDINATE_ADDENDUM.md：附加最新Q01 H3终态和当前Gate0坐标，不改写历史
- 15_CLAUDE_HANDOFF_REVIEW.md：Claude只读理解核验、发现的问题及主控处置
- ../development-overview.html：总控式单页概览
- ../architecture-panorama.html：Archify交互架构图
- ../lvw-v0-v1-architecture.json：架构图规格

## 决策摘要

A：单一页面完成本机图片/视频提示词反推、编辑和导出，ComfyUI为主路线并可共享。
B：批准一次V0门槛重基线，先交付本机可用；质量迭代放入V1；旧结果不可重写。
C：原来偏好的Qwen 32B H3在当前Comfy执行配置下不能生成反推文本；参考API图实际使用Qwen3.5-9B，作为V0主候选。
D：V0不纳入V1完整多镜头/持久化合同；取消对成人裸露/性感素材的类别性拦截，不承诺质量或零拒答。

用户已明确批准V0-LU一次门槛调整及参考工作流/Comfy模型目录读取。Claude已完成三轮只读交接核验；第二轮C1–C8纠偏已经复核确认。V0-LU overlay映射的确定性核验与当前实质包独立审查均已完成PASS（Fatal/Major/Minor=0）。overlay仍未激活；正式execution-control仍需通过追加式坐标事件对齐后才能进入后续实现门禁。用户已批准预算增量A01，但实现候选仍待独立审查，且正式坐标的旧next_action需追加事件对齐。execution-control尚未更新，未启动模型/真实媒体运行。Q01 H3仍为NO-GO，S3仍在Gate0准备态。
