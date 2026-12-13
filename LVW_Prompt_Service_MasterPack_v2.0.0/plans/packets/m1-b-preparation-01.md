# M1-B 最小实施准备（待M1-A独审，不是运行许可）
日期2026-12-01。M1-A候选bc87c229781c0b5cd3c98d321dfc5e3502bb1b1b正由隔离实例ctx_19e0fc437ee3审查；本文件不改其源码、合同、证据或已冻结manifest。不激活第二写入Stage，不调用模型/GPU/服务，不增正式完成数。
## 目标与依赖
接已有正式Scene/原片SHA/不可变SceneRevisionInfo，将本镜头1–4个实际PNG/FrameRefs交给固定Comfy9B模型，一镜头一个实际提交，持久保存原始输出及绑定；机器建议只经显式adopt进入人工head。
M1-A审查缺陷集中处理后才冻结M1-B编码范围。编码依赖按ADR16开发映射：边界和证据身份、串行子任务/CAS合同。真实运行另要求原生/资源准入和有限子收据；完整R1、MS01–08、189/29及必要人签仍是正式退出义务。不能凭本准备文档推断正式依赖已豁免。
## 复用与新增边界
复用SceneDecoder整批一次实际取帧、SourceIndex与四帧去重；复用受控media副本、SQLite v2现有job/attempt/model_run、scene/analysis/batch binding表；复用原ComfyClient的loopback/no-proxy/no-redirect、模型注册核对、prompt_id/history与请求文件清理机制。
新增仅逐镜头图构造/严格MachineShotResponse验证、持久批次调度与公开binding/evidence/adopt接线、既有时间轴的逐镜头建议/编辑/导出。禁止另建运行平台/Harness、动态任意图/路径/API代理、通用插件或Ollama适配。
固定CLIPLoader/minimax + Qwen3.5-9B-abliterated_int8_convrot.safetensors；复用TextGenerateV2图片视觉输入images.image1..image4（按实际可用注册字段再核对），每个LoadImage对应一张已核验PNG。不混进其他镜头，不读取ShowText widget或旧history，不使用Rea返回的近似边界替代正式Scene。
## 图与输出身份
实际输入顺序F0..F3与FrameRefs逐项一一绑定，提示文本披露实际归一化时间；模型不得生成原片hash、源PTS、FrameRefs、数据库ID或lease token。服务端保存图/config/model digest/node/runtime/schema/template/index/scene修订hash和原始输出。模型metadata不完整则明确不足，不虚构digest。
原MachineShotResponse/ShotEvidence保持设计1.1.2形状：人物最多4，动作最多4，场景必填，双语summary/tags/negative/unknowns；domain严格observation/inference，frame indices与actor仅本镜头有效。单帧只允许静态姿态，不证明动作变化。画面变化不直接证明物理推拉摇移。
场景、环境、光线、构图先于人物展开；空镜characters/actions可空；只陈述样本帧支持的情节先后，不补画外音频、身份、前后事件或未见的具体手势。原raw不可修改；额外字段、无效JSON、截断、拒答、空/重复标点、越界帧/actor、缺语言或绑定失败均保留raw并失败，不自动修话制造有效建议。negative属于生成约束，不当观察事实。
## 最小调度与事务
POST shot-batches保持冻结的有序shot_ids/scene_revision_ids、六mode与profile，不改旧/jobs/batch或strict Job。先核对同源/当前head及association，单事务创建父/全部子/不可变计划与seal，固定分母1–12；串行执行，不按失败删子项。
图发送前持久化执行intent、attempt/token/epoch/截止与模型计费；发送不明确不可盲重放。只从本次prompt_id采集history；raw、frames/evidence、analysis binding及子终态在短事务CAS发布；磁盘/HTTP不跨SQLite事务。取消/边界变化/过期lease均阻止adopt，保留旧raw/旧成功/人工稿。
父progress_done计全部终态；父失败/partial/用户取消及未执行数按原设计，不将未运行计PASS。重启interrupted不自动发模型。显式重试失败项新计划，旧成功不重跑。受控取消只管理本次请求，不全局interrupt/free共享Comfy；资源未知保留授权预约与工件并阻止新重负载。
## 冻结前必须明确的有限profile
沿用已批准硬限：free>=19047MiB、运行GPU<23552MiB/RAM>=2048MiB/OOM0、子准备+模型+解析420秒/释放30秒、父450*n+90。不以9B名义默默降低旧硬门限；确需变更时走明确变更流程。
推理参数属于待核对的profile参数，不是已获质量证明：现有图片图max_length=2048、sampling_mode=off、thinking=false、mtp=off、use_default_template=true；旧M1设计的predict1536/ctx4096是候选，不能声称两套参数相同或凭模型自述推断已应用。以实际TextGenerateV2注册参数及所提交图冻结，不传不存在字段；首个有界pilot验证结构长度/截断/时序与质量。
首个pilot拟用既有授权公开短片v01-first6s.mp4，先完成真实Scene和FrameRefs，再按实际镜头数绑定动作/父时间；最多一次有效模型提交/子镜头，修复后复验须按剩余原母授权预算另封存。计划仍DRAFT，当前不预约/运行，不复活旧WF run04–06，不清零其已耗尽局部试验或全局账本。
## 验证与收口
一个实施包：先CPU真实Repository/API/状态转移/合同负例与前端类型构建，再有限单源端到端，最后完整M1固定矩阵与集中独审。CPU假provider只证明取消/解析/绑定分支；JSON有效或HTTP200不证明语义质量。质量需要真实帧对照逐项核查；旧视频语义Major当前仍OPEN。
待M1-A独审返回后，集中列缺陷/修复影响，关闭必要依赖并正式生成M1-B允许文件、实际图/DTO、测试节点/工具、失败与清理合同和有限运行ACK；本文件不能当Gate0或PASS。


