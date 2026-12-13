# R1-C 下一包准备：编译、旧 JSON 导入与共享服务

状态：DESIGN_PREPARATION_ONLY。来源/UI包仍冻结独审，最新候选从 execution-control 读取；61be8e83 为首次来源包的历史基线。本页不准许并行实现、不修改其候选、不激活 M1/V2，不增加模型/GPU运行或预算。不改当前正式完成数。

## 已有合同与真实缺口

来源：docs14 的 R1/编译/导出、docs08 的版本边界；canonical `contracts/openapi.json`，`templates/modes/*.json`、`templates/targets/*.json`、`templates/compatibility-map.json`；A04/A08/X02/X03及R1-C/D。

已实现待独审：core SQLite/媒体引用、人工shot/revision、CAS/不可变历史、六独立字段保存重开、Comfy来源只读快照。不能据此宣称编译、导入、完整 R1 或正式视频镜头已经完成。

当前候选缺失公开 `POST /api/v1/prompts/compile`，也没有独立 compiler/importer/CLI application-service 接线。不能拿前端六字段的复制/字符串拼接证明六模式四目标已实现。现有模板是可复用规则输入，不是生产编译器证据。

## 只实现既有 V1 范围

1. 编译沿 canonical CompileRequest：`spec` + `target=natural|image|edit|motion` + `rendering=natural|sd_tags|generic|qwen|h3`。成功只返回 `text/warnings/template_version`。新增 Pydantic DTO 对齐已有合同，不修改 strict Job、ModelRun、PromptSpec 或旧保存请求。
2. 唯一纯 CPU compiler owner；HTTP、前端及 CLI 共用它。六模式读取已存在模板，不重发模型、不偷偷翻译；缺语言/未知事实显式提示。用户锁定字段及原四来源域不被改写；风格/创作补充与观察分开。四目标分别呈现已有语言、图像自然/标签、编辑保持/改变/限制、动作/相机/节拍/时长。目标与rendering兼容集合必须在实施包一次明确，不能无依据回退或把尚未验证适配称已验证。
3. 已有 canonical `GET /api/v1/prompts/revisions/{id}/export` 对真实不可变修订提供 TXT/JSON；不把当前未保存稿伪装为已保存 revision。现有前端人工稿导出与此服务端导出用途分开，原稿继续可用。
4. V1 的旧 V0 JSON 导入是 docs14/X02 已有义务。`POST /api/v1/projects/import` 在 canonical OpenAPI 中标记 **V2**，不能用它开展当前 V1 实施或把本包扩大为 ZIP/全库/项目包平台。先确定窄 V0 JSON application service 和 CLI/兼容 overlay 入口，再冻结 DTO；新ID、真实导入来源、imported 修订、原始 JSON/hash及近似时间性质保留，绝不伪造 ModelRun 或当作新鲜推理。原 V0 文件和历史 raw 不修改。
5. 导入复用已有存储、修订和workbench唯一写 owner；只收声明支持的旧JSON格式，不执行其中路径/URL/指令，不迁入旧绝对路径作为当前媒体授权。导入来源与当前机器来源不同，必须能从当前稿、历史和导出识别，不用manual标记绕开来源要求。没有新建巨型迁移/数据库平台的必要。
6. CLI 是同一服务的薄入口，先覆盖编译/窄导入/既有修订读取导出。便携包分发、依赖再分发闭包及跨目录/用户恢复按ADR-28归V3/R31；V1/R2仍负责当前主机内的项目交换和SQLite一致性备份/恢复，不在本R1包前置扩建。

## 进入实现前的一次冻结

待当前集中独审返回后，合并其有效缺陷与本包的实际依赖，优先完成同 R1 必要用户路径。冻结 compiler target/rendering 矩阵、V0 JSON兼容schema/错误/来源快照、精确文件范围和局部命令；不滚动多个微包。窄导入入口若涉及新 overlay，先记录与 canonical V2入口不冲突的映射及根控裁决，不冒称用户新批了未知预算或阈值。

验收按行为：同一spec的24模式/目标组合与规定rendering；无模型调用、输入和锁定不变、缺语言/未知处理、非法组合；公开 HTTP/CLI 同源结果；真实旧JSON导入新身份/不可变来源/再次编辑/导出；路径注入/损坏/版本不兼容/事务失败；旧54项源/持久化及前端相关检查按影响复用或复验。定向检查仍由原有 SQLite-aware guard/有界执行器及候选ACK执行，不先建新Harness。

