import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path
import random
from typing import Dict, List, Optional

from decision_engine import (
    _compute_step_loss,
    _estimate_lookahead_risk,
    _select_and_apply_action,
    _stable_name_seed,
)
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


class DecisionRuntime:
    """Installable stateful runtime that ingests live node metrics or runs ticks."""

    def __init__(
        self,
        state_dir: str = ".decision_core_state",
        topology: Optional[Dict[str, NodeSpec]] = None,
        costs: Optional[CostModel] = None,
        policy: Optional[ActionPolicy] = None,
    ) -> None:
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.state_dir / "runtime_state.json"
        self.audit_file = self.state_dir / "decision_audit.jsonl"

        self.topology = topology or default_topology()
        self.costs = costs or default_cost_model()
        self.policy = policy or default_action_policy()
        self.state = self._load_or_init_state()

    def _default_state(self) -> dict:
        return {
            "tick": 0,
            "cumulative_loss": 0.0,
            "total_interventions": 0,
            "loads": {name: spec.baseline_load for name, spec in self.topology.items()},
            "cumulative_drift": {name: 0.0 for name in self.topology},
            "last_status": "INITIALIZED",
        }

    def _load_or_init_state(self) -> dict:
        if self.state_file.exists():
            with self.state_file.open("r", encoding="utf-8") as f:
                return json.load(f)
        state = self._default_state()
        self._save_state(state)
        return state

    def _save_state(self, state: dict) -> None:
        with self.state_file.open("w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)

    def _append_audit(self, record: dict) -> None:
        with self.audit_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")

    def process_external_loads(
        self,
        incoming_loads: Dict[str, float],
        seed: int = 42,
        autonomous_enabled: bool = True,
    ) -> dict:
        """Ingests live telemetry from host system, evaluates risk, and returns actions."""
        self.state["tick"] += 1
        tick = self.state["tick"]
        loads = dict(self.state["loads"])

        for name, spec in self.topology.items():
            if name in incoming_loads:
                loads[name] = max(0.0, min(spec.capacity, float(incoming_loads[name])))

        spillover_delta = {name: 0.0 for name in self.topology}
        for src, targets in SPILLOVER_GRAPH.items():
            if loads[src] > SPILLOVER_START_LOAD:
                excess = (loads[src] - SPILLOVER_START_LOAD) * SPILLOVER_GAIN
                for dst, weight in targets.items():
                    if dst in spillover_delta:
                        spillover_delta[dst] += excess * weight

        step_drift = {}
        for name, spec in self.topology.items():
            loads[name] = min(spec.capacity, loads[name] + spillover_delta[name])
            step_drift[name] = max(0.0, loads[name] - spec.baseline_load)
            self.state["cumulative_drift"][name] = round(
                self.state["cumulative_drift"].get(name, 0.0) + step_drift[name], 2
            )

        triggered_actions: List[dict] = []
        action_cost_total = 0.0

        if autonomous_enabled:
            for name in self.topology:
                if loads[name] >= (self.policy.intervention_trigger_load - 8.0):
                    mc_rng = random.Random(seed * 10000 + tick * 97 + _stable_name_seed(name))
                    proj_risk = _estimate_lookahead_risk(
                        current_loads=loads,
                        topology=self.topology,
                        costs=self.costs,
                        policy=self.policy,
                        rng=mc_rng,
                    )
                    if loads[name] >= self.policy.intervention_trigger_load or proj_risk > 180.0:
                        rec = _select_and_apply_action(
                            node=name,
                            loads=loads,
                            topology=self.topology,
                            costs=self.costs,
                            policy=self.policy,
                            projected_risk=proj_risk,
                            step=tick,
                        )
                        if rec:
                            action_dict = asdict(rec)
                            triggered_actions.append(action_dict)
                            action_cost_total += rec.action_cost
                            self.state["total_interventions"] += 1

        step_loss, overloaded = _compute_step_loss(loads, step_drift, self.topology, self.costs)
        total_step_loss = round(step_loss + action_cost_total, 2)

        self.state["loads"] = {k: round(v, 2) for k, v in loads.items()}
        self.state["cumulative_loss"] = round(self.state["cumulative_loss"] + total_step_loss, 2)
        self.state["last_status"] = "OVERLOAD" if overloaded else "STABLE"
        self._save_state(self.state)

        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "tick": tick,
            "status": self.state["last_status"],
            "overloaded_nodes": overloaded,
            "step_loss": total_step_loss,
            "cumulative_loss": self.state["cumulative_loss"],
            "actions": triggered_actions,
            "loads": self.state["loads"],
        }
        self._append_audit(event)
        return event

    def reset(self) -> dict:
        self.state = self._default_state()
        self._save_state(self.state)
        return self.state

    def status(self) -> dict:
        drift_scores = {
            name: round(self.state["cumulative_drift"].get(name, 0.0) / max(1, self.state["tick"]), 2)
            for name in self.topology
        }
        return {
            **self.state,
            "avg_drift_scores": drift_scores,
            "audit_log_path": str(self.audit_file.resolve()),
        }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="decision-core",
        description="Installable Autonomous Decision & Simulation Runtime",
    )
    parser.add_argument(
        "--state-dir",
        default=".decision_core_state",
        help="Directory for persistent runtime state and audit logs",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    step_cmd = sub.add_parser("step", help="Ingest node loads and compute autonomous actions")
    step_cmd.add_argument("--loads", type=str, help='JSON string of node loads, e.g. \'{"Matchmaking": 84}\'')
    step_cmd.add_argument("--loads-file", type=str, help="Path to JSON file containing node loads")
    step_cmd.add_argument("--seed", type=int, default=42)
    step_cmd.add_argument("--no-action", action="store_true", help="Observe and log without applying actions")

    sub.add_parser("status", help="Show current runtime state and average drift")
    sub.add_parser("reset", help="Reset persistent state to baseline")
    return parser


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()
    runtime = DecisionRuntime(state_dir=args.state_dir)

    if args.command == "status":
        print(json.dumps(runtime.status(), indent=2))
    elif args.command == "reset":
        print(json.dumps(runtime.reset(), indent=2))
    elif args.command == "step":
        loads_payload: Dict[str, float] = {}
        if args.loads_file:
            with Path(args.loads_file).open("r", encoding="utf-8") as f:
                loads_payload = json.load(f)
        elif args.loads:
            loads_payload = json.loads(args.loads)

        result = runtime.process_external_loads(
            incoming_loads=loads_payload,
            seed=args.seed,
            autonomous_enabled=not args.no_action,
        )
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()