## 2026-12-01 实现前实际代码核对与连续包划分

本节更新前文的历史候选/独审状态：当前候选2b541d86483f6c425fbeb85cec2686f4dccc5178，M1-A纠偏正在ctx_ce1e594d6279隔离影响复核。仅准备M1-B，不改变当前Stage、不修改待审候选、不发布新运行许可。准备耗时计入工作量指标，不重置模型试验/母账本。

### 已有实现与不能冒充的部分
| 实际位置 | 可复用事实 | M1-B缺口 |
|---|---|---|
| scene_decoder.py:SceneDecoder.prepare / PreparedSource.materialize | server-owned index、真实PTS/PNG、同批取帧与有界清理 | 将同批各镜头实际帧交给独立推理，不混帧；取帧证据持久化 |
| scene_repository.py:SceneRepository | 当前有序集合、历史、强ETag及源capture | 映射canonical Shot当前关联；边界修订后旧分析stale |
| scene_migration.py:design_statements / validate_v2 | 实际v2迁移已安装设计中的shot_scene_binding、分析/证据/父子seal等表，并做形状准入 | 表存在不等于分析/调度/adopt已实现；不再次运行v1迁移 |
| engine_preview.py:ComfyClient | loopback、no-proxy/no-redirect、实际prompt_id/history协议 | 逐镜头严格结构图、持久send intent、超时和未知提交协调 |
| engine_preview.py:EnginePreviewService | 旧预览固定图片图、输入目录信任/单请求清理和预览互斥 | previews/tasks/admission在内存；不能将旧PreviewRecord投影充当持久M1 Job |
| comfy_source.py:project_source | 旧会话级Comfy结果能显式保存来源 | frames为空、时间近似、digest未核实、旧摘要不是MachineShotResponse；不能给旧raw补造正式FrameRef |
| shots.py:ShotService.append_revision_in | 同事务追加canonical revision/head及ETag | 原source_resolver只接Workbench来源；需在同一事务写revision_source_binding并兼容旧resolver |
| workbench.py:WorkbenchService | 不可变snapshot、历史重开、来源/人工编辑/锁保护 | 不能仅写prompt_revision便宣称Workbench保存重开通过；新adopt须同事务生成兼容snapshot/head，来源和人工锁必须保留 |
| main.py:get_job/cancel_job/get_run/resolve_model_run | 原单任务和seg_路由真实存在 | 新持久父子/run须明确分派，不让M1 ID落入旧内存service；新静态路径注册顺序防止动态{id}吞路由 |
| frontend/src/SceneTimeline.tsx | CPU时间轴/修订/重开/拆合 | 逐镜头Shot、建议/来源/人工稿、显式采纳及全项导出仍未接入 |

上述是代码核对，不是这些复用在新链路已经验收。当前旧RUN04语义Major仍开放。

### 一个实施包内的三个连续Workpack（局部自检后连续，不逐项独审）
B1：严格MachineShotResponse/ShotEvidence DTO和解析、既有domain mapping、固定1–4图片Comfy图、真实配置指纹、一次调用/原raw保存与单请求清理。先接生产owner后写定向负例，不新造Harness。
B2：复用v2表的ShotSceneBinding、父/全子/plan/seal原子创建、持久执行intent/attempt/token/epoch/deadline/资源未知屏障、串行子执行和GET/cancel/children/evidence/adopt。必要最小私有运行详情表按现有可选增量准入/备份方式安装；不得把计划字段塞进strict Job或通用batch_child。公开body沿现有v1-multishot overlay；所有新表形状及state转移在真正编码准入时串行冻结。
B3：同一SceneTimeline中显示逐镜头建议和帧来源，显式选择/采纳/编辑/重开；实际App全局互斥贯穿CPU/Comfy/保存/运行管理；JSON/CSV保留每个计划项状态，TXT/复制复用现有纯CPU编译。无模型时人工工作仍可用。

三项完成后一次受影响CPU检查、一个有限真实单源pilot、一次集中独审。不是只交parser或单个helper，也不把B1自检当完整M1。原正式MS01–08及189/29仍保留；pilot不能替代完整分母。

