# R1工作台保存重开：兼容增量与详细设计

状态：root在active goal范围内冻结源码准入；同R1/WP-R1-U3，内部Workpack WP-R1-U3-WORKBENCH-SAVE-01。前置PP01–PP16已在fc14cc3d实际16PASS，集中独审留到完整用户闭环。原公共合同/PP原包、189/29、Stage DAG不变；新增接口只用contracts/candidates/r1-workbench-save/overlay.json。不是M1准入、StagePASS或新增运行授权。

## 采用的最小架构

同一FastAPI、SQLite、Repository、Shot/Revision owner及React页面。后端仍用version1核心表。新增工作台编辑状态/不可变快照/feature版本标记三张私有表，DDL在候选包；不用浏览器localStorage充当主存储，不另建文件数据库或任务平台。

六个编辑字段逐字保存：naturalZh、naturalEn、imagePrompt、videoPrompt、negative、tags；其中图像/视频输出和tags原始编辑字符串不能从PromptSpec重建冒充恢复。完整PromptSpec单独保留technical、locked_fields、domains、template等，公共共同文本与编辑字段一致。独立输出不是视觉事实。共同字段通过明确adapter映射，禁止随手填假证据或丢弃required字段。

WorkbenchService只编排，所有SQL在既有Repository，schema在storage，规范修订在Shot/Revision owner。抽出必要的connection-scoped helper复用现有校验/CAS/幂等/修订逻辑；旧公开wrapper继续拥有原事务语义。一次工作台保存只开一个短写事务，不嵌套新writer事务、不在事务里HTTP调用或推理。

## 状态与事务

新文档：未保存编辑→显式保存→创建canonical Shot与不可变Revision→编辑快照与head同事务提交→返回document。现有文档保存必须If-Match+Idempotency-Key，父修订取已核验head；更新canonical Shot草稿/头、创建修订、写快照、更新workbench head和幂等记录在同一事务，失败全部回滚。未保存页面状态、旧版本和原媒体不清除。保存与重开不调用模型。

workbench_snapshot.payload_json是严格版本化的完整保存payload（canonical Shot、Revision、六字段、可追溯来源、保存时间，但不包含workbench ETag），有独立sha256，不混作canonical PromptSpec.content_sha256。payload_sha256=SHA256(UTF8、sorted keys、compact、ensure_ascii=False、allow_nan=False的payload JSON)；响应再添加由该hash构成的quoted workbench ETag，避免hash/ETag循环。快照禁止UPDATE/DELETE；head只引用已提交快照。ETag覆盖六字段及来源。幂等workbench.save scope的response_ref指向快照，重放即使head已前移也重建原操作响应，不再创建修订。

GET当前文档比较快照内的canonical Shot.etag与现有Shot.etag；被旧canonical入口/其他客户端另行修改时返回WORKBENCH_STATE_STALE/409及稳定恢复指引，不静默覆盖或舍弃独立编辑字段。UI保留本地未保存稿，允许明确另存新文档或查看原历史；不以自动覆盖解决冲突。并发工作台写入，只有一个匹配head的请求成功，其余412。旧canonical接口保持严格DTO和原行为。

全新浏览器上下文通过服务端列表分页发现记录，再GET文档恢复，不依赖localStorage。列表按不可变created_at/id键集排序，展示updated_at；分页limit1..100/default30、opaque cursor含绑定版本/排序键，拒绝坏cursor。切换/新建/加载时有未保存确认及请求epoch保护，旧分析、保存或加载响应不能覆盖新文档。失败允许继续编辑/导出当前稿。

## 模型来源的必要兼容补齐

不提前做R2任务恢复。仅在用户显式保存含模型来源的稿时，从AnalysisService现有成功ModelRun和terminal Job取得服务端权威值，核对id/job/attempt、成功/资源释放、媒体hash及parsed spec；把真实原始ModelRun/Job DTO作为不可变source capture随采纳修订存入快照。浏览器只提供run ID及可选已有来源revision ID，不能提供/伪造raw、job状态或模型身份。保存过程不发模型请求。

