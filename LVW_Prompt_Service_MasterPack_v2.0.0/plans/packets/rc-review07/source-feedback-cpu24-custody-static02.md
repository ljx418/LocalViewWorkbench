# 84e41106静态审查：先修两处，尚不发执行ACK

原Task/Run/GPU hold及SOURCE_ONLY边界不变。本轮仍未执行任何候选测试。root读取aa8bb4e6实际diff和完整函数，发现以下两处，集中退回，不增加平台/矩阵/节点。

1. `test_07_2_stop_path_closes_the_retained_pipe_inside_its_own_event_loop`：现在`_run_with_custody`先执行finally中的`_finish_peer`（close stdin/transport），再返回process供外部断言`stdin.is_closing()`和`transport._closed`。这会把夹具关闭当作生产stop关闭的证据，违反先Oracle后善后的要求。请在scenario内、`await runtime.close()`及既有等待之后、任何fixture cleanup之前对原process的原stdin/transport取不可变观测值或直接完成原有断言；finally仅负责兜底释放。不得删原断言、改变其生产归属或放宽结果。不把善后状态当作生产结果。

2. `_public_analysis_race`：新`custody = _own_generation_custody(runtime)`确在startup前安装，但当前scenario的finally仍在`runtime.close()`的except/pass后结束，没有逐条`_finish_peer(None,custody=item)`；captured不等于released。请让该驱动的全部已捕获代在其原loop内finally逐条释放、闭合检查，单项失败不跳过后续代，并把清理失败报告为失败、不吞掉。managed_generation_replacement中旧手工`custody.append(_capture_generation_custody(runtime))`已被spawn钩子覆盖，应去重，避免把同一代当作独立两个资源所有权。保留业务终态/UNKNOWN/retain事实。

对21条表增加可核对的代码位置和“生产Oracle发生点→cleanup发生点”，实际核对调用关系，不能仅用_run_with_custody存在或capture存在推断闭合。owner表中公开驱动“finally已释放”的原说法须更正，保留旧候选历史。其余SOURCE_ONLY、静态AST/JSON/hash、原183/418/189/29、原预算、429/审批拒绝即停、禁止GPU/native/model/browser/network/原账不变。不运行pytest/import/collect/repro；源码和必要导航外不改。交付最小新候选后等待root ACK；Task开放不worker_done。

Placement: this machine (local), original visible ClaudeCode window.
