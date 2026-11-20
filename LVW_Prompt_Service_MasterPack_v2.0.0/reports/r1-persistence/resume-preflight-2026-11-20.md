# R1持久化接续预审 · 只读设计准备

状态：SOURCE_AUDIT_ONLY；不恢复实现、不导入候选、不执行SQLite或服务。当前唯一产品优先任务仍为RC-FINAL；本文件属于允许的一条下一阶段文档准备线，不是第二实现Stage。

## 已核实的来源与复用边界

持久化候选`23bd8da803903370be3b154a8cf21b9cc8f145a8`共有8个修改文件：main.py、media.py、models.py、repositories.py、revisions.py、shots.py、storage.py、test_r1_persistence_slice.py。前三个为既有文件，后五个为该提交新增。代码/测试源码存在，不等于已执行或通过。

既有权威继续复用`reports/r1-persistence/packet-01/`的root-decisions.json、root-gate0-decision.json及04-acceptance-matrix.json。D1–D5只准许原R1内最小核心源码，不激活多镜头Scene迁移/overlay；PP01–PP16仍NOT_RUN。不得另建一套同名合同、重写历史准入或因schema_version=1常量存在宣布迁移通过。

只读来源：`git show 23bd8da:<包路径>/<文件>`；本次未使用工作区dirty报告作为候选代码。资源基线1f55a468与持久化候选的共同祖先为`c92e0bf1da6f9e824ef458fee88916517b4578a0`。两条改动线共同修改main.py；资源线还新增/修改provider、service、runtime、native与resource_cleanup，不能将旧候选整树覆盖当前main。

## 恢复时的集成顺序

1. RC-FINAL经相关验证、隔离独审和增量裁决闭合，才恢复本任务。保留23bd8da原始commit和已备份的dirty报告，先确认该工作区当前有无新增用户修改。
2. 从届时最新main创建/复用经容量检查的干净实现工作区；以23bd8da的父提交作变更基线进行三方集成。允许审查候选diff，禁止直接复制旧main.py或reset主工作区到23bd8da。
3. main.py冲突必须同时保留：DB/Repository/ShotService与公开shot/revision路由，以及资源清理入口、service.runtime_control、provider generation_getter/admission_guard、runtime active_job_getter、readiness中的pending保护、AnalysisService(runtime=...)。仅HTTP200或路由存在不证明组合正确。
4. 新集成候选重新绑定root ACK；不是复活23bd8da的未运行凭证。按原packet允许范围实现必要接线；如必须改其文件owner/公共合同，先由Codex冻结兼容增量，不让实现者越界。

## 待验证义务与Oracle

| 范围 | 现有源码入口 | 必须取得的新证据 |
|---|---|---|
| SQLite与版本 | storage.Database、repositories.Repository | PP01/02/15；未知/畸形/非空无版本库前后schema与数据不变；fresh bootstrap事务故障完整回滚；真实锁/只读返回有界错误 |
| 上传与副本 | media.MediaStore、公开media路由 | PP04/05/13/14；原始hash与工作台副本hash分开；重启可读；失败只清理本次未提交副本；路径/替换/别名拒绝 |
| 人工稿与CAS | shots.ShotService、公开shots路由 | PP03/06/07/12；重启ETag稳定、缺/旧token拒绝；真实双连接竞态只有一个胜者；零模型/原生启动 |
| 不可变修订 | revisions、shots、公开revisions路由 | PP08/09/10/11；单一完整PromptSpec hash；追加/head/稿/key原子提交；SQL UPDATE/DELETE拒绝；分页边界与故障回滚 |
| 当前资源接线兼容 | 新main.py + 当前service/runtime/provider | PP16之外追加影响组合：清理pending禁止分析/启动；busy拒绝；人工稿保持；不因DB集成绕过generation/lease/原始Job所有权 |

上表是审查/执行准备，不能据源码注释认定负例已覆盖。应审读测试是否实际驱动生产owner、事务、公开入口与持久终态，避免测试mock掉需证明的SQLite行为。未通过scope的整库迁移、jobs/runs持久化、Scene/多镜头、FTS及原件改名均不得顺带实现。

