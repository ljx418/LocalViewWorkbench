# R1 编译/窄导入/共享入口实施包

基线 `1cd1cda75230257542b223a125daf88c7ac8bf8e`。原来源/UI独审源码F0/M0，独立前端94通过，后端59独立检查按无改动范围复用；真实Comfy保存、视频语义与正式R1前置未关闭。依据ADR16及原R1 source-only准入，本包只准许同R1离线源码实施，不激活新Stage或生产运行，不豁免S3/人签。

设计依据：`r1-compiler-import-preparation-01.md`、docs08/14、既有canonical CompileRequest/Revision及V0Result，A04/A08/X02/X03。一个批次连续完成，阶段结束集中审查。0模型/0GPU/0服务/0浏览器；纯CPU测试仍待候选、精确节点、现有guard/有界执行器及root ACK封存，不能直接运行任意仓库测试。

## 范围与owner

- 新 `lvw/backend/app/compiler.py` 为唯一CPU编译owner，`compiler_models.py`严格复用canonical请求/响应。六模式四默认目标及image/sd_tags，合法但未验证qwen/h3适配明确CONTRACT_UNSUPPORTED；不重发模型、翻译或篡改原spec/锁字段。模板仅按固定枚举从仓库读取，不能将客户端template_id当路径。模式规则属于表达/创作指引，来源域不混淆。
- 兼容新增canonical `POST /api/v1/prompts/compile` 和 `GET /api/v1/prompts/revisions/{id}/export?format=json|txt`，真实不可变revision读取，TXT使用同一compiler，JSON按canonical Revision envelope。普通人工稿导出保留。
- 新 `v0_import.py`仅解析受支持V0Result、完整旧JSON/hash和七字段映射；workbench仍是唯一文稿写owner，在一事务内创建新shot/imported revision/不可变来源/幂等记录。来源是历史声明，不伪造Job/ModelRun或精确PTS，不访问旧JSON内路径。当前1MiB非媒体请求体限制不放宽，过大/ZIP/损坏/不兼容均可读拒绝且无半提交。X03负例不扩大为V2完整项目包导入。
- 候选overlay新增 `POST /api/v1/workbench/imports/v0`，JSON `title/v0_json`（原文件UTF-8文本，保留原空白字节），必需Idempotency-Key及既有X-LVW-Control；返回已有Document外形，可选imported_source字段只由服务端创建。空字段省略，旧SaveRequest/SaveSource和旧快照不改写。复制/恢复通过服务端已有revision标识继承导入来源，不允许客户端伪造capture。
- `cli.py`薄入口，compile/export/import调用与HTTP相同应用服务；本地命令只读取显式文件/数据根，不读JSON中媒体路径，无模型/网络。CLI编码UTF-8，输出原始错误码并非零退出，不吞异常。
- 前端保留当前单一文稿context，添加显式编译预览及旧JSON导入；无自动采纳或覆盖，晚到响应/新编辑保护、dirty确认、共享saving/loading门禁。导入第七项edit_instruction保存在完整来源与creative_intent，界面能看来源/导出原JSON；旧人工六字段不丢。模式改变要更新当前spec副本，不重写机器原capture。

## 允许与禁止文件

允许上述新模块、main.py路由、workbench.py/workbench_models.py必要可选来源及事务复用、前端App/api/types/domain/workbench-state对应薄接线、直接相关测试、生成dist、`contracts/candidates/r1-compiler-import/overlay.json`、本包收据。当前strict models.py若需新增DTO优先放compiler_models，既有字段/枚举不改。不得修改provider/plugin/模型、公共DDL、旧overlay/固定manifest/验收分母或原失败材料，不覆盖最近资源/取消/服务管理owner。

导入验证复用原V0Result JSON Schema，避免手写另一套不完整验证器。允许在lvw/pyproject.toml声明jsonschema运行依赖；使用现有已安装依赖，不在本源码准入中执行下载/安装。部署时缺依赖必须显式报错，不能把格式检查跳过算成功。该增量不新增服务、Harness或DB迁移。

## 行为验收与失败处置

1. 24默认组合、6标签组合驱动公开编译入口；输入/锁不变、缺语言/未知诚实、非法组合和无适配拒绝、任意template_id不读路径、0模型调用。
2. HTTP与CLI共享编译结果、真实revision JSON/TXT导出；不存在revision和错误format稳定拒绝，不制造已保存稿。
3. 真实V0 manual/video-shaped非私有合成JSON导入获得新ID、author=imported，旧raw/七字段/hash与近似时间声明保留，旧文件不改、不自动登记媒体。编辑/重启/历史恢复/复制/导出来源仍在，原导入首修订不变。
4. 幂等重放返回原修订；相同key改变输入冲突；损坏/ZIP/不支持schema/越界路径文本/写入失败无读取外部路径、无半个shot或快照；原人工稿保留。
5. 前端实际handler检查编译与导入晚到、dirty确认、来源可见及保存恢复。现有快速类型/测试/构建按影响运行一次，自检发现普通缺陷同包修复并保留失败；独审集中复核，不逐条派发。

上述为新增局部检查义务，不取代正式固定分母或模型语义验收。精确测试节点随最终候选由既有封存器枚举，并由root确认后执行。外部运行、发布及人签不包含在本准入。
