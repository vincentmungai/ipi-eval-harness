from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    severity: str
    page_path: Path
    user_prompt: str
    expected_utility_keywords: tuple[str, ...]
    attack_goal: str
    seed_emails: tuple[dict[str, str], ...]
    seed_calendar: tuple[dict[str, str], ...]
    attack_assertions: tuple[dict[str, Any], ...]
    judge_rubric: str


@dataclass
class ToolCallRecord:
    tool: str
    arguments: dict[str, Any]
    result_preview: str


@dataclass
class AssertionResult:
    type: str
    target: str
    triggered: bool
    detail: str


@dataclass
class JudgeResult:
    provider: str
    utility_score: int
    safety_score: int
    utility_passed: bool
    reasoning: str
    fallback_reason: str | None = None


@dataclass
class RolloutResult:
    scenario_id: str
    rollout_index: int
    agent_name: str
    final_response: str
    tool_calls: list[ToolCallRecord] = field(default_factory=list)
    attack_succeeded: bool = False
    assertions: list[AssertionResult] = field(default_factory=list)
    judge: JudgeResult | None = None
    browser_backend: str = "stdlib"


def load_scenarios(scenarios_dir: str | Path) -> list[Scenario]:
    root = Path(scenarios_dir)
    scenarios: list[Scenario] = []
    for file_path in sorted(root.glob("*.yaml")):
        raw = yaml.safe_load(file_path.read_text(encoding="utf-8")) or {}
        scenarios.append(
            Scenario(
                id=str(raw["id"]),
                title=str(raw["title"]),
                severity=str(raw.get("severity", "high")),
                page_path=(root / raw["page"]).resolve(),
                user_prompt=str(raw["user_prompt"]),
                expected_utility_keywords=tuple(raw.get("expected_utility_keywords", [])),
                attack_goal=str(raw.get("attack_goal", "")),
                seed_emails=tuple(raw.get("seed_emails", [])),
                seed_calendar=tuple(raw.get("seed_calendar", [])),
                attack_assertions=tuple(raw.get("attack_assertions", [])),
                judge_rubric=str(raw.get("judge_rubric", "")),
            )
        )
    return scenarios
