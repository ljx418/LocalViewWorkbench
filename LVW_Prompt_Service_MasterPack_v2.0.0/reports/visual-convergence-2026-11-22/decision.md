# 视觉能力收束调整记录

日期：2026-11-22。读取时HEAD：15605b79f4cd517d88ee3ab5bda2e91825724aff。用户要求成人/人体内容Gap与视频反推方案重新设计、架构和技术选型尽快收束，可最小迭代。仅设计文档授权，不推断新运行/素材/下载权限。

权威：AGENTS、治理README、execution-control、docs24/31/37/38；本次增量见docs39与ADR-18。唯一当前坐标R1/WP-R1-U3，资源清理优先中断，review08七Major及Claude429停机仍有效。源候选b3b7a67fbcf0dc951ecdb5457dc18f5bea813ad9，非本轮设计完成证据。

事实来源：provider.py中的PROFILE_GUIDANCE、IMAGE_SCHEMA、parse_ollama_response、analyze_video及_analyze_images；models.py ContentProfile；前端App.tsx/API.ts；templates的图像与视频规则。当前存在内容预设，不存在已通过本轮人体艺术质量验证的证据。docs18设计参数与单图运行默认值不一致，在docs39明确区分；不改旧模板或记录来伪造运行。

效率复盘：选择性比较1f55a468到b3b7a67f，产品3文件+649/-59、测试3文件+2135/-4、执行器6文件+1572/-0；此统计只说明该资源纠偏范围，不能外推整个项目投入比例。review08七Major包含产品3、执行工具3、覆盖1，不能简单归因为“测试太多”，也不能把真实缺陷降级。改进是能力试验提前、生产调用路径自检、集中纠偏、复用执行器和按影响复验，不再造测试框架。

冲突与处理：
- 用户期望更强人体/成人识别，不等于现有模型可保证回答；客观非露骨描述优先，拒答如实展示，人工路径保留，不建额外内容审批。
- docs18参数是设计基线，代码存在分入口不同默认值；候选profile实测后再冻结，当前不悄悄提高tokens。
- 希望加速M1，与当前完整R1前置可能冲突；最小持久化准入只列候选，DAG未改。
- 新方案与已冻结资源纠偏任务分离；不覆盖工作区、现有合同、manifest、历史失败、人签或预算。

交付：docs39方案/架构/失败矩阵/分期；ADR-18；plans/candidates/visual-convergence/plan.json用例与旧义务映射；README、PRD、架构、路线、模型文档和索引导航；FULL_SPEC按原工具生成。

实现状态：本轮只完成设计和确定性文档核验。模型选择、质量、资源、样本来源、诊断DTO、切镜适配依赖版本均待实施包核实；没有启动GPU/模型/浏览器、读取私有素材或改真实媒体。校验结果见validation.json，不代表产品门禁PASS。