## 执行边界

原N1 guard故意拒绝SQLite，不可删除该防护来跑本包。需要最小DB-aware guard：只允许新建私有测试根内的SQLite及侧文件，拒绝任何现有用户DB、越界路径/URI/alias、网络、原生进程和模型；guard自身负例先封存。此要求不意味构建通用沙箱，不能承诺其抵御任意恶意本机代码。

精确节点继续来自既有16项矩阵；集成后的共享路径另冻结增量节点和相关回归映射，不以16项代替189/29。受控执行使用现有可信controller，新根、新输出、有限deadline和真实退出/回收证据；候选/guard/tools/env/命令/root ACK齐备前不collect或导入。

R1-C的六模式四目标/import/CLI共同服务和R1-D正式回归/独审/人签仍是完整R1出口义务；本包最小持久化成功只允许下一阶段文档准备。M1业务激活须届时明确证明必要R1依赖和正式准入，不能因已有一个持久化测试文件而自动开始。

下一责任：当前ClaudeCode仅实现RC-FINAL；Codex在其闭合后审核本预审与既有packet并冻结集成/验证执行包。无需为了本只读准备启动额外Agent或GPU。

## R1-C/D接续范围补核 · 不激活实现

本节沿同一条R1文档准备线只读核对，不是第二业务任务。核对来源为当前main的backend/app/main.py、frontend/src/domain.ts与types.ts、canonical contracts/openapi.json，以及`git show 23bd8da:.../main.py`；没有导入应用、访问API或执行模型。

| 义务 | 确认已有的源码 | 尚缺的交付/验证 |
|---|---|---|
| 六模式 | capabilities及Mode类型列documentary、realistic、scifi、science、cinematic、stylized | 类型/列表存在不证明各模式行为、锁定字段和unknowns在真实生产路径符合合同；完整R1需对应覆盖 |
| 四编译目标 | 前端domain.adopt提供naturalZh/naturalEn/imagePrompt/videoPrompt及本地TXT/JSON导出 | **前端四字段不是正式四目标**。OpenAPI CompileRequest定义target=natural/image/edit/motion、rendering=natural/sd_tags/generic/qwen/h3，需按允许组合实现共享CPU owner，不能把自然语言中英计成两个正式target |
| 公开编译/导入/修订导出 | 当前main只注册媒体/分析/运行控制；23bd8da额外注册shot与修订增查改路径 | 两者均未注册`POST /api/v1/prompts/compile`、`POST /api/v1/projects/import`、`GET /api/v1/prompts/revisions/{id}/export`。规范文件的端点存在不是运行时交付 |
| 导出格式与持久引用 | 前端asJson使用lvw.unified.export/1，记录model-run来源和人工字段 | 不能假称已实现canonical项目导入或不可变revision导出；需要明确旧早期切片导出与正式合同的兼容映射，不静默改旧格式 |
| CLI共享服务 | 当前启动器/服务启动辅助可复用；本次仓库检索未找到已交付的业务编译/导入CLI入口 | 启动CLI不等于业务CLI；后续按既有合同落实薄入口，与API共享同一owner，不复制第二套编译/持久化规则 |

接续时先验证R1-A/B的现有16义务，再以一个冻结R1-C业务包闭合CPU编译、必要导入/导出、CLI及适用前端接线。继续保持raw/建议/人工稿分离、显式采纳与CAS；渲染/格式切换不得调用模型，不能用确定性拼接冒充翻译或事实补全。新增实现文件与精确用例在正式Gate0时按真实布局冻结，本预审不擅自激活公共overlay、Scene迁移或V2能力。

R1-D应验证这些能力通过生产入口组合、重启和失败路径，覆盖既有签署之外的增量体验，经过独审及适用人签再出门。现有R1a/统一切片签署仅其原范围；后续累计189/29及必要S3/M1/R2义务仍保留。R1四子项仍0/4，源码可复用程度不换算为正式完成数。
