# 开源发布说明

## 1. 发布前先确认这 4 件事

### 1. 数据是否可公开

你需要再次确认仓库中只保留：

- 脱敏后的文档
- 可公开展示的评测样本
- 项目代码

不要保留：

- 原始学习清单
- 未脱敏资料
- 个人简历
- `.env`
- 真实 API Key
- 内部过程文档

### 2. `.gitignore` 是否已经生效

当前建议忽略：

- `己知/`
- `学习/`
- `.env`
- `data/raw_private/`
- `vector_store/`
- `.cache/`
- 各类日志文件

### 3. License 先想清楚

这一项有真实法律含义，发布前建议你自己选定：

- `MIT`
  最宽松，适合个人项目展示
- `Apache-2.0`
  也比较宽松，条款比 MIT 更完整
- `GPL-3.0`
  更强调衍生作品继续开源

如果你主要是想做公开展示、方便别人学习，很多个人项目会先选 `MIT`。

### 4. README 是否站得住

发布前确认 `README.md` 已经能回答：

- 这是做什么的
- 怎么运行
- 怎么演示
- 当前边界是什么

## 2. 本地检查建议

发布前建议先跑：

```powershell
python -m app.cli ingest --pretty
python -m app.cli ask "如果要开启 ARCHIVELOG 最小步骤是什么" --pretty
python -m app.cli eval-retrieval --pretty
python -m app.cli compare-retrieval --pretty
```

如果要演示页面，再跑：

```powershell
.\run_demo.ps1
```

## 3. GitHub 开源的基本步骤

如果你还没初始化仓库，可以这样做：

```powershell
git init
git add .
git commit -m "init: open source ops rag minimal"
```

然后去 GitHub 新建一个仓库，例如：

- `ops-rag-minimal`

再把远程仓库地址绑定上去：

```powershell
git remote add origin https://github.com/你的用户名/ops-rag-minimal.git
git branch -M main
git push -u origin main
```

## 4. 发布前最值得再看一遍的目录

你可以重点检查：

- 根目录
- `docs/`
- `data/sanitized/`
- `.gitignore`

如果你看到以下目录没有被加入 Git：

- `己知/`
- `学习/`
- `data/raw_private/`
- `vector_store/`

那说明当前分层基本正确。

## 5. 建议的仓库可见性策略

如果你第一次发，建议：

1. 先建成 `private`
2. 自己检查一遍文件列表
3. 再切成 `public`

这样更稳。
