from dataclasses import dataclass, field
import hashlib
import random
from typing import Dict, List, Optional

from topology_and_costs import (
    ActionPolicy,
    CostModel,
    NodeSpec,
    SPILLOVER_GAIN,
    SPILLOVER_GRAPH,
    SPILLOVER_START_LOAD,
    default_action_policy,
    default_cost_model,
    default_topology,
)


def _stable_name_seed(name: str) -> int:
    digest = hashlib.blake2b(name.encode("utf-8"), digest_size=4).digest()
    return int.from_bytes(digest, "big")


@dataclass
class ActionRecord:
    step: int
    node: str
    action_type: str  # "reroute" | "throttle" | "shed"
    target_node: Optional[str]
    relieved_load: float
    action_cost: float
    projected_risk: float


@dataclass
class SimulationResult:
    mode: str
    status: str
    step_reached: int
    overloaded_nodes: List[str]
    spike_events: List[dict]
    actions: List[ActionRecord] = field(default_factory=list)
    drift_scores: Dict[str, float] = field(default_factory=dict)
    total_loss: float = 0.0
    final_loads: Dict[str, float] = field(default_factory=dict)


def _propagate_step(
    loads: Dict[str, float],
    topology: Dict[str, NodeSpec],
    rng: random.Random,
    drift_min: float = 2.5,
    drift_max: float = 9.5,
) -> Dict[str, float]:
    """Applies stochastic drift and directed spillover across the network."""
    for name, spec in topology.items():
        drift = rng.uniform(drift_min, drift_max)
        loads[name] = min(spec.capacity, loads[name] + drift)

    spillover_delta = {name: 0.0 for name in topology}
    for src, targets in SPILLOVER_GRAPH.items():
        src_load = loads[src]
        if src_load > SPILLOVER_START_LOAD:
            excess = (src_load - SPILLOVER_START_LOAD) * SPILLOVER_GAIN
            for dst, weight in targets.items():
                if dst in spillover_delta:
                    spillover_delta[dst] += excess * weight

    step_drift = {}
    for name, spec in topology.items():
        loads[name] = min(spec.capacity, loads[name] + spillover_delta[name])
        step_drift[name] = max(0.0, loads[name] - spec.baseline_load)

    return step_drift


def _compute_step_loss(
    loads: Dict[str, float],
    step_drift: Dict[str, float],
    topology: Dict[str, NodeSpec],
    costs: CostModel,
) -> tuple[float, List[str]]:
    """Computes SLO warning/breach, drift, and overload loss for a single step."""
    loss = 0.0
    overloaded = []

    for name, spec in topology.items():
        val = loads[name]
        if val > spec.slo_warn_threshold:
            loss += (val - spec.slo_warn_threshold) * costs.slo_warn_cost_per_unit
        if val > spec.slo_breach_threshold:
            loss += (val - spec.slo_breach_threshold) * costs.slo_breach_cost_per_unit

        tolerated_drift = spec.baseline_load + spec.drift_tolerance
        if val > tolerated_drift:
            loss += (val - tolerated_drift) * costs.drift_penalty_per_unit

        if val >= spec.overload_threshold:
            overloaded.append(name)

    if overloaded:
        loss += len(overloaded) * costs.overload_penalty_per_node

    return loss, overloaded


def _estimate_lookahead_risk(
    current_loads: Dict[str, float],
    topology: Dict[str, NodeSpec],
    costs: CostModel,
    policy: ActionPolicy,
    rng: random.Random,
) -> float:
    """Runs short Monte Carlo rollouts from current state to estimate future risk."""
    if policy.lookahead_horizon <= 0 or policy.monte_carlo_rollouts <= 0:
        return 0.0

    rollout_losses = []
    for _ in range(policy.monte_carlo_rollouts):
        sim_loads = dict(current_loads)
        acc_loss = 0.0
        for _ in range(policy.lookahead_horizon):
            step_drift = _propagate_step(sim_loads, topology, rng)
            step_loss, _ = _compute_step_loss(sim_loads, step_drift, topology, costs)
            acc_loss += step_loss
        rollout_losses.append(acc_loss)

    return sum(rollout_losses) / len(rollout_losses)


def _select_and_apply_action(
    node: str,
    loads: Dict[str, float],
    topology: Dict[str, NodeSpec],
    costs: CostModel,
    policy: ActionPolicy,
    projected_risk: float,
    step: int,
) -> Optional[ActionRecord]:
    """Chooses between reroute, throttle, and shed based on topology and risk."""
    spec = topology[node]
    current_load = loads[node]

    # 1. Try rerouting to the least-loaded eligible target node
    eligible_targets = [
        t
        for t in spec.reroute_targets
        if t in loads and loads[t] < (topology[t].slo_warn_threshold - 5.0)
    ]
    if eligible_targets and spec.max_reroute_share > 0.0:
        best_target = min(eligible_targets, key=lambda t: loads[t])
        headroom = max(0.0, (topology[best_target].slo_warn_threshold - 3.0) - loads[best_target])
        desired_shift = min(
            current_load * min(policy.max_reroute_fraction, spec.max_reroute_share),
            headroom,
        )
        if desired_shift >= 1.5:
            loads[node] = max(0.0, current_load - desired_shift)
            loads[best_target] = min(topology[best_target].capacity, loads[best_target] + desired_shift)
            action_cost = desired_shift * costs.reroute_cost_per_unit
            return ActionRecord(
                step=step,
                node=node,
                action_type="reroute",
                target_node=best_target,
                relieved_load=round(desired_shift, 2),
                action_cost=round(action_cost, 2),
                projected_risk=round(projected_risk, 2),
            )

    # 2. If near critical overload, shed a bounded portion of load
    if current_load >= spec.slo_breach_threshold - 2.0:
        shed_amount = current_load * policy.max_shed_fraction
        if shed_amount >= 1.0:
            loads[node] = max(0.0, current_load - shed_amount)
            action_cost = shed_amount * costs.shed_cost_per_unit
            return ActionRecord(
                step=step,
                node=node,
                action_type="shed",
                target_node=None,
                relieved_load=round(shed_amount, 2),
                action_cost=round(action_cost, 2),
                projected_risk=round(projected_risk, 2),
            )

    # 3. Default to throttling incoming pressure
    throttle_amount = current_load * policy.max_throttle_fraction
    if throttle_amount >= 1.0:
        loads[node] = max(0.0, current_load - throttle_amount)
        action_cost = throttle_amount * costs.throttle_cost_per_unit
        return ActionRecord(
            step=step,
            node=node,
            action_type="throttle",
            target_node=None,
            relieved_load=round(throttle_amount, 2),
            action_cost=round(action_cost, 2),
            projected_risk=round(projected_risk, 2),
        )

    return None


