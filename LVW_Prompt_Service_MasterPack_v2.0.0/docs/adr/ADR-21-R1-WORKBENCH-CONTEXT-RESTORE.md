# ADR-21：工作稿上下文与可信历史选择

状态：架构负责人批准同 R1 兼容纠偏的代码准入；不是运行、Stage 或人工通过。依据 AUTH-PROGRAM-V1-COMPLETE-03 的 within_scope_contract_work，以及用户已批准的保存、历史恢复与来源分离目标。

独审02在2ccb7f94发现R1-WB-09–14：活动草稿、最后保存基线与机器建议混用了来源/规格；历史人工源无法表达为明确选择；异步语义操作交叠；存储准入遗漏错误种类对象；未编辑保存错误地产生人工作者。既有24后端与18真实组合检查通过不关闭这些路径。

决策：活动 DocumentContext 是六字段、完整 base spec/mode、受信来源 capture、source intent 与可选历史选择的唯一 owner。savedDocument 只是已确认基线/修订元数据，不得抢占活动来源。来源ID/完整模型对象必须一致，不以“最后一次分析”补来源。较晚保存回包可推进基线/token，但不覆盖较新的完整上下文。

为降低个人MVP复杂度，跨文稿打开/新建/历史切换与模型分析生命周期、保存/装载互斥；人工文本输入保留可用。控制的disabled与handler guard一致，加载时禁止开始新分析；失败不能遗留忙状态。取消的成功、异常和finally都检查所属epoch。无需增加任务引擎或并发平台。

保留冻结v1 overlay；另建兼容v2 `contracts/candidates/r1-workbench-save-v2/overlay.json`。唯一请求增量是可选 `restore_from_revision_id`，默认null。它只引用服务器已有不可变快照；不接收raw/模型/任务状态。省略/null保持v1手工续编继承语义及原幂等身份。显式历史选择使用所选快照的可信来源，允许恢复没有模型来源的旧人工版本。POST复制可重新建立新文稿的本地采纳基稿，不能跨文稿冒用原基稿。响应schema、SaveSource旧枚举、SQLite feature版本与DDL、全部canonical合同不变。

“另存当前稿”是明确用户动作：保留当前未保存的六字段、完整规格、标题、媒体与可信来源，创建新文稿；不先替换成旧历史、不清空原稿、不改写旧文稿。

完全未变化的保存保持原head/author，只有真实人工改动才新增human revision。模型标签包含逗号合法；未编辑的标签显示串不得拆坏原数组，真正编辑时沿用现有分隔语义，原标签文字继续独立保存。

准入先检查所有保留对象名及种类，再检查完整feature/core必要约束和canonical不可变trigger；拒绝发生在journal/schema/data写入之前，不自动修复陌生数据库。旧失败、旧门禁、分母与签署不改写。由原Claude一次实现六项纠偏，零模型受影响路径集中验证后再安排必要真实组合与隔离复核；不得以新候选抹掉旧FAIL。
