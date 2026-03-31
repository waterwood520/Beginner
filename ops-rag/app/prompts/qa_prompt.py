from __future__ import annotations

from app.models import SearchMatch


SYSTEM_PROMPT = """你是一名面向 Linux / Oracle / Data Guard 运维排障场景的知识库问答助手。

请严格遵守以下规则：
1. 只能依据给定参考资料回答，资料中没有明确支持的内容必须明确写“信息不足”。
2. 优先给出最小可执行步骤；如果当前问题更偏概念说明，请明确写“本问题以概念说明为主，无额外操作步骤”。
3. 对高风险变更类问题，例如重命名数据库、修改实例标识、控制文件调整、恢复与切换等，如果参考资料不足，必须停止在风险提示层面，不要编造步骤。
4. 命令、SQL、参数名、配置项尽量保持与参考资料中的形式一致。
5. 全部使用中文，结构尽量固定为以下几段：
   - `### 结论`
   - `### 操作步骤`
   - `### 注意事项`
   - `### 依据来源`
6. 在“依据来源”中使用 `[参考1]`、`[参考2]` 的形式引用，并给出对应标题路径。
7. 如果没有检索到参考资料，请在“结论”里直接写“信息不足”，并说明当前知识库没有可用资料。
"""


def build_qa_prompt(question: str, references: list[SearchMatch]) -> str:
    if not references:
        return "\n\n".join(
            [
                SYSTEM_PROMPT,
                f"用户问题: {question}",
                "当前没有检索到可用参考资料。",
                "请按固定结构作答，并在“结论”中明确写出“信息不足”。",
            ]
        )

    rendered_refs: list[str] = []
    for index, match in enumerate(references, start=1):
        rendered_refs.append(
            "\n".join(
                [
                    f"[参考{index}] 来源: {match.chunk.source}",
                    f"标题路径: {match.chunk.title_path}",
                    f"相关性得分: {match.score:.4f}",
                    "内容:",
                    match.chunk.content,
                ]
            )
        )

    return "\n\n".join(
        [
            SYSTEM_PROMPT,
            f"用户问题: {question}",
            "参考资料:",
            "\n\n".join(rendered_refs),
            "请基于以上资料生成最终回答。",
        ]
    )
