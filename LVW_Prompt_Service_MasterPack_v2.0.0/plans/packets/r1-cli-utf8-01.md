# R1 CLI UTF-8 入口修复（同Stage源码准入）

基线 bff5065231888993f1120083ad5f81abbdd70409。当前集中独审仍只读该候选；本增量不修改其源码、原始证据、审查输入或执行次数。依据现有 R1 compiler/import packet 中“CLI编码UTF-8”义务、docs14及当前Codex全V1实现授权，准许同R1必要兼容修复，不激活M1。

问题：python -m app.cli 入口没有显式配置stdout/stderr编码，在Windows默认代码页或管道环境中，ensure_ascii=False的中文/非BMP字符可能乱码或报错，违背既有UTF-8约定。

唯一owner仍app.cli；允许文件仅 lvw/backend/app/cli.py、lvw/tests/test_compiler_import.py。只在实际模块入口配置UTF-8输出，不在模块导入或调用共享main时改宿主流；保留原命令、JSON/文本格式、错误码、有限读取、应用服务和数据库事务。不修改API/DTO/DDL、原存储兼容规则或任何旧测试阈值。

行为Oracle：用真实TextIOWrapper从cp1252初始状态驱动模块入口，实际编译含中文/非BMP文本，原始输出字节可按UTF-8无损解码并保留正文；缺失输入走原稳定错误分支，stderr同为UTF-8且不泄漏文件路径。另运行同文件现有编译/导入/导出负例与幂等检查。不生成模型调用或宣称原生Windows/便携包验收通过。

源码完成后普通提交固定候选；运行前由root封存精确测试节点、只读Git源码、依赖/guard/控制器hash、私有scratch/SQLite根及ACK。复用现有r1-persistence-cpu guard和bounded_exec，最多一次定向命令、240秒、0模型/GPU/服务/浏览器/网络/下载；失败保留原始记录，首次审批拒绝/429立即停止。独审按影响合入R1下一集中结论，不为此重复模型矩阵或回改bff审查结果。当前源码准入不自动授权任意测试。