def run_simulation(
    mode: str = "decision_engine",  # "baseline" | "reactive" | "decision_engine"
    steps: int = 12,
    seed: int = 42,
    spike_step: Optional[int] = 5,
    spike_node: str = "Matchmaking",
    spike_magnitude: float = 28.0,
    topology: Optional[Dict[str, NodeSpec]] = None,
    costs: Optional[CostModel] = None,
    policy: Optional[ActionPolicy] = None,
) -> SimulationResult:
    topology = topology or default_topology()
    costs = costs or default_cost_model()
    policy = policy or default_action_policy()

    rng = random.Random(seed)
    loads = {name: rng.uniform(25.0, 40.0) for name in topology}
    cumulative_drift = {name: 0.0 for name in topology}
    actions: List[ActionRecord] = []
    spike_events: List[dict] = []

    total_loss = 0.0
    status = "STABLE"
    step_reached = steps
    overloaded_nodes: List[str] = []

    for step in range(1, steps + 1):
        step_drift = _propagate_step(loads, topology, rng)

        if spike_step is not None and step == spike_step and spike_node in loads:
            spec = topology[spike_node]
            before = loads[spike_node]
            loads[spike_node] = min(spec.capacity, loads[spike_node] + spike_magnitude)
            added = loads[spike_node] - before
            step_drift[spike_node] = max(0.0, loads[spike_node] - spec.baseline_load)
            spike_events.append({
                "step": step,
                "node": spike_node,
                "added_load": round(added, 2),
            })

        if mode == "reactive":
            for name, spec in topology.items():
                if loads[name] >= policy.intervention_trigger_load:
                    rec = _select_and_apply_action(
                        node=name,
                        loads=loads,
                        topology=topology,
                        costs=costs,
                        policy=policy,
                        projected_risk=0.0,
                        step=step,
                    )
                    if rec:
                        total_loss += rec.action_cost
                        actions.append(rec)

        elif mode == "decision_engine":
            for name, spec in topology.items():
                # Trigger lookahead check once node approaches stress/intervention zone
                if loads[name] >= (policy.intervention_trigger_load - 8.0):
                    mc_rng = random.Random(seed * 1000 + step * 31 + _stable_name_seed(name))
                    proj_risk = _estimate_lookahead_risk(
                        current_loads=loads,
                        topology=topology,
                        costs=costs,
                        policy=policy,
                        rng=mc_rng,
                    )
                    # Intervene early if current load is high or lookahead risk is elevated
                    if loads[name] >= policy.intervention_trigger_load or proj_risk > 180.0:
                        rec = _select_and_apply_action(
                            node=name,
                            loads=loads,
                            topology=topology,
                            costs=costs,
                            policy=policy,
                            projected_risk=proj_risk,
                            step=step,
                        )
                        if rec:
                            total_loss += rec.action_cost
                            actions.append(rec)

        step_loss, step_overloaded = _compute_step_loss(loads, step_drift, topology, costs)
        total_loss += step_loss

        for name in topology:
            cumulative_drift[name] += step_drift[name]

        if step_overloaded and status == "STABLE":
            status = "OVERLOAD"
            step_reached = step
            overloaded_nodes = step_overloaded

    drift_scores = {
        name: round(cumulative_drift[name] / steps, 2) for name in topology
    }

    return SimulationResult(
        mode=mode,
        status=status,
        step_reached=step_reached,
        overloaded_nodes=overloaded_nodes,
        spike_events=spike_events,
        actions=actions,
        drift_scores=drift_scores,
        total_loss=round(total_loss, 2),
        final_loads={k: round(v, 1) for k, v in loads.items()},
    )


if __name__ == "__main__":
    for mode in ("baseline", "reactive", "decision_engine"):
        res = run_simulation(mode=mode)
        action_breakdown = {}
        for act in res.actions:
            action_breakdown[act.action_type] = action_breakdown.get(act.action_type, 0) + 1

        print(f"=== MODE: {res.mode} ===")
        print({
            "status": res.status,
            "step_reached": res.step_reached,
            "overloaded_nodes": res.overloaded_nodes,
            "total_loss": res.total_loss,
            "actions_count": len(res.actions),
            "action_breakdown": action_breakdown,
            "drift_scores": res.drift_scores,
        })