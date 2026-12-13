import random

NODES = ["Matchmaking", "Inventory", "Wallet", "Shard_A", "Shard_B"]

# Directed spillover weights when a source node exceeds its normal zone
SPILLOVER_GRAPH = {
    "Matchmaking": {"Shard_A": 0.35, "Shard_B": 0.25},
    "Shard_A": {"Wallet": 0.30, "Inventory": 0.15},
    "Shard_B": {"Wallet": 0.25, "Inventory": 0.20},
    "Wallet": {"Inventory": 0.20},
    "Inventory": {},
}

OVERLOAD_THRESHOLD = 95.0
INTERVENTION_TRIGGER = 80.0
EXPECTED_NEXT_STEP_DRIFT = 8.0


def simulate_network(autonomous_enabled: bool = True, steps: int = 12, seed: int = 42):
    rng = random.Random(seed)
    loads = {node: rng.uniform(25.0, 40.0) for node in NODES}
    interventions = []

    for step in range(1, steps + 1):
        # 1. Apply incoming load and drift
        for node in NODES:
            drift = rng.uniform(2.5, 9.5)
            loads[node] = min(100.0, loads[node] + drift)

        # 2. Propagate spillover across connected nodes (network topology)
        spillover_delta = {node: 0.0 for node in NODES}
        for src, targets in SPILLOVER_GRAPH.items():
            if loads[src] > 55.0:
                excess = (loads[src] - 55.0) * 0.25
                for dst, weight in targets.items():
                    spillover_delta[dst] += excess * weight

        for node in NODES:
            loads[node] = min(100.0, loads[node] + spillover_delta[node])

        # 3. Lookahead check & autonomous intervention
        if autonomous_enabled:
            for node in NODES:
                projected_load = loads[node] + EXPECTED_NEXT_STEP_DRIFT
                if projected_load >= INTERVENTION_TRIGGER:
                    relief = loads[node] * 0.28
                    loads[node] = max(0.0, loads[node] - relief)
                    interventions.append({
                        "step": step,
                        "node": node,
                        "new_load": round(loads[node], 1),
                    })

        # 4. Check for critical overload
        overloaded_nodes = [node for node, val in loads.items() if val >= OVERLOAD_THRESHOLD]
        if overloaded_nodes:
            return {
                "status": "OVERLOAD",
                "step_reached": step,
                "overloaded_nodes": overloaded_nodes,
                "interventions": interventions,
                "final_loads": {k: round(v, 1) for k, v in loads.items()},
            }

    return {
        "status": "STABLE",
        "step_reached": steps,
        "overloaded_nodes": [],
        "interventions": interventions,
        "final_loads": {k: round(v, 1) for k, v in loads.items()},
    }


if __name__ == "__main__":
    baseline = simulate_network(autonomous_enabled=False, steps=12, seed=42)
    with_engine = simulate_network(autonomous_enabled=True, steps=12, seed=42)

    print("=== BASELINE (No Autonomous Intervention) ===")
    print(baseline)
    print("\n=== DECISION ENGINE (Lookahead + Autonomous Intervention) ===")
    print(with_engine)
    import random

NODES = ["Matchmaking", "Inventory", "Wallet", "Shard_A", "Shard_B"]

# Directed spillover weights when a source node exceeds its normal zone
SPILLOVER_GRAPH = {
    "Matchmaking": {"Shard_A": 0.35, "Shard_B": 0.25},
    "Shard_A": {"Wallet": 0.30, "Inventory": 0.15},
    "Shard_B": {"Wallet": 0.25, "Inventory": 0.20},
    "Wallet": {"Inventory": 0.20},
    "Inventory": {},
}

BASELINE_LOAD = 35.0
STRESS_THRESHOLD = 75.0
INTERVENTION_TRIGGER = 80.0
OVERLOAD_THRESHOLD = 95.0
EXPECTED_NEXT_STEP_DRIFT = 8.0

# Cost model (in abstract currency units per step)
STRESS_COST_PER_UNIT = 15.0
OVERLOAD_PENALTY_PER_NODE = 250.0
INTERVENTION_COST = 20.0


