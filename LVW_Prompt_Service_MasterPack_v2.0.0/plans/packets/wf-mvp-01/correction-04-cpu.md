# WF-MVP-01｜CPU纠偏04：仅剩两条已复现路径

原ClaudeCode/原工作树；基准21616584d79b6a10f68550efa914d4e6464d8a42。用户CPU纠偏授权继续有效，不需重复确认。原8累计Agent小时不清零，目前保守余量2.5小时；本包目标15、硬限25活跃Agent分钟，必须以实际工具时钟/派发与提交时间报告，不能写未来时间或虚构45–50分钟。

先读主树 `reports/workflow-mvp-01/independent-review/correction03-source-review.md`。已有4项真实构建DOM负例PASS，组1/7/8原问题和成功warnings已关闭；不要再重构这些已关闭功能。本轮只改下列两处及直接测试：

1. **创建POST已发出但ID未返回时取消。** ID返回后应立刻开始独立GET跟踪，取消命令并行发送；不要先await取消回执才启动GET。取消命令回包仅作确认，不能倒退物理状态。创建回包丢失且用户已取消时不得归idle并声称已取消，应为提交结果未知并沿服务准入核对，保留明确不确定文案。所有异步分支捕获原epoch/id；不得全局interrupt或假终止。必要时将这一个命令改为安全的fire-and-track callback，单独捕获异常，不新造通用任务平台。
2. **视频无SaveImage回执时output/token悬空链接。** 必须核验到token本身，不能只验证output_root后用is_dir false推断absent。源码已由独审CPU复现 `token_link=True output=absent cleanup=released`，应变为unconfirmed/unknown且链接保持不动。链接/不可读/不可证明不是已核实不存在。用同一可信边界处理，无递归删除；完整复现命令在独审报告内，补一项直接负例即可。

允许文件沿既有packet，仅上述前端请求分支/backend输出归属、直接关联测试及实施收据；不扩大公共API、旧R1、SQL或资源owner。CPU定向运行新增负例及必要已受影响套件，前端类型/构建并更新dist。无需又跑完整无关回归；保留原始命令/退出码/首次失败。GPU/模型/端点/网络/服务/浏览器/下载全部0，不擅自运行根控headless脚本。

交付一个新commit，`implementation/correction-04-receipt.md`及原始日志，READY_FOR_REVIEW。根控随后在0模型成本下验证现有四项DOM和新增“创建取消回执挂起但GET可推进”时序，再在同一独审上下文复核这两处；不重启新全量独审矩阵。原真实模型尝试槽位仍未使用，Comfy外部任务不得打断。

Placement: this machine (local), the user named it.
