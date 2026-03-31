from __future__ import annotations

from dataclasses import asdict
import html
from pathlib import Path

import streamlit as st

from app.config import GenerationConfig, RetrievalConfig
from app.eval.loader import load_retrieval_eval_cases
from app.eval.service import RetrievalEvalService
from app.runtime import build_knowledge_base_service


SAMPLE_QUESTIONS = [
    "如果要开启 ARCHIVELOG 最小步骤是什么",
    "Recovery Catalog 是不是必须",
    "如何确认数据库是否开启归档模式",
    "Data Guard 主库需要满足哪些基础条件",
    "我要修改数据库实例名，要进行哪些必要操作呢？",
    "前端首屏加载慢怎么优化",
]

DEFAULT_DATASET = Path("data/eval/retrieval_eval_v2.jsonl")


st.set_page_config(
    page_title="运维知识库 RAG",
    layout="wide",
)


@st.cache_resource(show_spinner=False)
def get_service(retrieval_mode: str):
    return build_knowledge_base_service(
        retrieval_config=RetrievalConfig(retrieval_mode=retrieval_mode)
    )


def render_styles() -> None:
    st.markdown(
        """
        <style>
        :root {
            --ops-bg: linear-gradient(135deg, #f4efe1 0%, #eef4ec 100%);
            --ops-card: rgba(255, 255, 255, 0.84);
            --ops-text: #182026;
            --ops-muted: #53606d;
            --ops-border: rgba(24, 32, 38, 0.09);
            --ops-accent: #215f4d;
            --ops-accent-soft: rgba(33, 95, 77, 0.10);
            --ops-warning: #8a4b08;
            --ops-warning-soft: rgba(255, 214, 102, 0.28);
        }
        .stApp {
            background: var(--ops-bg);
            color: var(--ops-text);
        }
        .block-container {
            padding-top: 2rem;
            padding-bottom: 2rem;
            max-width: 1240px;
        }
        .ops-hero, .ops-card, .ops-ref-card {
            background: var(--ops-card);
            border: 1px solid var(--ops-border);
            border-radius: 18px;
            box-shadow: 0 16px 40px rgba(22, 30, 36, 0.08);
            backdrop-filter: blur(10px);
        }
        .ops-hero {
            padding: 1.4rem 1.5rem;
            margin-bottom: 1rem;
        }
        .ops-card {
            padding: 1rem 1.1rem;
            margin-bottom: 0.95rem;
        }
        .ops-ref-card {
            padding: 0.95rem 1rem;
            margin-bottom: 0.8rem;
        }
        .ops-kicker {
            color: var(--ops-accent);
            font-size: 0.88rem;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            font-weight: 700;
            margin-bottom: 0.3rem;
        }
        .ops-title {
            font-size: 2rem;
            line-height: 1.15;
            font-weight: 800;
            margin: 0 0 0.45rem 0;
        }
        .ops-subtitle {
            color: var(--ops-muted);
            font-size: 1rem;
            line-height: 1.65;
            margin: 0;
        }
        .ops-answer-card {
            border-left: 5px solid var(--ops-accent);
        }
        .ops-chip-row {
            display: flex;
            gap: 0.6rem;
            flex-wrap: wrap;
            margin: 0.25rem 0 1rem 0;
        }
        .ops-chip {
            display: inline-flex;
            align-items: center;
            padding: 0.32rem 0.62rem;
            border-radius: 999px;
            font-size: 0.88rem;
            font-weight: 600;
            background: var(--ops-accent-soft);
            color: var(--ops-accent);
        }
        .ops-caption {
            color: var(--ops-muted);
            font-size: 0.92rem;
            margin-top: 0.35rem;
        }
        .ops-ref-title {
            font-size: 1rem;
            font-weight: 700;
            margin-bottom: 0.35rem;
        }
        .ops-ref-meta {
            color: var(--ops-muted);
            font-size: 0.92rem;
            line-height: 1.5;
        }
        .ops-ref-preview {
            margin-top: 0.7rem;
            font-size: 0.96rem;
            line-height: 1.65;
        }
        .ops-warning {
            background: var(--ops-warning-soft);
            border-left: 4px solid #c37b16;
            border-radius: 12px;
            padding: 0.85rem 1rem;
            color: var(--ops-warning);
            margin-bottom: 0.8rem;
            font-weight: 600;
        }
        .ops-empty {
            background: rgba(255, 244, 196, 0.45);
            border-radius: 12px;
            padding: 0.9rem 1rem;
            color: #8a6b04;
            border: 1px solid rgba(198, 155, 36, 0.14);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_state() -> None:
    st.session_state.setdefault("question", SAMPLE_QUESTIONS[0])
    st.session_state.setdefault("ask_limit", 5)
    st.session_state.setdefault("retrieval_mode", "hybrid")
    st.session_state.setdefault("last_answer_payload", None)
    st.session_state.setdefault("last_ingest_report", None)
    st.session_state.setdefault("last_eval_report", None)


def render_sidebar(service) -> None:
    st.sidebar.header("演示控制台")
    retrieval_service = service.retrieval_service
    store = retrieval_service.store
    has_index = store.has_collection()
    point_count = store.count_points()
    generation_config = GenerationConfig()

    st.sidebar.metric("索引状态", "已构建" if has_index else "未构建")
    st.sidebar.metric("当前向量点数", point_count)
    st.sidebar.metric("候选池大小", retrieval_service.candidate_pool_size)

    st.sidebar.selectbox(
        "检索模式",
        options=["hybrid", "dense"],
        key="retrieval_mode",
        help="hybrid 会额外加入轻量词法召回，更适合做稳健演示；dense 更适合做对比实验。",
    )

    st.sidebar.markdown("---")
    st.sidebar.caption("示例问题")
    for sample in SAMPLE_QUESTIONS:
        if st.sidebar.button(sample, key=f"sample_{sample}"):
            st.session_state["question"] = sample

    st.sidebar.markdown("---")
    st.sidebar.caption("当前默认配置")
    st.sidebar.write(f"- 检索: FastEmbed + Qdrant ({retrieval_service.retrieval_mode})")
    st.sidebar.write(f"- 回答: {generation_config.provider}")
    if generation_config.provider == "openai_compatible":
        st.sidebar.write(f"- 生成模型: {generation_config.model_name or '未配置'}")
    st.sidebar.write(f"- 评测集: {DEFAULT_DATASET.name}")
    st.sidebar.write("- 场景: Linux / Oracle / Data Guard")


def render_hero() -> None:
    st.markdown(
        """
        <div class="ops-hero">
            <div class="ops-kicker">Operations RAG Demo</div>
            <div class="ops-title">运维知识库 RAG 可视化演示页</div>
            <p class="ops-subtitle">
                这个页面用于直观展示检索结果、回答结构、引用来源、越界拒答与评测回归。
                它既适合本地调试，也更适合答辩、项目演示和面试讲解。
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_status_chips(payload: dict, retrieval_mode: str) -> None:
    reference_count = len(payload.get("references", []))
    warning_label = "有回退" if payload.get("answer_warning") else "无回退"
    st.markdown(
        f"""
        <div class="ops-chip-row">
            <span class="ops-chip">answer_mode: {payload["answer_mode"]}</span>
            <span class="ops-chip">retrieval_mode: {retrieval_mode}</span>
            <span class="ops-chip">references: {reference_count}</span>
            <span class="ops-chip">warning: {warning_label}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_answer_tab(service) -> None:
    st.subheader("问答演示")
    question_col, button_col = st.columns([6, 1.4], vertical_alignment="bottom")
    with question_col:
        question = st.text_input(
            "输入问题",
            key="question",
            placeholder="例如：如果要开启 ARCHIVELOG 最小步骤是什么",
        )
    with button_col:
        ask_clicked = st.button("开始提问", type="primary", use_container_width=True)

    limit = st.slider(
        "引用条数",
        min_value=3,
        max_value=8,
        value=st.session_state.get("ask_limit", 5),
        key="ask_limit",
    )

    if ask_clicked and question.strip():
        with st.spinner("正在检索并生成回答..."):
            response = service.answer(question=question.strip(), limit=limit)
        st.session_state["last_answer_payload"] = asdict(response)

    payload = st.session_state.get("last_answer_payload")
    if not payload:
        st.info("先输入一个问题并点击“开始提问”，这里会显示结构化回答、引用来源和 prompt 预览。")
        return

    render_status_chips(payload, service.retrieval_service.retrieval_mode)

    if payload.get("answer_warning"):
        st.markdown(
            f'<div class="ops-warning">提示：{payload["answer_warning"]}</div>',
            unsafe_allow_html=True,
        )

    st.markdown('<div class="ops-card ops-answer-card">', unsafe_allow_html=True)
    st.markdown("### 回答")
    st.markdown(payload["answer"])
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("### 引用来源")
    references = payload.get("references", [])
    if not references:
        st.markdown(
            '<div class="ops-empty">当前没有返回引用来源，这通常意味着问题超出了当前知识库范围。</div>',
            unsafe_allow_html=True,
        )
    else:
        for index, reference in enumerate(references, start=1):
            safe_title = html.escape(reference["title_path"])
            safe_source = html.escape(reference["source"])
            safe_preview = html.escape(reference.get("preview", ""))
            st.markdown(
                f"""
                <div class="ops-ref-card">
                    <div class="ops-ref-title">参考 {index}: {safe_title}</div>
                    <div class="ops-ref-meta">
                        来源文件：<code>{safe_source}</code><br/>
                        相关性得分：<code>{reference['score']:.4f}</code><br/>
                        chunk_id：<code>{reference['chunk_id']}</code>
                    </div>
                    <div class="ops-ref-preview">{safe_preview}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with st.expander("查看 prompt 预览", expanded=False):
        st.code(payload["prompt_preview"], language="markdown")


def render_ops_tab(service) -> None:
    st.subheader("索引与评测")
    action_col, eval_col = st.columns(2)

    with action_col:
        st.markdown("#### 重建知识库索引")
        st.caption("适合演示导入链路：扫描文档、清洗切片、embedding、写入向量库。")
        if st.button("重建索引", type="primary", use_container_width=True):
            with st.spinner("正在重建本地索引..."):
                report = service.rebuild_index().to_dict()
            st.session_state["last_ingest_report"] = report

    with eval_col:
        st.markdown("#### 运行最小评测")
        st.caption("运行 retrieval eval，检查主题命中、引用命中和越界拒答是否稳定。")
        if st.button("运行评测", use_container_width=True):
            with st.spinner("正在运行 retrieval eval..."):
                cases = load_retrieval_eval_cases(DEFAULT_DATASET)
                report = RetrievalEvalService(service.retrieval_service).run(
                    cases=cases,
                    dataset_path=DEFAULT_DATASET.as_posix(),
                    limit=5,
                ).to_dict()
            st.session_state["last_eval_report"] = report

    ingest_report = st.session_state.get("last_ingest_report")
    if ingest_report:
        st.markdown("#### 最近一次建库结果")
        metrics = st.columns(5)
        metrics[0].metric("扫描文件", ingest_report["scanned_files"])
        metrics[1].metric("处理文件", ingest_report["processed_files"])
        metrics[2].metric("阻塞文件", ingest_report["blocked_files"])
        metrics[3].metric("告警文件", ingest_report["flagged_files"])
        metrics[4].metric("索引 chunk", ingest_report["indexed_chunks"])

    eval_report = st.session_state.get("last_eval_report")
    if eval_report:
        st.markdown("#### 最近一次评测结果")
        metrics = st.columns(6)
        metrics[0].metric("总样本", eval_report["total_cases"])
        metrics[1].metric("通过样本", eval_report["passed_cases"])
        metrics[2].metric("通过率", eval_report["overall_pass_rate"])
        metrics[3].metric("主题准确率", eval_report["top1_topic_accuracy"])
        metrics[4].metric("拒答准确率", eval_report["reject_accuracy"])
        metrics[5].metric("平均 Top2 间隔", eval_report["average_top2_gap"])

        failed_results = [
            result for result in eval_report["results"] if not result["passed"]
        ]
        if failed_results:
            st.error("当前评测仍有失败样本。")
            for result in failed_results:
                st.markdown(f"- `{result['case_id']}`: {', '.join(result['failure_reasons'])}")
        else:
            st.success("当前评测样本已全部通过。")

        topic_breakdown = eval_report.get("topic_breakdown", {})
        if topic_breakdown:
            st.markdown("#### 主题维度")
            st.json(topic_breakdown, expanded=False)

        with st.expander("查看完整评测明细", expanded=False):
            st.json(eval_report, expanded=False)


def render_help_tab() -> None:
    st.subheader("演示提示")
    st.markdown(
        """
        推荐演示顺序：
        1. 先说明项目定位：这是一个面向 Linux / Oracle / Data Guard 的最小版运维 RAG。
        2. 先问一个操作型问题，例如“如果要开启 ARCHIVELOG 最小步骤是什么”。
        3. 再问一个概念型问题，例如“Recovery Catalog 是不是必须”。
        4. 再问一个高风险但资料不足的问题，例如“修改数据库实例名需要哪些操作”。
        5. 最后问一个越界问题，例如“前端首屏加载慢怎么优化”，展示系统不会胡答。
        6. 若时间允许，再运行一次评测，说明项目不是只看 demo 效果。
        """
    )
    st.markdown(
        """
        你在讲项目时可以重点强调：
        - 原始数据先脱敏，再进入知识库。
        - 检索层是真实 embedding + Qdrant，不是纯规则匹配。
        - 回答层既支持本地 grounded fallback，也支持 OpenAI-compatible 大模型。
        - 系统不是只会“回答”，还支持越界拒答和失败回退。
        - 有最小评测集，可以量化验证修改前后的效果。
        """
    )


def main() -> None:
    render_styles()
    init_state()
    service = get_service(st.session_state["retrieval_mode"])

    render_sidebar(service)
    render_hero()

    ask_tab, ops_tab, help_tab = st.tabs(["问答演示", "索引与评测", "演示提示"])
    with ask_tab:
        render_answer_tab(service)
    with ops_tab:
        render_ops_tab(service)
    with help_tab:
        render_help_tab()


if __name__ == "__main__":
    main()
