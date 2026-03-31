# 检索调优说明 v1.2

## 这一版做了什么

这一轮不是继续堆功能，而是把检索层做得更像一个可验证的工程底座：

- 把检索模式拆成 `dense` 和 `hybrid`
- 增加 `compare-retrieval` 命令，方便在同一套评测集上做前后对比
- 把评测集扩到 `retrieval_eval_v2.jsonl`
- 增加按主题、标签、失败原因和低裕量样本的评测输出
- 为本地 Qdrant 目录模式补了“只读快照回退”

## 为什么要做

如果只看问答效果，很难分清问题出在：

- embedding 召回
- 关键词覆盖
- 主题混淆
- 越界拒答

这一版的目标，是把这些问题都尽量量化出来。

## dense 和 hybrid 的区别

### dense

- 只依赖 embedding 检索
- 更接近“纯向量召回”
- 对中文长句、边界概念和标题锚点有时不够稳

### hybrid

- dense 检索作为主召回
- 再补一层轻量关键词 / 标题召回
- 最后做合并和重排

这里的 hybrid 仍然是“轻量工程版”，不是复杂搜索系统。

## 当前推荐命令

```powershell
python -m app.cli eval-retrieval --retrieval-mode dense --pretty
python -m app.cli eval-retrieval --retrieval-mode hybrid --pretty
python -m app.cli compare-retrieval --pretty
```

## 当前结论

在当前公开数据集和当前调优规则下：

- dense 已经可以稳定通过 `v2`
- hybrid 也可以稳定通过 `v2`
- 两种模式在当前 `53` 条样本上的总体通过率持平

这说明两件事：

1. 当前知识库规模还小，dense 已经够强
2. hybrid 的价值更多体现在“保底”和“可继续扩展”，而不是当前数据集上的大幅领先

## 一个很实际的工程问题

本地 Qdrant 目录模式不适合多个独立进程并发写入。

这一版做的处理是：

- 写入仍要求独占本地向量目录
- 只读评测 / 搜索在锁冲突时可退化为 `vector_store/chunk_index.json` 快照搜索

这让 CLI 和可视化页面同时存在时，评测不容易直接失效。

## 下一步可以继续怎么做

- 引入 reranker，看是否能在更难题上拉开 dense / hybrid 差距
- 继续扩充 `v2` 到 `80-100` 条
- 增加 answer-level eval
- 如果后面接入真实 LLM，再补 grounded answer 的引用质量评测
