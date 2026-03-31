from __future__ import annotations

import argparse
import json
from dataclasses import asdict, replace
from pathlib import Path

from .config import RetrievalConfig
from .eval.loader import load_retrieval_eval_cases
from .eval.service import RetrievalEvalService
from .runtime import build_knowledge_base_service


DEFAULT_DATASET = "data/eval/retrieval_eval_v2.jsonl"
RETRIEVAL_MODES = ("dense", "hybrid")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Minimal operations RAG skeleton CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest_parser = subparsers.add_parser("ingest", help="Build the local knowledge index")
    ingest_parser.add_argument(
        "--pretty",
        action="store_true",
        help="Print a readable JSON report",
    )

    ask_parser = subparsers.add_parser("ask", help="Search the local knowledge index")
    ask_parser.add_argument("question", help="Natural language question")
    ask_parser.add_argument(
        "--limit",
        type=int,
        default=5,
        help="Maximum number of references to return",
    )
    ask_parser.add_argument(
        "--retrieval-mode",
        choices=RETRIEVAL_MODES,
        default=None,
        help="Override the configured retrieval mode for this run",
    )
    ask_parser.add_argument(
        "--pretty",
        action="store_true",
        help="Print a readable JSON response",
    )

    eval_parser = subparsers.add_parser(
        "eval-retrieval",
        help="Run retrieval evaluation against a labeled JSONL dataset",
    )
    eval_parser.add_argument(
        "--dataset",
        default=DEFAULT_DATASET,
        help="Path to the retrieval evaluation JSONL dataset",
    )
    eval_parser.add_argument(
        "--limit",
        type=int,
        default=5,
        help="Maximum number of references to inspect for each case",
    )
    eval_parser.add_argument(
        "--retrieval-mode",
        choices=RETRIEVAL_MODES,
        default=None,
        help="Override the configured retrieval mode for this run",
    )
    eval_parser.add_argument(
        "--pretty",
        action="store_true",
        help="Print a readable JSON report",
    )

    compare_parser = subparsers.add_parser(
        "compare-retrieval",
        help="Compare dense and hybrid retrieval modes on the same eval dataset",
    )
    compare_parser.add_argument(
        "--dataset",
        default=DEFAULT_DATASET,
        help="Path to the retrieval evaluation JSONL dataset",
    )
    compare_parser.add_argument(
        "--limit",
        type=int,
        default=5,
        help="Maximum number of references to inspect for each case",
    )
    compare_parser.add_argument(
        "--pretty",
        action="store_true",
        help="Print a readable JSON report",
    )

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "ingest":
        service = build_knowledge_base_service()
        try:
            report = service.rebuild_index()
            payload = report.to_dict()
        finally:
            _close_service(service)
    elif args.command == "ask":
        service = _build_service_for_mode(args.retrieval_mode)
        try:
            response = service.answer(question=args.question, limit=args.limit)
            payload = asdict(response)
        finally:
            _close_service(service)
    elif args.command == "eval-retrieval":
        payload = _run_eval(dataset=args.dataset, limit=args.limit, retrieval_mode=args.retrieval_mode)
    else:
        payload = _compare_retrieval_modes(dataset=args.dataset, limit=args.limit)

    if getattr(args, "pretty", False):
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(payload, ensure_ascii=False))


def _run_eval(dataset: str, limit: int, retrieval_mode: str | None) -> dict:
    dataset_path = Path(dataset)
    cases = load_retrieval_eval_cases(dataset_path)
    service = _build_service_for_mode(retrieval_mode)
    try:
        report = RetrievalEvalService(service.retrieval_service).run(
            cases=cases,
            dataset_path=dataset_path.as_posix(),
            limit=limit,
        )
        return report.to_dict()
    finally:
        _close_service(service)


def _compare_retrieval_modes(dataset: str, limit: int) -> dict:
    dataset_path = Path(dataset)
    cases = load_retrieval_eval_cases(dataset_path)

    reports: dict[str, dict] = {}
    raw_results: dict[str, dict] = {}
    for mode in RETRIEVAL_MODES:
        service = _build_service_for_mode(mode)
        report = RetrievalEvalService(service.retrieval_service).run(
            cases=cases,
            dataset_path=dataset_path.as_posix(),
            limit=limit,
        )
        report_dict = report.to_dict()
        reports[mode] = report_dict
        raw_results[mode] = {
            result["case_id"]: result for result in report_dict["results"]
        }
        _close_store(service)

    changed_cases = []
    for case in cases:
        dense_result = raw_results["dense"][case.case_id]
        hybrid_result = raw_results["hybrid"][case.case_id]
        if dense_result["passed"] == hybrid_result["passed"]:
            continue
        changed_cases.append(
            {
                "case_id": case.case_id,
                "question": case.question,
                "dense_passed": dense_result["passed"],
                "hybrid_passed": hybrid_result["passed"],
                "dense_failure_reasons": dense_result["failure_reasons"],
                "hybrid_failure_reasons": hybrid_result["failure_reasons"],
            }
        )

    dense_overall = reports["dense"]["overall_pass_rate"]
    hybrid_overall = reports["hybrid"]["overall_pass_rate"]
    dense_topic = reports["dense"]["top1_topic_accuracy"]
    hybrid_topic = reports["hybrid"]["top1_topic_accuracy"]

    return {
        "dataset_path": dataset_path.as_posix(),
        "limit": limit,
        "modes": reports,
        "summary": {
            "winner_by_overall_pass_rate": _pick_better_mode(
                "dense", dense_overall, "hybrid", hybrid_overall
            ),
            "winner_by_top1_topic_accuracy": _pick_better_mode(
                "dense", dense_topic, "hybrid", hybrid_topic
            ),
            "overall_pass_rate_delta": _safe_delta(hybrid_overall, dense_overall),
            "top1_topic_accuracy_delta": _safe_delta(hybrid_topic, dense_topic),
            "changed_cases": changed_cases,
        },
    }


def _build_service_for_mode(retrieval_mode: str | None):
    retrieval_config = RetrievalConfig()
    if retrieval_mode is not None:
        retrieval_config = replace(retrieval_config, retrieval_mode=retrieval_mode)
    return build_knowledge_base_service(retrieval_config=retrieval_config)


def _close_store(service) -> None:
    store = service.retrieval_service.store
    if hasattr(store, "close"):
        store.close()


def _close_service(service) -> None:
    if hasattr(service, "close"):
        service.close()
        return
    _close_store(service)


def _pick_better_mode(
    left_name: str,
    left_value: float | None,
    right_name: str,
    right_value: float | None,
) -> str:
    if left_value is None and right_value is None:
        return "tie"
    if left_value is None:
        return right_name
    if right_value is None:
        return left_name
    if left_value == right_value:
        return "tie"
    return left_name if left_value > right_value else right_name


def _safe_delta(left_value: float | None, right_value: float | None) -> float | None:
    if left_value is None or right_value is None:
        return None
    return round(left_value - right_value, 4)


if __name__ == "__main__":
    main()
