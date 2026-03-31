# 公开演示手册

## 推荐演示顺序

1. 先说明项目定位
2. 展示脱敏数据目录
3. 重建索引
4. 演示一个操作型问题
5. 演示一个概念型问题
6. 演示一个越界问题
7. 运行评测
8. 如有需要，再展示 dense / hybrid 对比

## 可直接使用的问题

### 操作型

- `如果要开启 ARCHIVELOG 最小步骤是什么`

### 概念型

- `Recovery Catalog 是不是必须`
- `Data Guard 主库需要满足哪些基础条件`

### 越界拒答

- `前端首屏加载慢怎么优化`

## 演示重点

- 数据来自脱敏后的运维资料，不是随意拼接的网页文本
- 检索链路使用真实 embedding 和向量库
- 当前支持 dense / hybrid 两种检索模式
- 如启用了真实生成，回答模式会从 `extractive` 变为 `openai_compatible`
- 回答附带引用来源，便于说明可解释性
- 对越界问题会拒答，而不是胡乱生成
- 项目自带 `v2` 评测集，可以证明效果不是偶然命中

## 推荐演示方式

优先使用本地页面：

```powershell
.\run_demo.ps1
```

如果只想用终端演示，也可以：

```powershell
python -m app.cli ingest --pretty
python -m app.cli ask "如果要开启 ARCHIVELOG 最小步骤是什么" --pretty
python -m app.cli eval-retrieval --pretty
python -m app.cli compare-retrieval --pretty
```
