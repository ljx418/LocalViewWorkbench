# 回滚

停止相关受控Comfy后使用deploy.py rollback --target <绑定插件目录>。写入前确认两个备份为原基线、目标没有未知字节；拒绝时保留现场，不使用mv逐文件猜测恢复。成功后复核两份hash。

回滚也非两文件原子事务。中断后仅在目标为精确baseline/candidate且两份备份有效时再执行；未知字节需needs_attention协调。备份不删除，仅成功后清除部署状态文件。
