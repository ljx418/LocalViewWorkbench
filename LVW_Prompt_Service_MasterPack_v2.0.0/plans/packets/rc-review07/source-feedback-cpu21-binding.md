# CPU21命名修正的两处实参冲突

原Task/Run与GPU hold不变。root读取a6d2fb3cec9c968fadec6b9f7e227bb4f94c73d1实际diff发现：ProfileTerminal.record_blocking签名为(self, reason, **fields)，新run/finalize两处均先传位置参数GENERATION_ROOT_EVIDENCE_MISSING，再传reason=root_evidence_reason(row)。这是同一reason的两次绑定，运行会TypeError；AST语法通过不能证明实参兼容。

只修这两处关键字为root_proof_reason=root_evidence_reason(row)，保持外层reason错误码GENERATION_ROOT_EVIDENCE_MISSING、原not root_facts_proven谓词、retain、root_missing/root_removed语义。不要改record_blocking签名或抑制异常，不扩测试矩阵/新平台。

仍SOURCE_ONLY，仅现有owner及必要导航收据更新；原node/断言不变，不执行pytest/import/collect/repro/build/GPU/native/model/browser/网络/原账。给最小source commit/导航tip与两处实际关键字位置，别重复全部历史。保持原Task开放，status/merge_ready后等root给健康链+root-replacement两项新ACK。首次429/审批拒绝即停，GPU hold不解除。

Placement: this machine (local), original visible ClaudeCode window.
