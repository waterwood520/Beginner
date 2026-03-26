from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Protocol
from urllib import error, request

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
    """Builds a grounded answer directly from retrieved chunks."""

    def generate(
        self,
        question: str,
        references: list[SearchMatch],
        prompt: str,
    ) -> GenerationResult:
        if not references:
            return GenerationResult(
                answer="当前知识库没有检索到相关资料，请确认索引已构建，或换一种更贴近 Linux / Oracle / Data Guard 场景的问法。",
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

        answer_sections = [
            "根据当前知识库，最相关的结论如下：",
            *[f"{index}. {point}" for index, point in enumerate(key_points, start=1)],
        ]

        if code_block:
            answer_sections.extend(
                [
                    "",
                    "可直接参考的命令 / SQL：",
                    code_block,
                ]
            )

        short_title = top_match.chunk.title_path.split(" > ")[-1]
        answer_sections.extend(
            [
                "",
                f"首要依据：{short_title}",
                "如果你后续接入真实 LLM，这些参考片段也可以直接作为 grounded context。",
            ]
        )
        return GenerationResult(
            answer="\n".join(answer_sections).strip(),
            mode="extractive",
        )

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
            return top_points[:3]

        collected = list(top_points[:3])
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
        return [f"优先查看「{fallback_title}」对应片段。"]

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
            return cleaned[:3]

        matched = [
            point
            for point in cleaned
            if any(term in point.lower() for term in query_terms)
        ]
        return (matched or cleaned)[:3]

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
            "一下",
            "当前",
            "需要",
        }
        terms = re.findall(r"[\u4e00-\u9fff]{2,}|[a-z0-9_.$/-]{2,}", question.lower())
        return [term for term in terms if term not in stop_terms]

    def _is_operational_question(self, question: str) -> bool:
        return any(keyword in question for keyword in ("如何", "怎么", "步骤", "开启", "查看", "检查", "确认"))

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
    """Calls an OpenAI-compatible chat-completions endpoint."""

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
        strict: bool = False,
    ) -> None:
        self.model_name = model_name
        self.api_base_url = api_base_url.rstrip("/")
        self.api_key = api_key
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout_seconds = timeout_seconds
        self.fallback_generator = fallback_generator
        self.strict = strict

    def generate(
        self,
        question: str,
        references: list[SearchMatch],
        prompt: str,
    ) -> GenerationResult:
        if not references:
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
                warning=f"openai_compatible generation failed, fell back to extractive: {exc}",
            )

        return GenerationResult(
            answer=answer,
            mode="openai_compatible",
        )

    def _call_chat_completions(self, prompt: str) -> str:
        payload = {
            "model": self.model_name,
            "messages": [
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = request.Request(
            url=self._resolve_chat_completions_url(),
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=self.timeout_seconds) as response:
                raw_body = response.read()
        except error.HTTPError as exc:  # pragma: no cover - depends on network/api key
            detail = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc

        data = json.loads(raw_body.decode("utf-8"))
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError("response did not include choices")
        message = choices[0].get("message") or {}
        content = message.get("content")
        if isinstance(content, str) and content.strip():
            return content.strip()
        if isinstance(content, list):
            text_parts = [
                item.get("text", "")
                for item in content
                if isinstance(item, dict) and item.get("type") == "text"
            ]
            joined = "".join(text_parts).strip()
            if joined:
                return joined
        raise RuntimeError("response did not include usable text content")

    def _resolve_chat_completions_url(self) -> str:
        if self.api_base_url.endswith("/chat/completions"):
            return self.api_base_url
        if self.api_base_url.endswith("/v1"):
            return f"{self.api_base_url}/chat/completions"
        return f"{self.api_base_url}/v1/chat/completions"
