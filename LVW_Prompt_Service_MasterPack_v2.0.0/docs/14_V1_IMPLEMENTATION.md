# 14｜V1实现方案：独立服务与版本

## R0：从MVP转独立运行

复用V0模板、样本、模型配置、预处理纯函数与已知失败；直调Ollama的图/4帧再测。确认Structured Outputs支持；不支持则保留raw和PARSE_PARTIAL，不自动换云。关闭Comfy后测试，证明独立性。模板搬运记录原许可。

R0 在当前批准顺序中紧接已验收 V0-Min，不再等待 V0-S3。它复核独立服务所需接口、复用边界、包级依赖清单和本机准备路径；不得把尚未完成的 V0.1/V0.2 发布项改写成已通过。

**2026-11-30 已批准路线覆盖（ADR-25）**：上段中“直调 Ollama、关闭 Comfy 后证明独立性”是原路线，不再作为当前 V1 的实现或验收目标。当前 R0 必须核验 LVW 固定 ComfyUI 工作流接入、节点/插件与本机服务边界、包级依赖清单及本机准备路径；ComfyUI 是 V1/V2 的本地引擎基准。不得据此捆绑或下载模型权重，也不得把外部 ComfyUI 安装视为 LVW 已验证依赖。Ollama 代码和已签单图历史证据保留，前端在 V1/V2 禁选，兼容适配推迟至 V3。原 R1a 单图签署仍仅覆盖其历史候选和范围，不自动转换为当前 ComfyUI 路线的通过证据，也不减少 R0、V1 固定验收分母。

**2026-12-03 用户路线修订（ADR-27）**：R0 不再要求随包携带 FFmpeg/Python、穷举原生传递 DLL 或完成候选二进制的完整再分发闭包。交付包级依赖清单，用户要求时由其本机 Agent 按 Skill 检查并补齐依赖。当前本机基线以 Windows+WSL2 Ubuntu 和实际 ComfyUI 为准；不要求第二台机器兼容性验证，也不声称便携/跨平台。保留必要的当前机器生产入口与视频能力核验；不得因清单存在便宣布 R0 PASS。清单和 Agent 指引见[docs/41](41_LOCAL_DEPENDENCY_SETUP.md)及`plans/local-dependency-manifest.json`。

## R1a：单图简易前端提前切片

R1a 在 R0 后、V0-S2 前执行，使用最终 React/FastAPI 工程交付第一条可用产品路径：受控单图上传→本地 Ollama 分析→raw/观察/推断/未知与建议→显式采纳→人工编辑四输出→复制/TXT/JSON。模型离线、失败或超时时，人工编辑与导出仍可用。

以上是已签 R1a 的历史范围；在 ADR-25 生效后，它不再描述当前 V1 默认引擎选择。后续产品页面只能显示 ComfyUI 主路线和人工路径，Ollama 不可选；本节历史文本保留用于解释旧 R1a 签署边界。

后端只实现正式 OpenAPI 的必要子集，不新增临时 endpoint；浏览器不直连 Ollama。分析采用单 GPU、单请求的有界执行，保留 job 身份和明确终态，使 R2 能在不改变前端调用语义的前提下补齐 attempt/CAS、取消晚到、幂等和恢复。R1a 不宣称完整修订、CLI、便携包、视频、资产库或 V1 PASS。

## R1：人工优先骨架完成

FastAPI同源SPA、受控媒体multipart streaming、ShotSpec、六模式/四目标、纯CPU编译先落地。SQLite foreign_keys/WAL；shot可更新、revision append-only、job记录。初始DDL见contracts/storage.sql，生成迁移而非运行时随意改表。已存在介质hash相同可复用内容引用但业务asset不同。

R1 复用并扩展 R1a，不另建前端。React和CLI共用Application Service。人工新建无媒体shot；保存传If-Match；同事务读取当前etag、验证、插入revision、更新head。冲突412显示当前版本，不覆盖。revision hash只针对规范化内容，服务器时间/随机ID不参与内容相同判定。

## R2：模型与任务

submit分析获得202；单worker领取queued，分配attempt_id/lease_token，输入预处理后调用本机loopback ComfyUI固定图。仅使用LVW登记的workflow与白名单输入字段；客户端不得提交任意图、节点代码、路径或外部URL。结果按本次prompt_id/history绑定后保存raw/parsed；模型返回不写人工revision，用户显式采纳后再保存。Ollama兼容暂停到V3，不是R2验收目标。

cancel：queued直接终止；running设置cancel_epoch并阻止结果发布。仅在能证明请求级取消或本轮进程所有权时停止本次工作；共享Comfy服务不执行全局interrupt/free，也不误停其他任务。资源仍busy/unknown直至本次prompt终态与可归属资源释放均有证据。终结CAS必须匹配attempt_id+epoch；晚到丢弃。默认并发1，竞争外部GPU返回RESOURCE_BUSY。

V1进程重启把running标interrupted，不自动重放，用户显式retry新attempt。幂等submit同键同载荷返回原job；同键异载荷409。取消/保存幂等各有作用域，不能重用一个键覆盖不同动作。

## 编译和目标映射

从四来源域和人工锁定字段生成目标文本，按用户锁定>镜头>场景>项目配方>模板>机器建议合并；冲突列表可见。natural输出中英已有内容；image选自然或tags；edit输出源保持/变更/约束；motion输出主体动作/相机/节拍/时长。缺事实留unknown，缺英文留待补，不额外偷偷调用LLM。

## 当前本机导出与V3可移植性边界

TXT/JSON/项目包显式导出与导入仍属V1本机功能（X02/X03）；导入创建有来源的新身份，不假称V0已有SQLite不可变修订。用户按包级依赖清单和Agent说明准备当前主机；产品运行时不联网安装，不捆绑模型。V1不承诺便携发行、跨目录/用户恢复或干净宿主部署；A11/R31与依赖发行闭包延至V3，见[ADR-28](adr/ADR-28-PORTABILITY-TO-V3.md)。

## 测试与产物

24组合编译、API/Schema/类型、ETag/幂等/取消、原图不变、无模型编辑、真实推理/资源、12图+6片、本机项目导入导出与离线安全；便携发行与跨目录恢复在V3。R1/R2所有产物必须是代码和真实测试，不以HTML设计稿代替React。


## 2026-11-11批准的V1范围与角色修订

新增V1-M1依赖R1，提前R2最小子任务；R2最终本机恢复、项目导入导出及28项收口保留，便携包移至V3。 权威执行索引见[新版V1计划](30_V1_REVISED_EXECUTION_PLAN.md)、[详细架构/合同](31_V1_DETAILED_ARCHITECTURE_AND_CONTRACTS.md)、[验收与Orca协作](32_V1_ACCEPTANCE_AND_AGENT_WORKFLOW.md)。本节覆盖此前“自动切镜全部只在V2”的范围表述，不回填任何产品PASS。
