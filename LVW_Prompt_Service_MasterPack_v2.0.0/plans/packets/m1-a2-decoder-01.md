# M1-A2：受控解码及实际FrameRef源码准入

基线096eb2123c06d3cf2a863a6970095449d22951c3；唯一实现owner为Codex原实现树。A1定向CPU10通过，本机FFmpeg实际非零origin/VFR/3切点协议通过见reports/m1-native-preflight-02，原预检01快照依赖缺失失败及保留预约不改写。该事实只支持解码协议，不证明真实视频质量或正式Stage通过。

## 本轮架构裁决（内部实现，不改产品合同）

docs31原建议每镜头keyframe seek，但长GOP会导致多镜头重复解码同一区间。为保持千篇不缓存与有界工作量，本批采用：单受控原片快照→一次低分辨率检测/源PTS索引→一次提取本批所需的最多48个源帧到私有磁盘→每个镜头最多4个实图进入后续推理。保留keyframe索引供未来优化，不以本批实现声称已做keyframe seek。该裁决覆盖docs31的内部取帧策略句；公开Scene/FrameRef/Job、120秒检测、16MiB索引、60秒/256MiB输入、768长边、12镜头/4帧、420/30秒及父预算均不改。第二遍准备耗时仍计入实际任务/父预算，不另藏执行时间。

## Owner、范围与行为

- 新scene_decoder.py为唯一M1受控CPU解码owner，复用MediaStore.get/copy_for_analysis和video_process.run_bounded，不新增执行器。入口只接受登记media_id和服务端SourceIndex/镜头区间，不接受浏览器绝对路径/URL/自定义argv/filter。
- 一个context拥有临时源副本及帧目录。视频登记SHA/大小必须与快照一致；probe受限MOV/MP4、drefs关闭、file/pipe协议、CPU解码、限制像素，不读取音频/字幕/外部资源。probe/detection/输出读取前后检查取消与剩余截止，检测总120秒；所有实际进程由原runner回收。取消反馈/物理释放最终仍须任务链实测，不用本源码替代证明。
- 检测结果须完整真实PTS/原点/time base，stream.duration_ts确定源终点；缺失/非单调/不匹配拒绝。可复用来源/hash/profile/工具一致且由服务端核验的旧索引，但客户端不能伪造verified标记。本批先交付活context索引，不实现持久cache/迁移。
- 批次选帧以实际源ordinal选择，独立核对第二遍showinfo的PTS/time base与首次索引；不通过fps推测。PNG实际尺寸/格式/文件类型/大小验证后计算sha256，产生canonical形状的ShotFrameRef。重复图像SHA在每镜头中去重、重编连续index，披露实际1–4帧；不复制图片凑动作证据。不得将采样计划当FrameRef。
- 临时文件只在context内有效；失败、取消和正常返回均清理本context，目录身份异常/清理失败返回RESOURCE_RELEASE_PENDING，不宣称释放。原件与已登记媒体不改写，不清共享Comfy目录、不启动模型/服务。

允许：新lvw/backend/app/scene_decoder.py、相关lvw/tests/test_scene_decoder.py，scene_kernel.py提取共用showinfo解析函数，scene_models.py增加严格但canonical同形ShotFrameRef。禁止改公共API/DDL、Job/ModelRun旧形状、App/CLI、provider/插件/权重/分母/旧失败。A3持久任务/迁移/API/时间轴仍需另行源码准入。

自检Oracle：受控登记/快照hash、一次索引+一次批次取帧、实际PNG哈希/尺寸与真实PTS配对、同SHA去重、输入区间/帧数/索引来源拒绝、时间基/PTS/输出计数不符fail-closed、取消/超时与清理失败不伪绿、原文件不变。单测使用明确fake runner仅证明这些分支；实际原生owner另有限子收据验证，不能把fake图片算真实解码。

源码自检须固定候选/精确节点/完整快照(含contracts与templates)、原r1-persistence-cpu guard、bounded_exec、私有SQLite/temp根及root ACK；一条≤240秒定向命令，0GPU/模型/解码器/服务/浏览器/网络。真实CPU验证必须另绑定有限父授权子收据、候选/工具/样本/命令/预算/进程/清理，范围内自动派生，不重复请求人批。首次429/审批拒绝立即停。集中独审在M1生产链闭合后进行，不逐文件新建窗口。