已保存来源在重启后可从快照读取，因此再次人工编辑/保存不需要原内存Run或Ollama。它是历史来源capture，不作为当前Job状态/恢复权威，不声称旧GET jobs/model-runs已全量持久化，也不自动重放旧任务。缺source、失败/未完成/已取消run、媒体不匹配一律422 SOURCE_BINDING_INVALID，任何DB写入前拒绝，旧稿保留。

首次保存模型采纳稿时，canonical采纳Revision的spec必须来自服务端原parsed spec，author=model_adopted，source_run_id由已验证capture解析。若用户已修改任一编辑字段，先记录真实模型采纳base，再追加human子修订表示人工改动，单一事务完成；原始source永不改写。后续人工修订沿parent链保留采纳源，canonical human.source_run_id仍可为null，工作台source明确指向origin revision。纯人工稿没有虚构模型来源。

原POST /prompts/revisions仍不接受额外source_run_id、仍拒绝无绑定model_adopted；只在版本化工作台路径经验证的内部helper创建绑定采纳修订。canonical GET Revision读取已保存采纳上下文时正确返回已有source_run_id字段，不能永远写null。不改变Job/ModelRun/PromptSpec strict字段或枚举。

## feature安装、失败和清理

storage先完整验证已支持core/private version1，再在单一事务中安装workbench feature v1三表和不可变触发器。只有三表均不存在时可安装；部分存在、列/约束/版本异常均503 DATABASE_SCHEMA_INVALID/UNSUPPORTED_VERSION且不写入，不删表重建、不调用设计的scene/version2迁移。仅新增私有表，无已有列或数据改写；DDL异常事务回滚，保留原core与旧记录。既有数据库与全新数据库两种synthetic fixture均验明前后状态，开发期间不打开真实用户DB。

普通失败沿用DATABASE_BUSY/UNAVAILABLE、ETAG_MISMATCH412、IDEMPOTENCY_CONFLICT409及参数422；新增WORKBENCH_NOT_FOUND404、WORKBENCH_STATE_STALE409、SOURCE_BINDING_INVALID422只用于增量路径。Host/Origin/loopback防护原样保留；写路径同时验证既有本地控制头X-LVW-Control:local-ui，不收绝对路径、SQL、PID、Shell或网络地址。

## UI和范围

顶部/人工稿附近增加文档标题、新建/记录列表、保存、历史版本和加载状态。UI状态loading/saving/saved/dirty/conflict/error清楚，失败保留稿，未保存退出提示。历史切换明确展示版本/作者/来源，加载历史不改写旧版本；再次保存创建新修订。重开后TXT/JSON六字段、中文和来源正确。旧二参数asJson行为保持，已保存导出可兼容增加revision metadata，明确当前author与原模型来源，不把人工后续编辑冒充原模型输出。

同一相关UI改动修正RC20-UI-01采纳后页头文案。启动/清理、上传分析、取消、显式采纳继续有效；不新建桌面应用、不做M1/V2、未知旧上传不扫描/删除。frontend只访问同源API，Node只构建。

允许源码：既有main.py/storage.py/repositories.py/shots.py/revisions.py；新增workbench.py/workbench_models.py；frontend src中的App/api/types/domain及必要样式/相关测试；新增lvw/tests/test_workbench_save.py。media/provider/service/runtime/native/resources及已有PP测试只读；若必要依赖需改这些，先一次给root具体调用点和影响，不自行扩范围。契约与母账本不修改；新增收据仅reports/r1-persistence/workbench-save-01。

root在用户goal“冻结架构、合同并完成前端保存重开”授权内裁决本兼容增量，不假称用户批准了新质量阈值、预算、私有素材或发布。源码交付后绑定新候选再给执行ACK；现有PP16 ACK不可复用。先CPU/backend与前端类型/测试/build，再有界headless双重重启；来源捕获受影响时最后一个非私有固定图片真实分析，具体工具/候选/预算/端口另派有限子收据。集中独审后到人工体验门槛停止。
