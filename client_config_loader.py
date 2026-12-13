from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from client_config_template import (
    ActionCostConfig,
    ClientSystemConfig,
    NodeSpec,
    SpilloverEdge,
    build_default_client_config,
)


def config_from_dict(data: dict[str, Any]) -> ClientSystemConfig:
    """Reconstruct a ClientSystemConfig from a dictionary or parsed JSON payload."""
    raw_nodes = data.get("nodes", {})
    nodes: dict[str, NodeSpec] = {}
    for name, spec in raw_nodes.items():
        nodes[name] = NodeSpec(
            name=name,
            capacity=float(spec.get("capacity", 100.0)),
            baseline_load=float(spec.get("baseline_load", 50.0)),
            initial_load=float(spec.get("initial_load", spec.get("baseline_load", 50.0))),
            reroute_targets=list(spec.get("reroute_targets", [])),
            slo_penalty_weight=float(spec.get("slo_penalty_weight", 1.0)),
            overload_penalty_weight=float(spec.get("overload_penalty_weight", 2.0)),
            drift_weight=float(spec.get("drift_weight", 0.5)),
        )

    spillover_edges = [
        SpilloverEdge(
            source=edge["source"],
            target=edge["target"],
            weight=float(edge["weight"]),
        )
        for edge in data.get("spillover_edges", [])
    ]

    raw_costs = data.get("action_costs", {})
    action_costs = ActionCostConfig(
        reroute_cost_per_unit=float(raw_costs.get("reroute_cost_per_unit", 2.5)),
        throttle_cost_per_unit=float(raw_costs.get("throttle_cost_per_unit", 6.0)),
        shed_cost_per_unit=float(raw_costs.get("shed_cost_per_unit", 15.0)),
        max_reroute_fraction=float(raw_costs.get("max_reroute_fraction", 0.35)),
        max_throttle_fraction=float(raw_costs.get("max_throttle_fraction", 0.25)),
        max_shed_fraction=float(raw_costs.get("max_shed_fraction", 0.20)),
        lookahead_horizon=int(raw_costs.get("lookahead_horizon", 3)),
        rollout_count=int(raw_costs.get("rollout_count", 32)),
    )

    return ClientSystemConfig(
        client_name=str(data.get("client_name", "CustomClient")),
        environment=str(data.get("environment", "shadow-calibration")),
        nodes=nodes,
        spillover_edges=spillover_edges,
        action_costs=action_costs,
        metadata=dict(data.get("metadata", {})),
    )


def load_client_config_from_json(json_path: str | Path) -> ClientSystemConfig:
    """Load a ClientSystemConfig from a JSON file on disk."""
    path = Path(json_path)
    payload = json.loads(path.read_text(encoding="utf-8"))
    return config_from_dict(payload)


def to_engine_topology_payload(config: ClientSystemConfig) -> dict[str, Any]:
    """
    Convert ClientSystemConfig into a normalized structure for decision_engine.py
    and topology_and_costs.py consumers.
    """
    adjacency: dict[str, dict[str, float]] = {name: {} for name in config.nodes}
    for edge in config.spillover_edges:
        if edge.source in adjacency and edge.target in config.nodes:
            adjacency[edge.source][edge.target] = edge.weight

    return {
        "client_name": config.client_name,
        "environment": config.environment,
        "capacities": {name: spec.capacity for name, spec in config.nodes.items()},
        "baselines": {name: spec.baseline_load for name, spec in config.nodes.items()},
        "initial_loads": {name: spec.initial_load for name, spec in config.nodes.items()},
        "reroute_targets": {
            name: list(spec.reroute_targets) for name, spec in config.nodes.items()
        },
        "weights": {
            name: {
                "slo": spec.slo_penalty_weight,
                "overload": spec.overload_penalty_weight,
                "drift": spec.drift_weight,
            }
            for name, spec in config.nodes.items()
        },
        "spillover_adjacency": adjacency,
        "action_costs": asdict(config.action_costs),
        "metadata": dict(config.metadata),
    }


def build_decision_engine(config: ClientSystemConfig) -> Any:
    """
    Instantiate decision_engine.py using the provided ClientSystemConfig.
    Adjust the constructor call below if your engine class uses a different name
    or argument structure.
    """
    import decision_engine as de_mod

    payload = to_engine_topology_payload(config)

    if hasattr(de_mod, "DecisionEngine"):
        engine_cls = getattr(de_mod, "DecisionEngine")
        try:
            return engine_cls(
                capacities=payload["capacities"],
                baselines=payload["baselines"],
                initial_loads=payload["initial_loads"],
                spillover=payload["spillover_adjacency"],
                reroute_targets=payload["reroute_targets"],
                costs=payload["action_costs"],
            )
        except TypeError:
            return engine_cls(config=config, topology=payload)

    raise AttributeError(
        "Could not find DecisionEngine in decision_engine.py. "
        "Wire your engine factory function inside build_decision_engine()."
    )


def build_runtime_service(
    config: ClientSystemConfig,
    state_dir: str | Path = ".decision_core_state",
    autonomous_enabled: bool = True,
) -> Any:
    """
    Instantiate runtime_service.py using the provided ClientSystemConfig.
    Adjust the constructor call below if your runtime class uses a different signature.
    """
    import runtime_service as rt_mod

    state_path = str(Path(state_dir))
    payload = to_engine_topology_payload(config)

    for candidate_name in ("DecisionRuntime", "RuntimeService"):
        if hasattr(rt_mod, candidate_name):
            runtime_cls = getattr(rt_mod, candidate_name)
            try:
                return runtime_cls(
                    state_dir=state_path,
                    topology=payload,
                    autonomous_enabled=autonomous_enabled,
                )
            except TypeError:
                return runtime_cls(state_dir=state_path)

    raise AttributeError(
        "Could not find DecisionRuntime or RuntimeService in runtime_service.py. "
        "Wire your runtime constructor inside build_runtime_service()."
    )


if __name__ == "__main__":
    cfg = build_default_client_config()
    normalized = to_engine_topology_payload(cfg)
    print(json.dumps(normalized, indent=2))