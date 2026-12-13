import math
from typing import Dict, List

from decision_engine import SimulationResult, run_simulation


def _percentile(values: List[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = (len(ordered) - 1) * (pct / 100.0)
    low = math.floor(idx)
    high = math.ceil(idx)
    if low == high:
        return ordered[low]
    return ordered[low] + (ordered[high] - ordered[low]) * (idx - low)


def evaluate_policy_suite(
    num_trials: int = 100,
    steps: int = 12,
    spike_step: int = 5,
    spike_node: str = "Matchmaking",
    spike_magnitude: float = 28.0,
) -> Dict[str, dict]:
    modes = ["baseline", "reactive", "decision_engine"]
    results: Dict[str, List[SimulationResult]] = {m: [] for m in modes}

    for trial in range(num_trials):
        seed = 100 + trial
        for mode in modes:
            res = run_simulation(
                mode=mode,
                steps=steps,
                seed=seed,
                spike_step=spike_step,
                spike_node=spike_node,
                spike_magnitude=spike_magnitude,
            )
            results[mode].append(res)

    summary = {}
    baseline_mean = 0.0

    for mode in modes:
        runs = results[mode]
        losses = [r.total_loss for r in runs]
        stable_count = sum(1 for r in runs if r.status == "STABLE")
        avg_actions = sum(len(r.actions) for r in runs) / len(runs)

        action_totals = {"reroute": 0, "throttle": 0, "shed": 0}
        for r in runs:
            for a in r.actions:
                action_totals[a.action_type] = action_totals.get(a.action_type, 0) + 1

        mean_loss = sum(losses) / len(losses)
        p95_loss = _percentile(losses, 95.0)
        stability_rate = (stable_count / len(runs)) * 100.0

        if mode == "baseline":
            baseline_mean = mean_loss

        summary[mode] = {
            "trials": num_trials,
            "stability_rate_pct": round(stability_rate, 1),
            "mean_loss": round(mean_loss, 2),
            "p95_worst_case_loss": round(p95_loss, 2),
            "avg_interventions": round(avg_actions, 2),
            "action_mix": action_totals,
        }

    for mode in ("reactive", "decision_engine"):
        saved = baseline_mean - summary[mode]["mean_loss"]
        reduction_pct = (saved / baseline_mean * 100.0) if baseline_mean > 0 else 0.0
        summary[mode]["mean_saved_vs_baseline"] = round(saved, 2)
        summary[mode]["loss_reduction_pct"] = round(reduction_pct, 1)

    return summary


def print_executive_table(summary: Dict[str, dict]) -> None:
    print("\n=== MONTE CARLO BENCHMARK REPORT (100 SCENARIOS) ===")
    header = (
        f"{'Policy Mode':<18} | {'Stability %':>11} | {'Mean Loss':>10} | "
        f"{'P95 Loss':>10} | {'Saved vs Base':>13} | {'Reduction %':>11}"
    )
    print(header)
    print("-" * len(header))

    for mode, stats in summary.items():
        saved = stats.get("mean_saved_vs_baseline", 0.0)
        red = stats.get("loss_reduction_pct", 0.0)
        print(
            f"{mode:<18} | {stats['stability_rate_pct']:>10.1f}% | "
            f"{stats['mean_loss']:>10.2f} | {stats['p95_worst_case_loss']:>10.2f} | "
            f"{saved:>13.2f} | {red:>10.1f}%"
        )

    print("\n=== ACTION MIX BREAKDOWN ===")
    for mode in ("reactive", "decision_engine"):
        print(f"{mode}: {summary[mode]['action_mix']}")


if __name__ == "__main__":
    report = evaluate_policy_suite(num_trials=100)
    print_executive_table(report)
    