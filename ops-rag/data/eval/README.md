# Retrieval Eval 数据目录

当前目录用于存放最小版检索评测集。

建议约束：

- 使用 `jsonl`
- 每行一题
- 保持脱敏
- 优先覆盖真实会问到的运维问题
- 同时保留少量越界拒答样本

当前题集：

- `retrieval_eval_v1.jsonl`
- `retrieval_eval_v2.jsonl`

建议：

- `v1` 作为最小入门集
- `v2` 作为默认回归集
- 新的检索优化优先在 `v2` 上对比 before / after