### 接口、事务与失败的具体实施约束
- 保持既有canonical Shot/Job/ModelRun和旧batch请求；新增路由按docs31原overlay。创建/重绑使用Shot强ETag；批次创建核对有序同源当前Scene及关联，过期412，不自动重绑旧人工稿。
- 公共run的原片input_sha256不改，frames来自实际PNG；raw/schema/evidence/config/graph/节点/模型digest另按真实来源绑定。模型不生成任何这些服务端身份。
- 先登记执行intent/模型计费再send；无prompt_id的传输异常属于submission_unknown，保留文件和预算/阻断后续，不自动重发。取消阻止采纳和晚到发布，不能对共享Comfy全局interrupt/free。
- 既有Workbench.save_document内部自开事务，不能从M1事务嵌套调用后声称原子。应复用/最小提取同连接snapshot/revision写入逻辑；Scene/current Shot/attempt取消及head CAS、锁合并、revision_source_binding、Workbench snapshot/head同一短事务提交，网络/磁盘不在事务内。原人工/导入/旧Comfy来源resolver必须继续有效。
- 请求缺服务/节点/模型/不支持图片输入明确失败；无效/拒答/空/重复标点/额外字段/越界帧或actor保留raw并失败；不替换备用答案。主进程重启interrupted，无自动模型重放。child成功即保留；partial/取消/重试不缩计划、不重跑旧成功。
- 服务端本机会话防护/Host/Origin/受控路径与所有现有资源硬限不变。旧单任务/预览与新批次共用互斥，不另建GPU调度平台。
- CPU检查覆盖实际Repository/API/生产入口：1/12/13、有序绑定/幂等/CAS、seal原子/失败回滚、取消/晚到/未知提交、重启/显式失败项重试、人工锁/快照和旧路径兼容。测试节点在源码形成后按实际AST封存，不预编造已存在或已通过的测试名。

### Comfy配置差异必须透明处理
当前图片图实际TextGenerateV2 max_length=2048、sampling_mode=off、thinking=false、mtp=off、use_default_template=true；不是Ollama的num_ctx/num_predict/temperature参数接口。正式冻结时保留原config_hash字段：think绑定实际thinking，num_predict绑定实际max_length；若本节点不能设置num_ctx或关闭采样下temperature无效，值必须明确null并披露“不适用/未核实”，不得填4096/0.2假称已执行。新profile_id/template_sha256必须与实际图参数相符，全量generation_config记录实际字段，任何实际节点不支持的字段不得提交。此为待编码冻结的适配决定，不是模型能力或质量通过证明。
图片图multi-image字段能力须从本机已留存的真实注册证据/插件源码核对；正式运行前再按有限授权读取实际object_info。若无1–4输入能力，停止并报告能力缺口，不静默以单图/旧Rea近似时序替代完整镜头输入。
双语/动作证据结构较旧图片摘要更长，max_length是否足够只能有限pilot验证；不得未测便承诺质量。缺英文保留不足，不用CPU模板翻译。

### 激活前仅剩的确定性准入动作
1. 读取本次M1-A独审终态并关闭必要组件依赖；若有新阻断，一次集中处理，不绕过。
2. 冻结B1–B3同一包允许文件/内部增量DDL/实际profile与合同hash、生产测试命令、真实pilot候选与原预算剩余。先编码/CPU准入，GPU运行另有精确子收据。
3. 以本清单沿既有guard/controller执行，不新增管理系统；真实pilot仅已授权公开短片和固定9B，模型行为与质量不得用旧运行拼接。


## 本机节点只读核对补充
来源收据：reports/m1-b-preparation-01/local-node-capability.json。实际安装nodes_textgen.py声明images.image1..image50，多图经batch单图切片后按输入顺序传clip.tokenize；Qwen35Tokenizer重复视觉占位符并依次注入images[embed_count]。M1只使用按真实PTS排序的image1..image4，文字F0..F3与这些输入顺序一一对应；不能把同一帧复制四次冒称动作证据。此为源码事实，正式object_info/运行插件同源及真实多图质量仍待有限pilot验证。
TextGenerateV2没有num_ctx入口；sampling_mode=off时do_sample=False，但原生仍传temperature=1.0等默认参数，完整generation_config应记录这些实际值和“不参与随机采样”语义，旧跨引擎config_hash的temperature null表示未配置，不可谎称向节点传了0.2。num_predict映射真实max_length，保持模板/profile指纹区分。
原生节点output0在decode后已经分离thinking并strip；LVW所谓保留raw应准确指“本次history返回的节点文本原样保存”，不承诺节点处理前的token字节。保留完整本次history及实际图即可复核，不重构底层节点以恢复并不存在的原始输出。
Skill reverse.py只提供图/结果协议参考。其脚本路径输入、requests重定向、默认cancel及全局文件处理不能直接替换LVW既有受控owner；继续复用项目ComfyClient和有归属的取消/清理。未运行该技能脚本，未启动模型、服务、网络或浏览器。
