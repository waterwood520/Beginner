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
    "可以",
    "推荐",
    "进行",
    "时候",
    "当前的",
}

QUERY_ALIAS_GROUPS: dict[str, tuple[str, ...]] = {
    "archivelog": ("archivelog", "archive log", "归档模式", "归档"),
    "force_logging": ("force logging", "force_logging", "强制日志"),
    "control_files": ("control file", "control files", "控制文件"),
    "data_files": ("data file", "data files", "数据文件"),
    "recovery_catalog": ("recovery catalog", "恢复目录", "catalog"),
    "oracle_sid": ("oracle_sid", "oracle sid", "实例名", "数据库名"),
    "password_file": ("密码文件", "password file", "orapwd", "orapw"),
    "firewalld": ("firewalld", "防火墙"),
    "iptables": ("iptables",),
    "time_sync": ("chronyd", "chronyc", "timedatectl", "时间同步", "时区"),
    "nmcli_network": ("nmcli", "networkmanager", "网络配置", "gateway", "ipaddr"),
    "legacy_network": ("老系统", "网卡配置文件", "ifcfg", "network-scripts"),
    "network_validation": ("最小验证", "改完之后", "改 ip 前", "改ip前", "ssh 断连"),
    "service_logs": ("systemctl", "journalctl", "日志", "服务启动失败"),
    "lvm_storage": ("lvm", "xfs", "ext4", "lsblk", "pvs", "vgs", "lvs"),
    "db_unique_name": ("db_unique_name", "db unique name", "唯一名"),
    "standby_redo": ("standby redo log", "standby redo", "srl", "备库日志组"),
    "core_parameters": (
        "核心参数",
        "参数概念",
        "log_archive_config",
        "log_archive_dest",
        "fal_server",
        "standby_file_management",
    ),
    "dataguard_sync": (
        "apply lag",
        "transport lag",
        "redo apply",
        "同步状态",
        "正在同步",
        "应用日志",
    ),
    "broker": ("broker", "dgmgrl"),
    "duplicate_for_standby": (
        "duplicate for standby",
        "for standby",
        "duplicate database",
        "rman duplicate",
    ),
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
    "network",
    "网卡",
    "时区",
    "yum",
    "dnf",
    "ifcfg",
    "chronyd",
    "oracle_sid",
    "db_unique_name",
    "recovery catalog",
    "redo apply",
    "orapwd",
)


@dataclass(frozen=True)
class QuerySignal:
    normalized_question: str
    query_terms: list[str]
    active_aliases: list[str]


