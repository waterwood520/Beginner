from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Any, Protocol

from app.models import SearchMatch


@dataclass(frozen=True)
class GenerationResult:
    answer: str
    mode: str
    warning: str | None = None


class AnswerGenerator(Protocol):
    def generate(
        self,
        question: str,
        references: list[SearchMatch],
        prompt: str,
    ) -> GenerationResult: ...


class ExtractiveAnswerGenerator:
    """Builds a grounded markdown answer directly from retrieved chunks."""

    NO_CONTEXT_ANSWER = """### 结论
信息不足。

### 操作步骤
当前知识库没有检索到相关资料，暂无可执行步骤。

### 注意事项
- 请先确认索引已构建完成。
- 建议改用更贴近 Linux / Oracle / Data Guard 场景的问法。

### 依据来源
- 当前没有可用参考资料。"""

    def generate(
        self,
        question: str,
        references: list[SearchMatch],
        prompt: str,
    ) -> GenerationResult:
        if not references:
            return GenerationResult(
                answer=self.NO_CONTEXT_ANSWER,
                mode="extractive_no_context",
            )

        top_match = references[0]
        code_block = self._extract_first_code_block(top_match.chunk.content)
        key_points = self._collect_key_points(
            question=question,
            top_match=top_match,
            remaining_matches=references[1:],
            code_block=code_block,
        )
        notes = self._collect_notes(
            question=question,
            top_match=top_match,
            remaining_matches=references[1:],
        )

        if self._is_high_risk_question(question) and not code_block:
            conclusion_lines = [
                "### 结论",
                "信息不足。",
                "当前命中的资料主要支持概念澄清和风险边界说明，不足以直接给出完整执行步骤。",
            ]
            step_lines = [
                "",
                "### 操作步骤",
                "1. 先确认你要修改的是实例标识、数据库名还是相关环境变量。",
                "2. 先查阅对应版本的官方文档，再在测试环境完成验证。",
                "3. 若现场资料不完整，请不要直接在生产环境执行高风险改动。",
            ]
        else:
            conclusion_lines = [
                "### 结论",
                self._build_conclusion(question=question, top_match=top_match, key_points=key_points),
            ]
            step_lines = self._build_steps(
                question=question,
                key_points=key_points,
                code_block=code_block,
            )

        source_lines = [
            "",
            "### 依据来源",
            *[
                f"- [参考{index}] {match.chunk.title_path}"
                for index, match in enumerate(references[:3], start=1)
            ],
        ]

        answer_sections = [
            *conclusion_lines,
            *step_lines,
            "",
            "### 注意事项",
            *[f"- {note}" for note in notes],
            *source_lines,
        ]

        return GenerationResult(
            answer="\n".join(answer_sections).strip(),
            mode="extractive",
        )

    def _build_conclusion(
        self,
        *,
        question: str,
        top_match: SearchMatch,
        key_points: list[str],
    ) -> str:
        if self._is_operational_question(question):
            return "根据当前命中的资料，建议按下面的最小步骤处理。"
        if key_points:
            return f"根据当前命中的资料，核心结论是：{key_points[0]}"
        short_title = top_match.chunk.title_path.split(" > ")[-1]
        return f"根据当前命中的资料，优先查看“{short_title}”对应内容。"

    def _build_steps(
        self,
        *,
        question: str,
        key_points: list[str],
        code_block: str | None,
    ) -> list[str]:
        lines = ["", "### 操作步骤"]
        if code_block and self._is_operational_question(question):
            lines.extend(
                [
                    "1. 可直接参考以下命令或 SQL 顺序执行：",
                    code_block,
                ]
            )
            for index, point in enumerate(key_points[:2], start=2):
                lines.append(f"{index}. {point}")
            return lines

        if key_points and self._is_operational_question(question):
            for index, point in enumerate(key_points[:4], start=1):
                lines.append(f"{index}. {point}")
            return lines

        lines.append("本问题以概念说明为主，无额外操作步骤。")
        return lines

    def _collect_key_points(
        self,
        *,
        question: str,
        top_match: SearchMatch,
        remaining_matches: list[SearchMatch],
        code_block: str | None,
    ) -> list[str]:
        query_terms = self._extract_query_terms(question)
        top_points = self._extract_points_from_chunk(top_match.chunk.content, query_terms)

        if not top_points and code_block:
            top_points = [self._summarize_code_block(code_block)]

        if self._is_operational_question(question) and top_points:
            return top_points[:4]

        collected = list(top_points[:4])
        for match in remaining_matches[:3]:
            if len(collected) >= 4:
                break
            if not self._is_compatible_reference(top_match, match):
                continue
            for point in self._extract_points_from_chunk(match.chunk.content, query_terms):
                if point not in collected:
                    collected.append(point)
                if len(collected) >= 4:
                    break

        if collected:
            return collected

        fallback_title = top_match.chunk.title_path.split(" > ")[-1]
        return [f"优先查看“{fallback_title}”对应片段。"]

    def _collect_notes(
        self,
        *,
        question: str,
        top_match: SearchMatch,
        remaining_matches: list[SearchMatch],
    ) -> list[str]:
        note_keywords = ("注意", "建议", "不要", "必须", "可选", "推荐", "风险", "说明")
        query_terms = self._extract_query_terms(question)
        notes: list[str] = []
        all_matches = [top_match, *remaining_matches[:3]]

        for match in all_matches:
            for point in self._extract_points_from_chunk(match.chunk.content, query_terms):
                if not any(keyword in point for keyword in note_keywords):
                    continue
                if point not in notes:
                    notes.append(point)
                if len(notes) >= 3:
                    break
            if len(notes) >= 3:
                break

        if self._is_high_risk_question(question):
            risk_note = "该问题涉及高风险配置变更，请先在测试环境验证，再决定是否用于正式环境。"
            if risk_note not in notes:
                notes.insert(0, risk_note)

        default_note = "以上回答仅基于当前命中的参考资料；如果现场环境与资料不一致，请先核对再执行。"
        if default_note not in notes:
            notes.append(default_note)

        return notes[:4]

    def _extract_points_from_chunk(
        self, content: str, query_terms: list[str]
    ) -> list[str]:
        body = self._strip_title_path(content)
        body = re.sub(r"```[\w-]*\n.*?\n```", "", body, flags=re.DOTALL)
        points: list[str] = []

        for raw_line in body.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith(("- ", "* ")):
                points.append(line[2:].strip())
                continue
            if re.match(r"^\d+\.\s+", line):
                points.append(re.sub(r"^\d+\.\s+", "", line))
                continue
            if len(line) >= 10 and "标题路径" not in line:
                points.append(line)

        cleaned: list[str] = []
        for point in points:
            compact = re.sub(r"\s+", " ", point).strip(" -")
            if compact and compact not in cleaned:
                cleaned.append(compact)

        if not query_terms:
            return cleaned[:4]

        matched = [
            point
            for point in cleaned
            if any(term in point.lower() for term in query_terms)
        ]
        return (matched or cleaned)[:4]

    def _extract_first_code_block(self, content: str) -> str | None:
        match = re.search(r"```([\w-]*)\n(.*?)\n```", content, flags=re.DOTALL)
        if not match:
            return None
        language = match.group(1).strip() or ""
        code = match.group(2).strip()
        fence = f"```{language}" if language else "```"
        return f"{fence}\n{code}\n```"

    def _strip_title_path(self, content: str) -> str:
        lines = content.splitlines()
        if lines and lines[0].startswith("标题路径："):
            return "\n".join(lines[1:]).strip()
        return content.strip()

    def _extract_query_terms(self, question: str) -> list[str]:
        stop_terms = {
            "如何",
            "怎么",
            "怎样",
            "什么",
            "哪些",
            "是不是",
            "是否",
            "最小",
            "步骤",
            "当前",
            "需要",
        }
        terms = re.findall(r"[\u4e00-\u9fff]{2,}|[a-z0-9_.$/-]{2,}", question.lower())
        return [term for term in terms if term not in stop_terms]

    def _is_operational_question(self, question: str) -> bool:
        return any(
            keyword in question
            for keyword in ("如何", "怎么", "步骤", "开启", "查看", "检查", "确认", "执行")
        )

    def _is_high_risk_question(self, question: str) -> bool:
        risk_keywords = (
            "实例名",
            "数据库名",
            "db_name",
            "oracle_sid",
            "重命名",
            "rename",
            "控制文件",
            "恢复",
            "切换",
            "resetlogs",
            "drop",
            "删除",
        )
        lower_question = question.lower()
        return any(keyword in lower_question for keyword in risk_keywords)

    def _is_compatible_reference(
        self, top_match: SearchMatch, candidate_match: SearchMatch
    ) -> bool:
        if candidate_match.chunk.source != top_match.chunk.source:
            return False
        top_parts = top_match.chunk.title_path.split(" > ")
        candidate_parts = candidate_match.chunk.title_path.split(" > ")
        shared_depth = min(len(top_parts), len(candidate_parts), 3)
        return top_parts[:shared_depth] == candidate_parts[:shared_depth]

    def _summarize_code_block(self, code_block: str) -> str:
        lines = [
            line.strip()
            for line in code_block.splitlines()
            if line.strip() and not line.strip().startswith("```")
        ]
        if not lines:
            return "优先执行首条参考片段中的命令或 SQL。"
        if len(lines) == 1:
            return f"可直接执行 `{lines[0]}`。"
        sequence = " -> ".join(f"`{line}`" for line in lines[:4])
        return f"建议按 {sequence} 的顺序执行。"


