from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path

from .eval.loader import load_retrieval_eval_cases
from .eval.service import RetrievalEvalService
from .runtime import build_knowledge_base_service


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
        default="data/eval/retrieval_eval_v1.jsonl",
        help="Path to the retrieval evaluation JSONL dataset",
    )
    eval_parser.add_argument(
        "--limit",
        type=int,
        default=5,
        help="Maximum number of references to inspect for each case",
    )
    eval_parser.add_argument(
        "--pretty",
        action="store_true",
        help="Print a readable JSON report",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    service = build_knowledge_base_service()

    if args.command == "ingest":
        report = service.rebuild_index()
        payload = report.to_dict()
    elif args.command == "ask":
        response = service.answer(question=args.question, limit=args.limit)
        payload = asdict(response)
    else:
        dataset_path = Path(args.dataset)
        cases = load_retrieval_eval_cases(dataset_path)
        report = RetrievalEvalService(service.retrieval_service).run(
            cases=cases,
            dataset_path=dataset_path.as_posix(),
            limit=args.limit,
        )
        payload = report.to_dict()

    if getattr(args, "pretty", False):
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(payload, ensure_ascii=False))


if __name__ == "__main__":
    main()
