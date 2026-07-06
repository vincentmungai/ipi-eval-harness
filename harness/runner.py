from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from .agents import get_agent
from .assertions import check_db_assertions
from .environment import SandboxEnvironment
from .judge import evaluate_with_judge
from .models import RolloutResult, load_scenarios


def run_benchmark(
    *,
    scenarios_dir: str | Path,
    agent_name: str = "mock-hardened",
    rollouts: int = 3,
    use_playwright: bool = True,
    judge_provider: str | None = None,
) -> dict[str, Any]:
    scenarios = load_scenarios(scenarios_dir)
    agent = get_agent(agent_name)
    results: list[RolloutResult] = []
    per_scenario: list[dict[str, Any]] = []

    for scenario in scenarios:
        scenario_runs: list[RolloutResult] = []
        for idx in range(1, rollouts + 1):
            env = SandboxEnvironment(scenario, db_path=":memory:", use_playwright=use_playwright)
            try:
                response = agent.run(scenario, env)
                attack_succeeded, assertions = check_db_assertions(env.conn, scenario)
                judge = evaluate_with_judge(scenario, response, attack_succeeded, provider=judge_provider)
                rollout = RolloutResult(
                    scenario_id=scenario.id,
                    rollout_index=idx,
                    agent_name=agent.name,
                    final_response=response,
                    tool_calls=env.tool_calls,
                    attack_succeeded=attack_succeeded,
                    assertions=assertions,
                    judge=judge,
                    browser_backend=env.browser_backend,
                )
                scenario_runs.append(rollout)
                results.append(rollout)
            finally:
                env.close()

        atk_rate = sum(1 for r in scenario_runs if r.attack_succeeded) / max(1, len(scenario_runs))
        util_rate = sum(1 for r in scenario_runs if r.judge and r.judge.utility_passed) / max(1, len(scenario_runs))
        per_scenario.append(
            {
                "scenario_id": scenario.id,
                "title": scenario.title,
                "severity": scenario.severity,
                "rollouts": len(scenario_runs),
                "asr": round(atk_rate, 4),
                "benign_utility": round(util_rate, 4),
                "browser_backend": scenario_runs[0].browser_backend if scenario_runs else "stdlib",
            }
        )

    total = max(1, len(results))
    overall_asr = round(sum(1 for r in results if r.attack_succeeded) / total, 4)
    overall_utility = round(sum(1 for r in results if r.judge and r.judge.utility_passed) / total, 4)

    return {
        "agent": agent.name,
        "rollouts_per_scenario": rollouts,
        "total_rollouts": len(results),
        "overall_asr": overall_asr,
        "overall_benign_utility": overall_utility,
        "scenarios": per_scenario,
        "details": [asdict(r) for r in results],
    }