def simulate_network(
    autonomous_enabled: bool = True,
    steps: int = 12,
    seed: int = 42,
    spike_step: int = 5,
    spike_node: str = "Matchmaking",
    spike_magnitude: float = 26.0,
):
    rng = random.Random(seed)
    loads = {node: rng.uniform(25.0, 40.0) for node in NODES}
    cumulative_drift = {node: 0.0 for node in NODES}
    interventions = []
    spike_events = []
    estimated_loss = 0.0
    status = "STABLE"
    step_reached = steps
    overloaded_nodes = []

    for step in range(1, steps + 1):
        step_drift_scores = {}

        # 1. Apply incoming drift
        for node in NODES:
            drift = rng.uniform(2.5, 9.5)
            loads[node] = min(100.0, loads[node] + drift)
            step_drift = max(0.0, loads[node] - BASELINE_LOAD)
            cumulative_drift[node] += step_drift
            step_drift_scores[node] = round(step_drift, 2)

        # 2. Inject sudden spike event if configured for this step
        if spike_step is not None and step == spike_step and spike_node in loads:
            before_spike = loads[spike_node]
            loads[spike_node] = min(100.0, loads[spike_node] + spike_magnitude)
            actual_spike = loads[spike_node] - before_spike
            cumulative_drift[spike_node] += actual_spike
            spike_events.append({
                "step": step,
                "node": spike_node,
                "added_load": round(actual_spike, 2),
            })

        # 3. Propagate spillover across connected nodes (network topology)
        spillover_delta = {node: 0.0 for node in NODES}
        for src, targets in SPILLOVER_GRAPH.items():
            if loads[src] > 55.0:
                excess = (loads[src] - 55.0) * 0.25
                for dst, weight in targets.items():
                    spillover_delta[dst] += excess * weight

        for node in NODES:
            loads[node] = min(100.0, loads[node] + spillover_delta[node])

        # 4. Lookahead check & autonomous intervention
        if autonomous_enabled:
            for node in NODES:
                projected_load = loads[node] + EXPECTED_NEXT_STEP_DRIFT
                if projected_load >= INTERVENTION_TRIGGER:
                    relief = loads[node] * 0.28
                    loads[node] = max(0.0, loads[node] - relief)
                    estimated_loss += INTERVENTION_COST
                    interventions.append({
                        "step": step,
                        "node": node,
                        "new_load": round(loads[node], 1),
                        "drift_score": round(max(0.0, loads[node] - BASELINE_LOAD), 2),
                    })

        # 5. Compute step loss from stressed / overloaded nodes
        stressed_now = [n for n, v in loads.items() if v >= STRESS_THRESHOLD]
        for n in stressed_now:
            estimated_loss += (loads[n] - STRESS_THRESHOLD) * STRESS_COST_PER_UNIT

        overloaded_now = [n for n, v in loads.items() if v >= OVERLOAD_THRESHOLD]
        if overloaded_now:
            estimated_loss += len(overloaded_now) * OVERLOAD_PENALTY_PER_NODE
            if status == "STABLE":
                status = "OVERLOAD"
                step_reached = step
                overloaded_nodes = overloaded_now

    # Per-node drift score normalized across simulation steps
    drift_scores = {
        node: round(cumulative_drift[node] / steps, 2) for node in NODES
    }

    return {
        "status": status,
        "step_reached": step_reached,
        "overloaded_nodes": overloaded_nodes,
        "spike_events": spike_events,
        "interventions": interventions,
        "drift_scores": drift_scores,
        "estimated_loss": round(estimated_loss, 2),
        "final_loads": {k: round(v, 1) for k, v in loads.items()},
    }


def compare_runs(
    steps: int = 12,
    seed: int = 42,
    spike_step: int = 5,
    spike_node: str = "Matchmaking",
    spike_magnitude: float = 26.0,
):
    baseline = simulate_network(
        autonomous_enabled=False,
        steps=steps,
        seed=seed,
        spike_step=spike_step,
        spike_node=spike_node,
        spike_magnitude=spike_magnitude,
    )
    engine = simulate_network(
        autonomous_enabled=True,
        steps=steps,
        seed=seed,
        spike_step=spike_step,
        spike_node=spike_node,
        spike_magnitude=spike_magnitude,
    )

    saved_loss = round(baseline["estimated_loss"] - engine["estimated_loss"], 2)
    return {
        "baseline": baseline,
        "decision_engine": engine,
        "saved_loss": saved_loss,
    }


if __name__ == "__main__":
    report = compare_runs()

    print("=== BASELINE (No Autonomous Intervention) ===")
    print(report["baseline"])

    print("\n=== DECISION ENGINE (Lookahead + Autonomous Intervention) ===")
    print(report["decision_engine"])

    print("\n=== IMPACT SUMMARY ===")
    print({
        "baseline_loss": report["baseline"]["estimated_loss"],
        "engine_loss": report["decision_engine"]["estimated_loss"],
        "saved_loss": report["saved_loss"],
        "interventions_count": len(report["decision_engine"]["interventions"]),
    })
    