class RetrievalService:
    """Indexes chunks and executes dense or hybrid similarity search with reranking."""

    def __init__(
        self,
        store: QdrantVectorStore,
        embedding_provider: EmbeddingProvider,
        retrieval_mode: str = "hybrid",
        score_threshold: float | None = None,
        candidate_pool_size: int = 60,
        candidate_pool_multiplier: int = 10,
        lexical_candidate_limit: int = 12,
        lexical_candidate_min_score: float = 0.22,
    ) -> None:
        self.store = store
        self.embedding_provider = embedding_provider
        self.retrieval_mode = retrieval_mode
        self.score_threshold = score_threshold
        self.candidate_pool_size = candidate_pool_size
        self.candidate_pool_multiplier = candidate_pool_multiplier
        self.lexical_candidate_limit = lexical_candidate_limit
        self.lexical_candidate_min_score = lexical_candidate_min_score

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

        if self.retrieval_mode == "dense":
            raw_matches = self._dense_search(query_embedding=query_embedding, limit=limit)
        elif self.retrieval_mode == "hybrid":
            dense_matches = self._dense_search(query_embedding=query_embedding, limit=limit)
            keyword_matches = self._keyword_search(signal=signal)
            raw_matches = self._merge_ranked_matches(dense_matches, keyword_matches)
        else:
            raise ValueError(f"Unsupported retrieval mode: {self.retrieval_mode}")

        ranked_matches = sorted(
            (
                SearchMatch(
                    chunk=match.chunk,
                    score=(
                        match.score
                        + self._topic_boost(signal.normalized_question, match.chunk)
                        + self._lexical_boost(signal, match.chunk)
                        + self._cross_topic_adjustment(signal, match.chunk)
                    ),
                )
                for match in raw_matches
            ),
            key=lambda item: item.score,
            reverse=True,
        )
        matches = self._dedupe_matches(ranked_matches, limit=limit)

        if self._looks_out_of_domain(signal, matches):
            return []
        return matches

    def _dense_search(
        self, query_embedding: list[float], limit: int
    ) -> list[SearchMatch]:
        return self.store.search(
            query_embedding=query_embedding,
            limit=max(limit * self.candidate_pool_multiplier, self.candidate_pool_size),
            score_threshold=self.score_threshold,
        )

    def _keyword_search(self, signal: QuerySignal) -> list[SearchMatch]:
        scored_candidates: list[SearchMatch] = []
        for chunk in self.store.load_chunks():
            lexical_score = self._keyword_recall_score(signal, chunk)
            if lexical_score < self.lexical_candidate_min_score:
                continue
            scored_candidates.append(
                SearchMatch(
                    chunk=chunk,
                    score=0.35 + lexical_score,
                )
            )
        scored_candidates.sort(key=lambda item: item.score, reverse=True)
        return scored_candidates[: self.lexical_candidate_limit]

    def _merge_ranked_matches(
        self,
        dense_matches: list[SearchMatch],
        keyword_matches: list[SearchMatch],
    ) -> list[SearchMatch]:
        merged: dict[str, SearchMatch] = {}
        source_count: dict[str, int] = {}

        for match in dense_matches:
            merged[match.chunk.chunk_id] = match
            source_count[match.chunk.chunk_id] = 1

        for match in keyword_matches:
            existing = merged.get(match.chunk.chunk_id)
            if existing is None:
                merged[match.chunk.chunk_id] = match
                source_count[match.chunk.chunk_id] = 1
                continue

            merged[match.chunk.chunk_id] = SearchMatch(
                chunk=existing.chunk,
                score=max(existing.score, match.score) + 0.05,
            )
            source_count[match.chunk.chunk_id] = source_count.get(match.chunk.chunk_id, 1) + 1

        merged_matches = list(merged.values())
        merged_matches.sort(key=lambda item: item.score, reverse=True)
        return merged_matches

    def _dedupe_matches(
        self, ranked_matches: list[SearchMatch], limit: int
    ) -> list[SearchMatch]:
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
                ("linux", "systemctl", "journalctl", "firewalld", "nmcli", "chronyd"),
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
                    "recovery catalog",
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
                    "broker",
                    "db_unique_name",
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

        if "开启" in signal.normalized_question and ("开启" in title or "如需开启" in title):
            score += 0.10
        if "查看" in signal.normalized_question and "查看" in title:
            score += 0.06
        if "确认" in signal.normalized_question and ("检查" in title or "确认" in title):
            score += 0.05
        if "必须" in signal.normalized_question and (
            "不是第一步必需" in combined
            or "不是第一版必需项" in combined
            or "可选" in combined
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

        if "legacy_network" in signal.active_aliases and (
            "老系统常见做法" in title or "ifcfg" in content
        ):
            score += 0.18
        if "network_validation" in signal.active_aliases and (
            "最小验证" in title or "ping -c 4" in content
        ):
            score += 0.22
        if "core_parameters" in signal.active_aliases and "核心参数概念" in title:
            score += 0.26
        if "password_file" in signal.active_aliases and "dataguard" in chunk.topic:
            if "主库" in signal.normalized_question or "备库" in signal.normalized_question:
                score += 0.08
        if "recovery_catalog" in signal.active_aliases and "可选" in combined:
            score += 0.12

        return score

    def _keyword_recall_score(self, signal: QuerySignal, chunk: DocumentChunk) -> float:
        title = chunk.title_path.lower()
        content = chunk.content.lower()
        score = 0.0

        for alias_name in signal.active_aliases:
            variants = QUERY_ALIAS_GROUPS[alias_name]
            if any(variant in title for variant in variants):
                score += 0.24
            elif any(variant in content for variant in variants):
                score += 0.12

        title_term_hits = sum(1 for term in signal.query_terms if term in title)
        content_term_hits = sum(1 for term in signal.query_terms if term in content)
        score += min(title_term_hits * 0.10, 0.40)
        score += min(content_term_hits * 0.05, 0.25)

        if "legacy_network" in signal.active_aliases and (
            "老系统常见做法" in title or "ifcfg" in content
        ):
            score += 0.26
        if "network_validation" in signal.active_aliases and (
            "最小验证" in title or "ping -c 4" in content
        ):
            score += 0.28
        if "core_parameters" in signal.active_aliases and "核心参数概念" in title:
            score += 0.32
        if any(token in title for token in ("建议说法", "关键概念", "最小前提", "验证同步状态")):
            score += 0.04
        return score

    def _cross_topic_adjustment(self, signal: QuerySignal, chunk: DocumentChunk) -> float:
        if chunk.topic == "dataguard":
            if "force_logging" in signal.active_aliases and not any(
                keyword in signal.normalized_question
                for keyword in ("data guard", "dataguard", "主库", "备库", "broker", "standby")
            ):
                return -0.18
            if any(
                alias in signal.active_aliases
                for alias in ("recovery_catalog", "control_files", "data_files")
            ):
                return -0.14
            if "password_file" in signal.active_aliases and not any(
                keyword in signal.normalized_question for keyword in ("主库", "备库", "standby", "broker")
            ):
                return -0.06

        if chunk.topic == "oracle_backup_recovery":
            if "force_logging" in signal.active_aliases and not any(
                keyword in signal.normalized_question
                for keyword in ("data guard", "dataguard", "主库", "备库", "broker", "standby")
            ):
                return 0.08
            if any(
                alias in signal.active_aliases
                for alias in (
                    "standby_redo",
                    "dataguard_sync",
                    "broker",
                    "db_unique_name",
                    "core_parameters",
                )
            ):
                return -0.12
            if "主库" in signal.normalized_question or "备库" in signal.normalized_question:
                return -0.08

        return 0.0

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
            "什么是",
            "如何进行",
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
        top2_score = matches[1].score if len(matches) > 1 else 0.0
        top2_gap = top_score - top2_score

        return (
            not has_domain_hint
            and not signal.active_aliases
            and lexical_hits == 0
            and (top_score < 0.78 or (top_score < 0.88 and top2_gap < 0.04))
        )