class OpenAICompatibleAnswerGenerator:
    """Calls an OpenAI-compatible chat-completions endpoint via the OpenAI SDK."""

    def __init__(
        self,
        *,
        model_name: str,
        api_base_url: str,
        api_key: str,
        temperature: float,
        max_tokens: int,
        timeout_seconds: int,
        fallback_generator: AnswerGenerator,
        enable_thinking: bool = False,
        extra_body_json: str | None = None,
        strict: bool = False,
    ) -> None:
        self.model_name = model_name
        self.api_base_url = api_base_url.rstrip("/")
        self.api_key = api_key
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout_seconds = timeout_seconds
        self.fallback_generator = fallback_generator
        self.enable_thinking = enable_thinking
        self.extra_body_json = extra_body_json
        self.strict = strict
        self._client = self._build_client()

    def generate(
        self,
        question: str,
        references: list[SearchMatch],
        prompt: str,
    ) -> GenerationResult:
        if not references:
            return self.fallback_generator.generate(question, references, prompt)

        if self._should_use_grounded_fallback(question, references):
            return self.fallback_generator.generate(question, references, prompt)

        try:
            answer = self._call_chat_completions(prompt)
        except Exception as exc:  # pragma: no cover - depends on network/api key
            if self.strict:
                raise RuntimeError(f"LLM generation failed: {exc}") from exc
            fallback = self.fallback_generator.generate(question, references, prompt)
            return GenerationResult(
                answer=fallback.answer,
                mode=fallback.mode,
                warning=(
                    "openai_compatible generation failed, "
                    f"fell back to extractive: {exc}"
                ),
            )

        return GenerationResult(
            answer=answer,
            mode="openai_compatible",
        )

    def _should_use_grounded_fallback(
        self,
        question: str,
        references: list[SearchMatch],
    ) -> bool:
        top_content = references[0].chunk.content
        if self._is_operational_question(question) and "```" in top_content:
            return True
        if self._is_high_risk_question(question) and not self._has_procedural_support(references):
            return True
        return False

    def _build_client(self):
        try:
            from openai import OpenAI
        except ImportError as exc:  # pragma: no cover - guarded by installation step
            raise RuntimeError(
                "OpenAI SDK is not installed. Install the 'openai' package first."
            ) from exc

        return OpenAI(
            api_key=self.api_key,
            base_url=self.api_base_url,
            timeout=self.timeout_seconds,
        )

    def _call_chat_completions(self, prompt: str) -> str:
        request_payload: dict[str, Any] = {
            "model": self.model_name,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        extra_body = self._build_extra_body()
        if extra_body:
            request_payload["extra_body"] = extra_body

        response = self._client.chat.completions.create(**request_payload)
        choices = getattr(response, "choices", None) or []
        if not choices:
            raise RuntimeError("response did not include choices")

        message = getattr(choices[0], "message", None)
        if message is None:
            raise RuntimeError("response did not include a message")

        content = getattr(message, "content", None)
        parsed_text = self._extract_text_content(content)
        if parsed_text:
            return parsed_text

        raise RuntimeError("response did not include usable text content")

    def _build_extra_body(self) -> dict[str, Any] | None:
        payload: dict[str, Any] = {}
        if self.enable_thinking:
            payload["enable_thinking"] = True

        if self.extra_body_json:
            try:
                user_payload = json.loads(self.extra_body_json)
            except json.JSONDecodeError as exc:
                raise RuntimeError(
                    "RAG_GENERATION_EXTRA_BODY_JSON is not valid JSON"
                ) from exc
            if not isinstance(user_payload, dict):
                raise RuntimeError(
                    "RAG_GENERATION_EXTRA_BODY_JSON must be a JSON object"
                )
            payload.update(user_payload)

        return payload or None

    def _extract_text_content(self, content: Any) -> str | None:
        if isinstance(content, str) and content.strip():
            return content.strip()
        if isinstance(content, list):
            text_parts = []
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    text = item.get("text", "")
                    if text:
                        text_parts.append(text)
                    continue
                item_type = getattr(item, "type", None)
                text_value = getattr(item, "text", None)
                if item_type == "text" and text_value:
                    text_parts.append(text_value)
            joined = "".join(text_parts).strip()
            if joined:
                return joined
        return None

    def _has_procedural_support(self, references: list[SearchMatch]) -> bool:
        support_keywords = (
            "步骤",
            "命令",
            "sql",
            "alter ",
            "startup ",
            "shutdown ",
            "执行",
            "检查",
            "验证",
        )
        for match in references[:3]:
            content = match.chunk.content.lower()
            if "```" in content:
                return True
            if any(keyword in content for keyword in support_keywords):
                return True
        return False

    def _is_operational_question(self, question: str) -> bool:
        return any(
            keyword in question
            for keyword in ("如何", "怎么", "步骤", "开启", "查看", "检查", "确认", "执行")
        )

    def _is_high_risk_question(self, question: str) -> bool:
        risk_keywords = (
            "实例名",
            "数据库名",
            "db_name",
            "oracle_sid",
            "重命名",
            "rename",
            "控制文件",
            "恢复",
            "切换",
            "resetlogs",
            "drop",
            "删除",
        )
        lower_question = question.lower()
        return any(keyword in lower_question for keyword in risk_keywords)
