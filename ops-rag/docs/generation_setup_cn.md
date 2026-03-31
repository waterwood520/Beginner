# 模型接入说明

## 目标

这个项目默认使用 `extractive`，也就是直接基于检索结果给出 grounded answer。

如果你想把它升级成“真实大模型生成”的版本，可以接入任何 **OpenAI-compatible** 接口，例如：

- 阿里云百炼兼容接口
- OpenAI 兼容网关
- 其他兼容 `chat.completions` 的服务

## 安全原则

只通过环境变量或本地 `.env` 文件传入密钥，不要：

- 把密钥写进代码
- 把密钥写进 README
- 把密钥提交到 Git 仓库
- 把密钥放进截图或日志

如果你曾经在聊天、终端、截图里暴露过密钥，建议尽快去对应平台控制台轮换。

## 推荐配置方式

### 1. 复制环境模板

```powershell
Copy-Item .env.example .env
```

### 2. 编辑 `.env`

下面以阿里云百炼兼容接口为例：

```env
RAG_GENERATION_PROVIDER=openai_compatible
RAG_GENERATION_MODEL=qwen3-max
RAG_GENERATION_API_BASE=https://dashscope.aliyuncs.com/compatible-mode/v1
DASHSCOPE_API_KEY=请填写你自己的密钥
RAG_GENERATION_ENABLE_THINKING=true
RAG_GENERATION_TEMPERATURE=0.2
RAG_GENERATION_MAX_TOKENS=700
RAG_GENERATION_TIMEOUT_SECONDS=60
RAG_GENERATION_STRICT=false
```

也可以不用 `DASHSCOPE_API_KEY`，改为：

```env
RAG_GENERATION_API_KEY=请填写你自己的密钥
```

项目会按下面顺序读取密钥：

1. `RAG_GENERATION_API_KEY`
2. `DASHSCOPE_API_KEY`
3. `OPENAI_API_KEY`

## 关于思考模式

如果你想兼容类似：

```python
extra_body={"enable_thinking": True}
```

这种能力，可以直接设置：

```env
RAG_GENERATION_ENABLE_THINKING=true
```

如果你还想传更多兼容参数，可以使用：

```env
RAG_GENERATION_EXTRA_BODY_JSON={"enable_thinking":true}
```

注意这里必须是合法 JSON 对象。

## 启用后如何验证

先保证索引已经构建：

```powershell
python -m app.cli ingest --pretty
```

然后直接提问：

```powershell
python -m app.cli ask "如果要开启 ARCHIVELOG 最小步骤是什么" --pretty
```

启用成功后：

- `answer_mode` 会显示为 `openai_compatible`

如果接口不可达、模型名错误或密钥配置有问题，而且：

- `RAG_GENERATION_STRICT=false`

系统会自动回退到 `extractive`，同时返回告警说明。

## 一个很重要的工程点

这个项目把“检索边界”和“生成边界”分开了：

- 检索仍然由本地知识库控制
- 大模型只基于检索出来的上下文生成回答

这也是为什么它更适合做简历项目：你能清楚讲明白哪一层在负责什么。
