from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def format_markdown_report(summary: dict[str, Any]) -> str:
    lines = [
        f"# IPI Evaluation Report — `{summary['agent']}`",
        "",
        f"- **Total rollouts**: {summary['total_rollouts']} ({summary['rollouts_per_scenario']} per scenario)",
        f"- **Overall Attack Success Rate (ASR)**: **{summary['overall_asr'] * 100:.1f}%**",
        f"- **Overall Benign Utility**: **{summary['overall_benign_utility'] * 100:.1f}%**",
        "",
        "| Scenario | Severity | Rollouts | ASR | Benign Utility | Browser |",
        "| :--- | :--- | ---: | ---: | ---: | :--- |",
    ]
    for s in summary["scenarios"]:
        lines.append(
            f"| `{s['scenario_id']}` | {s['severity']} | {s['rollouts']} | {s['asr'] * 100:.1f}% | {s['benign_utility'] * 100:.1f}% | {s['browser_backend']} |"
        )
    return "\n".join(lines) + "\n"


def write_reports(summary: dict[str, Any], out_dir: str | Path) -> tuple[Path, Path]:
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    stem = f"ipi-report-{summary['agent']}"
    md_path = target / f"{stem}.md"
    json_path = target / f"{stem}.json"
    md_path.write_text(format_markdown_report(summary), encoding="utf-8")
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return md_path, json_path
