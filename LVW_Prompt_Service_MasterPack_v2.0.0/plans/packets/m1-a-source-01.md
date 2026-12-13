# M1-A：正式分镜的离线编码包

本包只准入离线源码，禁止据此运行解码器/媒体/模型或宣告正式Stage通过。实现基线 9a498b729768a98c9fcff5e53738601f2ea546a8（原实现树）；已审产品主体 bff5065231888993f1120083ad5f81abbdd70409，主目录等字节集成 a5f62c99bd4b273ccf26cfa1fa614507d24e84bb。新CLI编码增量不属于M1依赖，独审仍待按影响完成。

## 依赖裁决与单写入边界

依据用户批准ADR-16、plans/v1-workpack-development-map.json及docs38的必要R1-C/D约束：R1-A/B媒体/修订/CAS及真实来源保存重开已有集中独审；R1-C共享CPU编译/导入/人工规格已实现，独立后端68及前端110证据可查；必要D项的本批集中源码/证据独审F0/M0/m0完成。不是只凭最小持久化进入下一Stage。

因此仅允许M1-A内部算法/时间身份离线编码。完整R1、人签、S3/R0、最终189/29均未豁免；正式M1产品准入/退出仍依赖完整R1。人签属于正式产品退出条件，本包不发布产品、不发模型或执行本地媒体，不替代该签署。R1实现树已封存，不再同时写R1功能；本轮唯一写入Stage为M1源码，正式完成数保持不变。当前CLI增量是已封存WIP，不在本包修改。

## 目标与owner

复用MediaStore受控副本、原VideoKernel CPU模块及唯一video_process.run_bounded。新增scene_models.py拥有canonical Scene及SceneRevisionInfo类型；scene_identity.py拥有唯一11字段hash与强ETag；scene_kernel.py拥有有界源PTS索引、低分辨率评分解析、切点和镜头内采样计划。禁止新增执行器、缓存全片像素或把旧Rea近似时间当源PTS。

有序实施：A1完成类型/hash及严格源索引/边界/采样算法；A2在真实工具预检后接一次低分辨率解码及有界帧抽取；A3补受控迁移、持久segmentJob及Scene API/薄时间轴。A2/A3具体命令/迁移准入另行冻结；不得把A1 helper通过当M1-A完成。后续M1-B按实际FrameRefs接Comfy固定9B，一镜头一调用；它的资源profile、CAS和批次证据仍须准入，不属于A1验证。

## A1冻结合同

- Scene字段与contracts/lvw.schema.json和设计1.1.2一致，id为逻辑ID，revision为版本号；SceneRevisionInfo携带独立不可变修订ID、原片SHA、time_basis/hash/etag。不改strict Job/ModelRun/旧batch DTO。
- hash严格11键：media_ref_id/media_sha256/revision/start_pts/end_pts/origin_pts/time_base_num/time_base_den/editor/time_basis/verified。数值须JSON整数，拒绝bool/float/string；verified为bool；verified当且仅当time_basis=decoded_pts。sorted紧凑UTF-8 JSON、ensure_ascii=False、allow_nan=False，随机ID/时间不参与。迁移SQLite0/1仅在专用row adapter显式转bool。
- 时间使用Fraction，t=(pts-origin)*num/den；区间[start,end)。source index仅接受解码器报告的整数PTS、同一实际时间基、单调且无缺失/重复，禁止按fps推算。末端只允许已核验的源视频结束PTS。反例返回SCENE_TIME_UNVERIFIED并给缺失/倒退计数，不产出“verified”伪分镜。
- 流式低分辨率评分规划用FFmpeg scdet；预期metadata帧序/PTS/score和showinfo实际时间基/关键帧标识需一一对应。解析器必须拒绝缺行、错误序号、不同PTS/time_base、不完整终态、NaN/Inf或越界score。此格式尚待A2在实际安装工具核实，不宣称本机现已支持或测试已通过。
- profile scene-scdet-10-v1：score>=10形成内部切点，阈值为算法参数，不改正式F1/边界误差门限；最多12段，超限拒绝不丢片缩分母。首帧必须匹配经核验origin；非零origin/VFR/负PTS按真实整数处理。索引上限16MiB、总检测120秒，A2必须实际证明有界执行及清理。
- 每段按1–4个等分窗中心选择最近的实际不同源帧，同距离取较早帧；保留请求target_seconds和实际source_pts，按源时间升序。单帧只支持姿态，不能证明动作变化。采样不足必须披露，不能复制帧填满分母；内部切点不得取未解码时间。

## 允许/禁止文件与验证

A1允许新lvw/backend/app/scene_models.py、scene_identity.py、scene_kernel.py及直接测试lvw/tests/test_scene_kernel.py；不改现有App、任务、存储、provider、插件、原始合同/manifest/分母/历史失败。本包不直接接入公开API或写真实数据库。A2/A3的owner范围需要另增准确条目，不能从规划推断当前授权。

局部Oracle：实际生产类型/hash/索引解析/选帧函数；canonical合法Scene逐字形状、11字段变更改变hash、排除随机ID/时钟、SQL bool转换、精确整数/同序列确定性；源PTS缺失/重复/倒退/时间基冲突/截断拒绝；非零及负origin/VFR、exact/one-over段数及索引字节上限；每段实际源帧半开区间和稳定去重。合成metadata只能证明解析/算法，不是FFmpeg实际PTS、切镜质量或模型语义。

源码完成提交候选后，按已有r1-persistence-cpu guard（名称沿用现有工具，不改其许可范围）封存精确测试节点、私有Git快照、临时根、工具hash和有限ACK，再用原bounded_exec执行一条定向命令。预算240秒、0模型/GPU/解码器/服务/浏览器/网络/下载/原数据库。保留stdout/stderr/退出码/清理；失败不跳过、不降低阈值、不自动跑GPU矩阵。集中独审留在M1生产链闭合后，不逐文件开审查窗口。
