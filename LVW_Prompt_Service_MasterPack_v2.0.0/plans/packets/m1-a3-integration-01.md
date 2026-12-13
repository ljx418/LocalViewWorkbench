# M1-A3：持久分镜、受控迁移、任务与薄时间轴
状态：离线编码准入，不是正式Stage通过或真实运行授权。基线c81bcca097a9f6b6dc9fe8e410e70c11ccc50027，唯一实现owner Codex，原WIP不覆盖。
依赖：沿用M1-A1准入裁决；必要R1接口集中独审完成，完整R1/R0/S3及人签退出仍待。A1/A2时间身份、真实CPU登记到PNG已验证，模型语义Major仍OPEN。
本包连续实现数据库迁移、Scene repository、持久segment Job、兼容API与既有React薄时间轴。一个集中包，不逐文件派独审。
## 迁移
显式功能迁移v1到v2，不在旧上传/人工路径偷偷升级。先验证实际v1核心、可选workbench和既有foundation形状/外键/旧Scene整数及hash/editor，拒绝保留名碰撞。补contracts/storage.sql中job/attempt/model_run最小基础，禁止执行V2资产/FTS。
在BEGIN IMMEDIATE持锁期间用独立只读连接backup已提交快照到独占私有文件；同一事务逐条执行冻结设计迁移（不用executescript隐式提交），旧Scene逐行严格验证，应用共用11字段hash，version2原子提交。失败回滚DDL与数据，保留备份。支持有效[1]或[1,2]，拒绝未知/缺历史版本/不完整结构。不改原SQL合同、原固定分母。
## Scene及任务
使用canonical Scene/Job；源索引服务端持久化带实际工具/profile/probe/hash，不给客户端伪造verified权限。Scene只append修订、强ETag CAS，来源/时基不可客户端改变；human修改revision为当前+1，必须If-Match，实际源帧边界验证。旧绑定/人工稿保留，旧关联过时显式显示。
segment为真实异步CPU Job，DB intent先于执行，lease/cancel_epoch/active_attempt CAS；取消先停止发布后清理，重启中断不盲重放；短事务不跨FFmpeg，完成后原子发布Scene及Job终态，失败不发布半套Scene。GET jobs兼容旧内存任务，不改strict DTO。
同源同profile已有当前结果时不静默覆写人工边界；重检保留历史，以明确集合/当前映射查询。列表分页与Scene GET/revision-info复用冻结overlay，新增私有表只承载内部状态，不增加公开DTO字段。
## 公开入口及UI
POST scenes/detect保持media_ref_id/profile、Idempotency-Key；GET scenes保持items/next_cursor；GET/PUT scenes/{id}及revision-info遵守基线+overlay。薄时间轴沿用现有前端，不另建框架、不更改旧Comfy预览为正式Scene、不覆盖未保存人工稿。
## 文件与验证边界
允许scene_migration.py、scene_repository.py、scene_jobs.py、scene_routes.py；必要storage.py/main.py/service.py/models.py接线；test_scene_storage.py/test_scene_jobs.py/test_scene_routes.py；前端现有App/api/types与新SceneTimeline组件/直接测试。共享schema/迁移串行。
离线编码不许可运行任意pytest/服务/解码器。封存候选、精确节点、私有snapshot/SQLite/backup、既有guard和root ACK后才定向CPU；实际API/本机媒体另派有限子收据。零GPU/模型验证优先。
迁移Oracle覆盖真实v1→v2、旧数据不变、不可变Scene、非法旧行/保留名/缺表/错误版本失败无写入、注入中途失败回滚、备份还原可重开、重复迁移幂等。随后API/任务验证取消/重启/CAS/来源/分页和前端人工稿保护。整链闭合后一次集中独审，正式MS01–08/189/29仍待。
