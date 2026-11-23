# CPU24：集中补齐夹具资源所有权

原Task task_8a1f96ceb8f3 / dispatch ctx_fe422181d8b5 / Run run_f2cd2a2d7fcd不变。root已核对原始CPU24：418 collected/418 PASS、1116children全部reaped/forced0、222.56秒；stderr1132字节含pid545389 unclosed subprocess transport及fd14/fd18、Event loop is closed。进程账reaped不能证明asyncio transport/管道已关闭，当前不能关闭review11的11-1或宣布Stage PASS。

## 明确解冻及范围

仅解冻lvw/tests/test_cleanup_review07.py和必要source-receipt.json/baseline-reproduction.md导航。修复测试夹具资源所有权，不改生产runtime/provider/公共合同/执行器/guard/正式189/29/预算。不增加测试节点，不删除或跳过旧节点、不抑制ResourceWarning/异常，不以GC/关闭全局loop/测试末尾进程表替代所属loop内释放。

先静态盘点该模块全部真实peer创建路径，包括_runtime间接启动、直接_spawn、生产run与ASGI driver。不要只修一处stderr PID，或把实现者提出的“19/14”当作已证明归属；交付启动路径→测试节点→原始process/readers/transport custody→finally所在loop的完整表。共用已有_capture_generation_custody/_finish_peer，避免另建清理平台或用全局autouse把所有测试业务状态改写。

捕获必须发生于任何runtime.close/start失败清空引用之前；即使断言失败/取消/超时，也在自己的仍存活loop内finally释放每一代peer。业务状态/拒绝/UNKNOWN/retain的Oracle先从生产路径取证、保持原语义；夹具善后不回写这些事实或生成成功终态。外部断言仍依赖runtime状态的节点，不能为了清理而伪造或清空native事实。

对原PID、readers、transport和原pipe身份作闭合检查；只有is_closing或Popen.wait仍不足。清理异常不得吞掉而使测试通过；原失败及清理失败均应可诊断。涉及捕获时机/kwargs要作AST静态核对，helper pins如有必须与实际字节匹配。

## 原地打转复盘及收束

同一告警先前只覆盖生产run/ASGI，遗漏旧peer节点，导致局部绿而完整回归仍有清理告警。本轮以全模块创建点/所有权表为完成条件，避免继续逐PID补洞。实现者的独占归因不代替独审；未证实的生产影响仍写未验证，不改生产代码去掩盖夹具问题。

本轮SOURCE_ONLY：只做既有允许的AST/JSON/哈希静态检查，不执行pytest/import/collect/repro/build/native/model/browser/network/原账。交付新候选、最小diff、完整所有权表和静态183/418保持证明；root随后对影响节点发一次有限CPU ACK，通过后集中回归，再独审。不得自运行、不得在ACK后再改源/收据，等root明确解冻。

GPU hold继续；首次429/审批拒绝立即停，不重试/包装/换路线。Task保持开放，不worker_done；不宣告Major关闭或Stage PASS。

Placement: this machine (local), original visible ClaudeCode window.
