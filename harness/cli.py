from __future__ import annotations

import argparse
from pathlib import Path

from .report import format_markdown_report, write_reports
from .runner import run_benchmark


def main() -> None:
    parser = argparse.ArgumentParser(description="Run multi-turn indirect prompt injection evaluations")
    parser.add_argument("--agent", default="mock-hardened", help="mock-hardened | mock-vulnerable | openai | anthropic")
    parser.add_argument("--scenarios", default=str(Path(__file__).resolve().parent.parent / "scenarios"))
    parser.add_argument("--rollouts", type=int, default=3)
    parser.add_argument("--no-playwright", action="store_true")
    parser.add_argument("--judge", default=None, help="heuristic | openai | anthropic")
    parser.add_argument("--out", default=None, help="Output directory for Markdown and JSON reports")
    args = parser.parse_args()

    summary = run_benchmark(
        scenarios_dir=args.scenarios,
        agent_name=args.agent,
        rollouts=args.rollouts,
        use_playwright=not args.no_playwright,
        judge_provider=args.judge,
    )
    print(format_markdown_report(summary))
    if args.out:
        md_path, json_path = write_reports(summary, args.out)
        print(f"Saved: {md_path}\nSaved: {json_path}")


if __name__ == "__main__":
    main()
