from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

import streamlit as st

from app.eval.loader import load_retrieval_eval_cases
from app.eval.service import RetrievalEvalService
from app.runtime import build_knowledge_base_service


SAMPLE_QUESTIONS = [
    "如果要开启 ARCHIVELOG 最小步骤是什么",
    "Recovery Catalog 是不是必须",
    "如何确认数据库是否开启归档模式",
    "Data Guard 主库需要满足哪些基础条件",
    "前端首屏加载慢怎么优化",
]

DEFAULT_DATASET = Path("data/eval/retrieval_eval_v1.jsonl")


st.set_page_config(
    page_title="运维知识库 RAG",
    layout="wide",
)


@st.cache_resource(show_spinner=False)
def get_service():
    return build_knowledge_base_service()


def render_styles() -> None:
    st.markdown(
        """
        <style>
        :root {
            --ops-bg: linear-gradient(135deg, #f4efe1 0%, #eef4ec 100%);
            --ops-card: rgba(255, 255, 255, 0.82);
            --ops-text: #182026;
            --ops-muted: #53606d;
            --ops-border: rgba(24, 32, 38, 0.09);
            --ops-accent: #215f4d;
            --ops-accent-soft: rgba(33, 95, 77, 0.09);
            --ops-warn: #8a4b08;
        }
        .stApp {
            background: var(--ops-bg);
            color: var(--ops-text);
        }
        .block-container {
            padding-top: 2rem;
            padding-bottom: 2rem;
            max-width: 1200px;
        }
        .ops-hero, .ops-card {
            background: var(--ops-card);
            border: 1px solid var(--ops-border);
            border-radius: 18px;
            box-shadow: 0 16px 40px rgba(22, 30, 36, 0.08);
            backdrop-filter: blur(10px);
        }
        .ops-hero {
            padding: 1.35rem 1.4rem;
            margin-bottom: 1rem;
        }
        .ops-card {
            padding: 1rem 1.1rem;
            margin-bottom: 0.9rem;
        }
        .ops-kicker {
            color: var(--ops-accent);
            font-size: 0.9rem;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            margin-bottom: 0.3rem;
            font-weight: 700;
        }
        .ops-title {
            font-size: 2rem;
            line-height: 1.15;
            font-weight: 800;
            margin: 0 0 0.4rem 0;
        }
        .ops-subtitle {
            color: var(--ops-muted);
            font-size: 1rem;
            line-height: 1.6;
            margin: 0;
        }
        .ops-answer {
            border-left: 5px solid var(--ops-accent);
        }
        .ops-caption {
            color: var(--ops-muted);
            font-size: 0.92rem;
        }
        .ops-warning {
            color: var(--ops-warn);
            font-weight: 600;
        }
        .ops-ref-meta {
            color: var(--ops-muted);
            font-size: 0.92rem;
            margin-top: 0.4rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_state() -> None:
    st.session_state.setdefault("question", SAMPLE_QUESTIONS[0])
    st.session_state.setdefault("ask_limit", 5)
    st.session_state.setdefault("last_answer_payload", None)
    st.session_state.setdefault("last_ingest_report", None)
    st.session_state.setdefault("last_eval_report", None)


def render_sidebar(service) -> None:
    st.sidebar.header("演示控制台")
    retrieval_service = service.retrieval_service
    store = retrieval_service.store
    has_index = store.has_collection()
    point_count = store.count_points()

    st.sidebar.metric("索引状态", "已构建" if has_index else "未构建")
    st.sidebar.metric("当前向量点数", point_count)
    st.sidebar.metric("候选池大小", retrieval_service.candidate_pool_size)

    st.sidebar.markdown("---")
    st.sidebar.caption("示例问题")
    for sample in SAMPLE_QUESTIONS:
        if st.sidebar.button(sample, key=f"sample_{sample}"):
            st.session_state["question"] = sample

    st.sidebar.markdown("---")
    st.sidebar.caption("当前默认模式")
    st.sidebar.write("- 检索: FastEmbed + Qdrant")
    st.sidebar.write("- 回答: extractive")
    st.sidebar.write("- 数据: Linux / Oracle / Data Guard")


def render_hero() -> None:
    st.markdown(
        """
        <div class="ops-hero">
            <div class="ops-kicker">Operations RAG Demo</div>
            <div class="ops-title">运维知识库 RAG 可视化演示页</div>
            <p class="ops-subtitle">
                这个页面用于直观展示检索结果、引用来源、越界拒答与评测回归，
                比直接看终端 JSON 更适合面试、答辩和项目讲解。
            </p>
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
        with st.spinner("正在检索并生成 grounded answer..."):
            response = service.answer(question=question.strip(), limit=limit)
        st.session_state["last_answer_payload"] = asdict(response)

    payload = st.session_state.get("last_answer_payload")
    if not payload:
        st.info("先输入一个问题并点击“开始提问”，这里会显示答案、引用来源和 prompt 预览。")
        return

    st.markdown('<div class="ops-card ops-answer">', unsafe_allow_html=True)
    st.markdown("### 回答")
    st.markdown(payload["answer"])
    st.markdown(
        f'<div class="ops-caption">answer_mode: <code>{payload["answer_mode"]}</code></div>',
        unsafe_allow_html=True,
    )
    if payload.get("answer_warning"):
        st.markdown(
            f'<div class="ops-warning">提示：{payload["answer_warning"]}</div>',
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("### 引用来源")
    references = payload.get("references", [])
    if not references:
        st.warning("当前没有返回引用来源，这通常意味着问题超出当前知识库范围。")
    else:
        for index, reference in enumerate(references, start=1):
            with st.expander(f"参考 {index}: {reference['title_path']}", expanded=index == 1):
                st.markdown(f"**来源文件**: `{reference['source']}`")
                st.markdown(f"**相关性得分**: `{reference['score']:.4f}`")
                st.markdown(f"**chunk_id**: `{reference['chunk_id']}`")

    with st.expander("查看 prompt 预览", expanded=False):
        st.code(payload["prompt_preview"], language="markdown")


def render_ops_tab(service) -> None:
    st.subheader("索引与评测")
    action_col, eval_col = st.columns(2)

    with action_col:
        st.markdown("#### 重建知识库索引")
        st.caption("适合演示导入链：扫描文档、切片、embedding、写入 Qdrant。")
        if st.button("重建索引", type="primary", use_container_width=True):
            with st.spinner("正在重建本地索引..."):
                report = service.rebuild_index().to_dict()
            st.session_state["last_ingest_report"] = report

    with eval_col:
        st.markdown("#### 运行最小评测")
        st.caption("运行 retrieval eval，检查召回、语义锚点与拒答是否稳定。")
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
        metrics = st.columns(5)
        metrics[0].metric("总样本", eval_report["total_cases"])
        metrics[1].metric("通过样本", eval_report["passed_cases"])
        metrics[2].metric("通过率", eval_report["overall_pass_rate"])
        metrics[3].metric("主题准确率", eval_report["top1_topic_accuracy"])
        metrics[4].metric("拒答准确率", eval_report["reject_accuracy"])

        failed_results = [
            result for result in eval_report["results"] if not result["passed"]
        ]
        if failed_results:
            st.error("当前评测仍有失败样本。")
            for result in failed_results:
                st.markdown(f"- `{result['case_id']}`: {', '.join(result['failure_reasons'])}")
        else:
            st.success("当前评测样本已全部通过。")

        with st.expander("查看完整评测明细", expanded=False):
            st.json(eval_report, expanded=False)


def render_help_tab() -> None:
    st.subheader("如何演示")
    st.markdown(
        """
        推荐顺序：

        1. 先说明项目定位：这是一个面向 Linux / Oracle / Data Guard 的最小版 RAG。
        2. 展示左侧索引状态和示例问题。
        3. 先问一个操作型问题，例如“如果要开启 ARCHIVELOG 最小步骤是什么”。
        4. 再问一个概念型问题，例如“Recovery Catalog 是不是必须”。
        5. 再问一个越界问题，例如“前端首屏加载慢怎么优化”。
        6. 最后运行评测，说明项目不是只看 demo 效果，而是有最小回归闭环。
        """
    )
    st.markdown(
        """
        你在面试里可以重点强调：

        - 数据先脱敏再入库
        - 检索链路是真实 embedding + 向量库
        - 不是只会“回答”，而是有越界拒答与失败回退
        - 有最小评测集，能量化验证改动前后效果
        """
    )


def main() -> None:
    render_styles()
    init_state()
    service = get_service()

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
