from __future__ import annotations

from dataclasses import dataclass
import re

from app.models import DocumentChunk, SearchMatch
from app.retrieval.embeddings import EmbeddingProvider
from app.retrieval.vector_store import QdrantVectorStore


STOP_TERMS = {
    "如何",
    "怎么",
    "怎样",
    "什么",
    "哪些",
    "当前",
    "最小",
    "步骤",
    "需要",
    "应该",
    "是否",
    "是不是",
    "一下",
    "请问",
    "多少",
}

QUERY_ALIAS_GROUPS: dict[str, tuple[str, ...]] = {
    "archivelog": ("archivelog", "archive log", "归档模式", "归档"),
    "force_logging": ("force logging", "force_logging", "强制日志"),
    "control_files": ("control file", "control files", "控制文件"),
    "data_files": ("data file", "data files", "数据文件"),
    "recovery_catalog": ("recovery catalog", "catalog", "恢复目录"),
    "oracle_sid": ("oracle_sid", "oracle sid", "实例名", "数据库名"),
    "firewalld": ("firewalld", "防火墙"),
    "time_sync": ("chronyd", "chronyc", "timedatectl", "时间同步"),
    "nmcli_network": ("nmcli", "网络配置", "gateway", "ipaddr", "ip route"),
    "standby_redo": ("standby redo log", "srl", "备库日志组"),
    "dataguard_sync": (
        "apply lag",
        "transport lag",
        "同步状态",
        "redo apply",
        "正在同步",
    ),
    "broker": ("broker", "dgmgrl"),
}

DOMAIN_HINTS: tuple[str, ...] = (
    "linux",
    "oracle",
    "rman",
    "archivelog",
    "归档",
    "data guard",
    "dataguard",
    "备库",
    "主库",
    "journalctl",
    "systemctl",
    "firewalld",
    "nmcli",
    "chronyd",
    "oracle_sid",
    "db_unique_name",
)


@dataclass(frozen=True)
class QuerySignal:
    normalized_question: str
    query_terms: list[str]
    active_aliases: list[str]


