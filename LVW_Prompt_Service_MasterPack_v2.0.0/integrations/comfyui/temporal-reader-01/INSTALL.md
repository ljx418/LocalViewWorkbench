# 安装与恢复（本机尚未执行）

部署前停止相关受控Comfy实例并封存候选、工具、hash和子授权；不重启未知共享进程。

使用本包deploy.py status、install --dry-run、install，必须传--target指向绑定插件目录。先验证全部目标及基线备份；备份排他创建，不使用手工cp覆写备份。重复完整安装为无操作。writing日志、完整基线备份及精确manifest可解释的中断允许补完；installed日志仅允许补回缺失候选，不解释外部baseline替换。未知或损坏目标、错误备份、无法解释的混合状态拒绝并标needs_attention。

两文件不是原子事务；未知部分写入不得盲重放或宣称断电恢复。安装后复核两文件hash，受控启动检查object_info模式能力。LVW明确启用timestamped_images，节点不支持时拒绝视频提交。legacy默认对旧图保留。

至此仅私有临时目录验证，回滚见ROLLBACK.md。

## 重定向及候选字节边界

工具固定钉住两份基线和候选SHA256，拒绝改候选却沿用原封存。根及祖先目录、目标、备份和状态文件均拒绝symlink/reparse point。Windows目标必须用Windows原生Python执行此工具，不能从WSL的/mnt盘视图推断junction安全；包源可为已绑定的本机WSL UNC路径。须独占管理相关插件，lstat预检不承诺抵御恶意并发替换祖先目录。当前运行只读status验证正常实装，junction负例只写原生临时根，无安装文件写入。
