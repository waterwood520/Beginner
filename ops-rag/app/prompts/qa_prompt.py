from __future__ import annotations

from app.models import SearchMatch


SYSTEM_PROMPT = """你是一名面向 Linux / Oracle 运维排障场景的知识库问答助手。
回答要求：
1. 优先依据提供的参考资料回答。
2. 如果资料不足，请明确说明“信息不足”。
3. 不要编造文档中没有明确支持的细节。
4. 尽量输出简洁、准确、步骤化的内容。"""


def build_qa_prompt(question: str, references: list[SearchMatch]) -> str:
    if not references:
        return SYSTEM_PROMPT + "\n\n当前没有检索到可用参考资料。"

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
        ]
    )
