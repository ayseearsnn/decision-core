import csv
import json
from pathlib import Path
from typing import List

from benchmark_report import evaluate_policy_suite


def run_stress_matrix(
    num_trials: int = 50,
    steps: int = 12,
    spike_step: int = 5,
    spike_nodes: List[str] = None,
    spike_magnitudes: List[float] = None,
    output_dir: str = "artifacts",
) -> List[dict]:
    spike_nodes = spike_nodes or ["Matchmaking", "Shard_A", "Wallet"]
    spike_magnitudes = spike_magnitudes or [20.0, 35.0, 50.0]

    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    rows = []

    for node in spike_nodes:
        for mag in spike_magnitudes:
            suite = evaluate_policy_suite(
                num_trials=num_trials,
                steps=steps,
                spike_step=spike_step,
                spike_node=node,
                spike_magnitude=mag,
            )
            base = suite["baseline"]
            reactive = suite["reactive"]
            engine = suite["decision_engine"]

            rows.append({
                "spike_node": node,
                "spike_magnitude": mag,
                "trials": num_trials,
                "baseline_stability_pct": base["stability_rate_pct"],
                "engine_stability_pct": engine["stability_rate_pct"],
                "baseline_mean_loss": base["mean_loss"],
                "reactive_mean_loss": reactive["mean_loss"],
                "engine_mean_loss": engine["mean_loss"],
                "baseline_p95_loss": base["p95_worst_case_loss"],
                "engine_p95_loss": engine["p95_worst_case_loss"],
                "mean_saved_vs_baseline": engine["mean_saved_vs_baseline"],
                "loss_reduction_pct": engine["loss_reduction_pct"],
                "engine_reroute": engine["action_mix"]["reroute"],
                "engine_throttle": engine["action_mix"]["throttle"],
                "engine_shed": engine["action_mix"]["shed"],
            })

    json_file = out_path / "stress_benchmark.json"
    csv_file = out_path / "stress_benchmark.csv"

    with json_file.open("w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2)

    if rows:
        with csv_file.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    return rows


def print_stress_table(rows: List[dict]) -> None:
    print("\n=== MULTI-SCENARIO STRESS MATRIX ===")
    header = (
        f"{'Node':<12} | {'Spike':>5} | {'Base Loss':>9} | {'Engine Loss':>11} | "
        f"{'P95 Saved':>9} | {'Red %':>6} | {'Eng Stab %':>10}"
    )
    print(header)
    print("-" * len(header))

    for r in rows:
        p95_saved = round(r["baseline_p95_loss"] - r["engine_p95_loss"], 2)
        print(
            f"{r['spike_node']:<12} | {r['spike_magnitude']:>5.1f} | "
            f"{r['baseline_mean_loss']:>9.2f} | {r['engine_mean_loss']:>11.2f} | "
            f"{p95_saved:>9.2f} | {r['loss_reduction_pct']:>5.1f}% | "
            f"{r['engine_stability_pct']:>9.1f}%"
        )


if __name__ == "__main__":
    matrix = run_stress_matrix(num_trials=50)
    print_stress_table(matrix)
    print("\nExported: artifacts/stress_benchmark.json & artifacts/stress_benchmark.csv")