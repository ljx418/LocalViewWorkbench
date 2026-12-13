# R1 来源/UI 集中纠偏01

基线61be8e83，依据独审 `reports/r1-persistence/comfy-source-ui-review-01/review.md`。同一R1、同一实现包集中关闭R1-CS-M1/M2/M3，不开始compiler/import新功能。Codex实现，隔离审查者复核。0模型、0GPU、0新增真实服务/浏览器；仅候选封存后原执行器下的有界CPU/前端自检。原失败、质量Major及预算保留。

- M1：media owner以登记的stored_sha256/stored_bytes校验普通持久副本，重启或缓存不能绕过。实际Comfy输入交接还要校验请求专属源快照（图片现有copy，视频在256MiB短片边界内增加受控原始副本，再由其转码）；不改变原件、不全片加载RAM，所有本次临时文件先登记再写并按原owner清理。新生成配置保留已验的持久副本SHA。来源投影也验证当前媒体owner，Comfy文稿绑定精确MediaRef ID，不能用同内容另一次上传冒名；旧legacy来源兼容不变。稳定错误复用MEDIA_INVALID/SOURCE_BINDING_INVALID，失败不提交模型或新修订。测试覆盖缓存/重启、同长度换字节、实际copy交接竞态、不写入/不提交/清理，以及相同内容不同ID的live/stored拒绝。
- M2：新overlay复用已冻结r1-workbench-save-v2的SaveRequest，保留restore_from_revision_id可选语义，旧v1/v2文件不改。真实公开恢复/复制请求与新来源响应都需离线Schema校验；缺字段不靠改断言放过。
- M3：创建history token前检查当前request generation，保存的每个await后核对代际，过期续步不夺走当前历史owner。列表读取也用自己的读序号丢弃旧回复。通过真实App handler模拟 A保存ACK→挂起列表S→打开B并挂起历史H→S→H，证明B历史和稿件保持。
- 同包人工路径回归：恢复A05/F03既有要求，资源锁不禁用纯人工保存；仍禁止保存/读取文稿在途时重复文稿操作和启动新分析，模型/文稿切换门禁不放松。新增资源释放未知但六字段可保存的实际App用例，不新增GPU运行。

允许文件：media.py、engine_preview.py、comfy_source.py、workbench.py、App.tsx、新来源overlay、对应backend/前端测试及生成dist/收据。strict canonical DTO、旧overlay、旧Stage manifest、模板/模型/plugin不改。不承诺OS恶意原生并发攻击防护或新增精确PTS。先一次源码纠偏+定向自检，再一次集中影响复核，禁止按每个发现拆小Agent循环。
