"""citeguard command line interface."""
from __future__ import annotations

import argparse

from . import audit, passes, render_json, render_text


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="citeguard", description="RAG citation grounding verifier")
    p.add_argument("--answer", required=True, help="answer text with [S1] markers")
    p.add_argument("--sources", required=True, help="JSON map of source id to snippet")
    p.add_argument("--threshold", type=float, default=0.3, help="minimum lexical support score")
    p.add_argument("--format", choices=("text", "json"), default="text")
    p.add_argument("--fail-on", choices=("none", "critical", "high", "medium", "low", "info"), default="high")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = audit(args.answer, args.sources, args.threshold)
    print(render_json(report) if args.format == "json" else render_text(report))
    if report.errors:
        return 2
    return 0 if passes(report, args.fail_on) else 1


if __name__ == "__main__":
    raise SystemExit(main())