当前保留阻断：WF语义Major、真实Comfy采纳保存尚无新鲜证据、S3/R1正式依赖/人签、正式M1/R2及完整189/29。这里只准备下一包，不以“把内容标为未知”替代模型质量通过，不把source/UI机械通过升级为Stage PASS。

## 合同核对后的实施决策输入

以下为原源码冻结期间的只读设计收敛，不是新API已冻结/已交付；实施包入场时一次确认并封存，不修改现有OpenAPI或Stage manifest。

### 目标与rendering兼容表

| target | 首先可实现的rendering | 输出依据 | 明确未就绪 |
|---|---|---|---|
| natural | natural | 已填写中英文本，来源/推断/创作/未知分区 | 不自动生成缺失翻译 |
| image | natural、sd_tags | 自然描述或原有标签；负向可空 | 不把SD标签静默当FLUX自然语言 |
| edit | generic | 已有用户创作指令中的保持/改变/限制，未填写则披露缺失 | qwen适配没有已核验规则，不声称已适配 |
| motion | generic | technical主体动作、相机、beats、时长；事实依据与新增运动意图分开 | h3适配没有已核验规则，不声称已适配 |

六mode各自读取现有mode规则，所以24个默认组合及6个image/sd_tags组合均需行为检查。其余target/rendering组合不能静默回退；对枚举合法但尚无对应已验证适配的qwen/h3返回既有CONTRACT_UNSUPPORTED，对语义不匹配组合返回422并解释原因。既有API枚举保留，不为未实现适配删枚举。是否存在可复用的已验证Qwen/H3规则要在入场审计一次确认，不能以本表替代实际检索。

mode规则只影响表达结构和创作提示，不能新增观察事实。编译器不得把用户填写的任意文本声明为已核实；完整原spec/锁字段不变。响应template_version绑定实际目标与mode模板版本，不回填修改来源spec的template_id/version。静图无观测动作时，motion明确是创作方案；只根据已填写信息编译，不通过“未知”占位假称完成模型动作理解。

### 旧JSON与当前来源owner的衔接

已核实旧格式为 `contracts/v0-result.schema.json` 的 `lvw.v0.result/1`，不与当前 `lvw.unified.export/1` 或任意工作流JSON混认。旧draft有七项：natural_zh/natural_en/image_prompt/video_prompt/tags/negative/**edit_instruction**；当前编辑器六项不能吞掉第七项。

实施时应由同一workbench写owner在一个事务内创建新shot和author=imported的首修订，并保存独立、不可变的导入来源：原始UTF-8 JSON字节摘要与内容、旧schema、导入时刻、原created_at、旧分析状态及完整第七项。原run_id/model_digest/media路径只是导入声明，不创建可执行Job/ModelRun、不自动绑定媒体、不读任何原文件路径。旧suggestion中的观察/推断仍是历史模型陈述，不能升级为可信事实。

普通SaveRequest与SaveSource不开放客户端上传capture。导入应为独立窄入口调用workbench内部导入方法，再以服务端已存来源继承；不能将任意普通manual请求当导入。可兼容增加可选imported_source响应字段，空值省略并保留旧快照哈希协议；含导入来源的新快照使用新的明确版本，不能重算历史快照。须逐项核对首次导入、编辑保存、历史恢复、复制为新稿、重启、JSON导出七个分支的来源继承，尤其现有source-less复制路径，不以model_run=None误丢导入记录。

公开入口优先候选workbench局部overlay而非V2 projects/import；CLI与HTTP复用该内部方法。精确请求编码、输入上限、Idempotency-Key及失败返回在实施包结合当前body限制冻结。必须以原字节hash支持重复操作重放、改变输入的相同key冲突；版本错误/解析失败/事务失败不得留下shot或半个快照。导入raw不得作为HTML注入渲染。没有新DB迁移的必要时复用原不可变JSON快照表，不新建任务引擎。

### 收口而非增加验证平台

优先复用现有TestClient、SQLite-aware guard和前端脚本。编译检查公开入口的实际输出与输入不变性；导入检查真实V0导出字段与不可变来源的完整回读。CLI调用同一应用service，不能复制第二个编译器/导入器。只在候选、命令、精确节点、隔离根及有限ACK齐备后执行；当前准备不授权运行、不占用新的模型尝试。
