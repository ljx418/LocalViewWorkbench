# WF-MVP-01｜用户已批准的集中CPU纠偏02

原实现owner、原工作树 `lvw-wf-mvp-01`，基准 `6a87c9a103a9253783adc2cba76e1ea99a17ce46`。用户最新授权“如果不用GPU，则直接批准此类请求”，根控已核实本包不需要GPU。批准记录与最新治理只读主工作区 `reports/workflow-mvp-01/cpu-correction-approval.json` / AGENTS规则34；旧一次纠偏上限仅对本包纯CPU范围被新授权覆盖，旧失败/计数/总预算不清零。

## 一次修正未关闭的五组问题

阅读主工作区 `reports/workflow-mvp-01/independent-review/correction01-source-review.md` 和 `remaining-blockers.md`。以真实源码为准，不按测试条数做工作；不要重新扩写设计制度。

1. UI拆开“正在跟踪的请求”和“当前显示的结果”。展示卡片、raw、模型/媒体/图身份及导出来源必须是同一个记录。新结果pending前不能给旧编辑卡片换身份。切换素材明确保留原展示来源，或经显式确认清空；不得将旧图片卡当视频卡、新素材自动覆盖旧编辑。`failed/cancelled + not_started + released`应结束busy；未确认执行/清理仍锁定。
2. 取消时同步撤销该请求的全部结果发布，包括raw和成功状态；跟踪物理执行不等于发布结果。cancel响应/异常和轮询以epoch/id归属。父层admission必须随最新状态复算，状态定时器false能清掉旧true，不能只更新子层。保留明确unknown锁，不假称已停止。原合成DOM负例必须不会泄露canary。
3. 清理校验配置根至token及文件的整个路径链，拒绝父路径链接/逃逸/无法证明归属。仅删除本轮记录且已验证的文件；SaveImage名字须符合本轮keyframes输出，缺文件不伪称已验证产出。转码前记录可能产生的自有文件责任，失败残留纳入清理；删空目录失败必须影响终态。保留异常证据，禁止递归删共享树。
4. 图片camera/negative_prompt/uncertainties的错误类型不可归一化为空后算成功。与已有工作流规范匹配，允许真实unknown，拒绝占位。帧率不放宽>8fps；时间舍入若保留容差必须有明确界限依据，不改变80帧/640/10秒义务。顺手收紧prompt_id为非点路径段，history剩余deadline约束单次HTTP等待，限同一范围，不扩大功能。
5. 启动器用完整值比较配置签名，不用子串命中。Win/WSL根应归一后比较；不同配置选空闲端口而不误复用/终止旧进程。保持ASCII+CRLF。不要运行Windows启动器/服务，本包只修源码及纯CPU命令逻辑检查。

## 文件、命令与硬边界

允许文件沿原 implementation.md + correction-01.md，仍限 engine_preview/main/config/build_info、既有前端预览/App/API/types/helper/test/style及固定图、START_LVW.cmd/START_LVW_COMFY.cmd、直接受影响测试与实现收据；无旧R1持久化/SQL/合同/资源owner重构，不改根控测试脚本或审查结论。原packet与manifest不覆盖，新提交形成新候选。

只用已装本地工具：在 `<pack>/lvw` 运行 `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py tests/test_contract.py tests/test_unified_video.py`（可先定向新缺陷）；前端 `npm test`、`npm run typecheck`、`npm run build`。每命令≤240秒，累计自检≤900秒，保留首次失败和修复后原始日志，隔离tmp/pytest；临时只读node_modules链接用后移除。

**GPU/model/API/server/browser/network/download均0。** 不访问Comfy/Ollama端点、不读队列、不加载权重、不启动本地服务/浏览器，不修改Comfy安装。CPU传输double仅证明负例，不能宣布真实验收PASS。

本包最多60活跃Agent分钟，仍从原8累计Agent小时扣除；到限输出完成和集中缺口，不继续拆微包。首次429/审批拒绝立即停，不重试/切供应商/root接手；同路线连续两次修复无新证据须停止。独审和真实出门门槛保留。

## 交付

同一工作树提交候选，保存 `reports/workflow-mvp-01/implementation/correction-02-receipt.md`、原始命令/退出码/日志、五组修复映射、未关闭问题、实际活跃时长（不能精确取到就明确上下界）。READY_FOR_REVIEW，不自签PASS。root随后封存候选，复用原真实图视频计划与同一独审上下文；无需为本包再次向人类申请纯CPU纠偏许可。

Placement: this machine (local), the user named it.