class RetrievalService:
    """Indexes chunks and executes local similarity search with light reranking."""

    def __init__(
        self,
        store: QdrantVectorStore,
        embedding_provider: EmbeddingProvider,
        score_threshold: float | None = None,
        candidate_pool_size: int = 60,
        candidate_pool_multiplier: int = 10,
    ) -> None:
        self.store = store
        self.embedding_provider = embedding_provider
        self.score_threshold = score_threshold
        self.candidate_pool_size = candidate_pool_size
        self.candidate_pool_multiplier = candidate_pool_multiplier

    def rebuild_index(self, chunks: list[DocumentChunk]) -> int:
        self.store.reset(vector_size=self.embedding_provider.get_dimension())
        if not chunks:
            return 0
        embeddings = self.embedding_provider.embed_documents(
            [self._build_embedding_text(chunk) for chunk in chunks]
        )
        self.store.upsert(chunks, embeddings)
        return len(chunks)

    def search(self, question: str, limit: int = 5) -> list[SearchMatch]:
        signal = self._build_query_signal(question)
        query_embedding = self.embedding_provider.embed_query(question)
        raw_matches = self.store.search(
            query_embedding=query_embedding,
            limit=max(limit * self.candidate_pool_multiplier, self.candidate_pool_size),
            score_threshold=self.score_threshold,
        )
        ranked_matches = sorted(
            (
                SearchMatch(
                    chunk=match.chunk,
                    score=(
                        match.score
                        + self._topic_boost(signal.normalized_question, match.chunk)
                        + self._lexical_boost(signal, match.chunk)
                    ),
                )
                for match in raw_matches
            ),
            key=lambda item: item.score,
            reverse=True,
        )
        matches: list[SearchMatch] = []
        seen_keys: set[tuple[str, str, str]] = set()
        for match in ranked_matches:
            dedupe_key = (
                match.chunk.source,
                match.chunk.title_path,
                match.chunk.content.strip(),
            )
            if dedupe_key in seen_keys:
                continue
            seen_keys.add(dedupe_key)
            matches.append(match)
            if len(matches) >= limit:
                break

        if self._looks_out_of_domain(signal, matches):
            return []
        return matches

    def _build_embedding_text(self, chunk: DocumentChunk) -> str:
        return "\n".join(
            [
                f"topic: {chunk.topic}",
                f"title_path: {chunk.title_path}",
                chunk.content,
            ]
        )

    def _topic_boost(self, normalized_question: str, chunk: DocumentChunk) -> float:
        rules: dict[str, tuple[tuple[str, ...], float]] = {
            "linux": (
                ("linux", "systemctl", "journalctl", "firewalld", "nmcli", "ss "),
                0.08,
            ),
            "oracle_backup_recovery": (
                (
                    "oracle",
                    "rman",
                    "archivelog",
                    "spfile",
                    "control file",
                    "归档",
                    "备份",
                    "恢复",
                    "实例",
                ),
                0.08,
            ),
            "dataguard": (
                (
                    "data guard",
                    "dataguard",
                    "standby",
                    "redo apply",
                    "备库",
                    "主库",
                ),
                0.08,
            ),
        }
        keywords, boost = rules.get(chunk.topic, ((), 0.0))
        if any(keyword in normalized_question for keyword in keywords):
            return boost
        return 0.0

    def _lexical_boost(self, signal: QuerySignal, chunk: DocumentChunk) -> float:
        title = chunk.title_path.lower()
        content = chunk.content.lower()
        combined = f"{title}\n{content}"
        score = 0.0

        for alias_name in signal.active_aliases:
            variants = QUERY_ALIAS_GROUPS[alias_name]
            if any(variant in title for variant in variants):
                score += 0.18
            elif any(variant in content for variant in variants):
                score += 0.10

        title_term_hits = sum(1 for term in signal.query_terms if term in title)
        content_term_hits = sum(1 for term in signal.query_terms if term in content)
        score += min(title_term_hits * 0.06, 0.24)
        score += min(content_term_hits * 0.03, 0.15)

        if "开启" in signal.normalized_question and (
            "开启" in title or "如需开启" in title
        ):
            score += 0.10
        if "查看" in signal.normalized_question and "查看" in title:
            score += 0.06
        if "确认" in signal.normalized_question and (
            "检查" in title or "确认" in title
        ):
            score += 0.05
        if "必须" in signal.normalized_question and (
            "不是第一步必需" in combined or "不是第一版必需项" in combined
        ):
            score += 0.12
        if self._is_archivelog_enable_question(signal):
            if "如需开启归档" in title:
                score += 0.24
            if "alter database archivelog" in content:
                score += 0.18
            if "startup mount" in content:
                score += 0.10
            if any(variant in title for variant in QUERY_ALIAS_GROUPS["force_logging"]):
                score -= 0.18
        if self._is_archivelog_check_question(signal) and "归档模式检查" in title:
            score += 0.18

        return score

    def _is_archivelog_enable_question(self, signal: QuerySignal) -> bool:
        return (
            "archivelog" in signal.active_aliases
            and any(term in signal.normalized_question for term in ("开启", "最小", "步骤"))
            and "force_logging" not in signal.active_aliases
        )

    def _is_archivelog_check_question(self, signal: QuerySignal) -> bool:
        return (
            "archivelog" in signal.active_aliases
            and any(term in signal.normalized_question for term in ("确认", "查看", "检查"))
        )

    def _build_query_signal(self, question: str) -> QuerySignal:
        normalized_question = self._normalize_text(question)
        query_terms = self._extract_query_terms(normalized_question)
        active_aliases = [
            alias_name
            for alias_name, variants in QUERY_ALIAS_GROUPS.items()
            if any(variant in normalized_question for variant in variants)
        ]
        return QuerySignal(
            normalized_question=normalized_question,
            query_terms=query_terms,
            active_aliases=active_aliases,
        )

    def _extract_query_terms(self, normalized_question: str) -> list[str]:
        compact = normalized_question
        for filler in (
            "如果要",
            "如何确认",
            "如何查看",
            "怎么确认",
            "怎么查看",
            "是不是就一定",
            "是不是",
            "是否",
        ):
            compact = compact.replace(filler, " ")

        terms = [
            term
            for term in re.findall(r"[\u4e00-\u9fff]{2,}|[a-z0-9_./$-]{2,}", compact)
            if term not in STOP_TERMS
        ]
        deduped_terms: list[str] = []
        for term in terms:
            if term not in deduped_terms:
                deduped_terms.append(term)
        return deduped_terms

    def _normalize_text(self, text: str) -> str:
        lowered = text.lower()
        lowered = re.sub(r"(?<=[a-z0-9])(?=[\u4e00-\u9fff])", " ", lowered)
        lowered = re.sub(r"(?<=[\u4e00-\u9fff])(?=[a-z0-9])", " ", lowered)
        lowered = re.sub(r"[\s_/\\|,，。；;：:（）()《》<>？?!！]+", " ", lowered)
        return lowered.strip()

    def _looks_out_of_domain(
        self, signal: QuerySignal, matches: list[SearchMatch]
    ) -> bool:
        if not matches:
            return False

        candidate_text = " ".join(
            self._build_embedding_text(match.chunk).lower() for match in matches
        )
        ascii_tokens = {
            token.lower()
            for token in re.findall(
                r"[A-Za-z][A-Za-z0-9_-]{2,}", signal.normalized_question
            )
        }
        if ascii_tokens and not any(token in candidate_text for token in ascii_tokens):
            return True

        lexical_hits = sum(
            1 for term in signal.query_terms if len(term) >= 2 and term in candidate_text
        )
        has_domain_hint = any(hint in signal.normalized_question for hint in DOMAIN_HINTS)
        top_score = matches[0].score

        return (
            not has_domain_hint
            and not signal.active_aliases
            and lexical_hits == 0
            and top_score < 0.78
        )
