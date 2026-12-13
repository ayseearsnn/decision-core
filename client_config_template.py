from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class NodeSpec:
    """Represents a single service, queue, or resource node in a client system."""

    name: str
    capacity: float
    baseline_load: float
    initial_load: float
    reroute_targets: list[str] = field(default_factory=list)
    slo_penalty_weight: float = 1.0
    overload_penalty_weight: float = 2.0
    drift_weight: float = 0.5


@dataclass
class SpilloverEdge:
    """Directed load propagation weight from source node to target node."""

    source: str
    target: str
    weight: float  # Fraction of excess/active load propagated per step (synthetic default)


@dataclass
class ActionCostConfig:
    """Cost and constraint weights for candidate control interventions."""

    reroute_cost_per_unit: float = 2.5
    throttle_cost_per_unit: float = 6.0
    shed_cost_per_unit: float = 15.0
    max_reroute_fraction: float = 0.35
    max_throttle_fraction: float = 0.25
    max_shed_fraction: float = 0.20
    lookahead_horizon: int = 3
    rollout_count: int = 32


@dataclass
class ClientSystemConfig:
    """Top-level customizable configuration for a client deployment."""

    client_name: str
    environment: str  # e.g., "staging-calibration", "shadow", "production"
    nodes: dict[str, NodeSpec]
    spillover_edges: list[SpilloverEdge]
    action_costs: ActionCostConfig = field(default_factory=ActionCostConfig)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_payload(self) -> dict[str, Any]:
        """Serialize configuration into a plain dictionary for logging or JSON export."""
        return {
            "client_name": self.client_name,
            "environment": self.environment,
            "metadata": self.metadata,
            "action_costs": {
                "reroute_cost_per_unit": self.action_costs.reroute_cost_per_unit,
                "throttle_cost_per_unit": self.action_costs.throttle_cost_per_unit,
                "shed_cost_per_unit": self.action_costs.shed_cost_per_unit,
                "max_reroute_fraction": self.action_costs.max_reroute_fraction,
                "max_throttle_fraction": self.action_costs.max_throttle_fraction,
                "max_shed_fraction": self.action_costs.max_shed_fraction,
                "lookahead_horizon": self.action_costs.lookahead_horizon,
                "rollout_count": self.action_costs.rollout_count,
            },
            "nodes": {
                name: {
                    "capacity": spec.capacity,
                    "baseline_load": spec.baseline_load,
                    "initial_load": spec.initial_load,
                    "reroute_targets": list(spec.reroute_targets),
                    "slo_penalty_weight": spec.slo_penalty_weight,
                    "overload_penalty_weight": spec.overload_penalty_weight,
                    "drift_weight": spec.drift_weight,
                }
                for name, spec in self.nodes.items()
            },
            "spillover_edges": [
                {
                    "source": edge.source,
                    "target": edge.target,
                    "weight": edge.weight,
                }
                for edge in self.spillover_edges
            ],
        }


def build_default_client_config() -> ClientSystemConfig:
    """
    Example customizable template using synthetic placeholder figures.
    Replace node names, capacities, spillover weights, and costs with real client data.
    """
    nodes = {
        "Ingress_Gateway": NodeSpec(
            name="Ingress_Gateway",
            capacity=100.0,
            baseline_load=50.0,
            initial_load=55.0,
            reroute_targets=["Worker_Pool_A", "Worker_Pool_B"],
            slo_penalty_weight=1.2,
            overload_penalty_weight=2.5,
            drift_weight=0.6,
        ),
        "Worker_Pool_A": NodeSpec(
            name="Worker_Pool_A",
            capacity=100.0,
            baseline_load=55.0,
            initial_load=60.0,
            reroute_targets=["Worker_Pool_B"],
            slo_penalty_weight=1.0,
            overload_penalty_weight=2.2,
            drift_weight=0.5,
        ),
        "Worker_Pool_B": NodeSpec(
            name="Worker_Pool_B",
            capacity=100.0,
            baseline_load=45.0,
            initial_load=48.0,
            reroute_targets=[],
            slo_penalty_weight=1.0,
            overload_penalty_weight=2.0,
            drift_weight=0.5,
        ),
        "State_Store": NodeSpec(
            name="State_Store",
            capacity=100.0,
            baseline_load=50.0,
            initial_load=52.0,
            reroute_targets=[],
            slo_penalty_weight=1.8,
            overload_penalty_weight=3.5,
            drift_weight=0.8,
        ),
    }

    spillover_edges = [
        SpilloverEdge(source="Ingress_Gateway", target="Worker_Pool_A", weight=0.25),
        SpilloverEdge(source="Ingress_Gateway", target="Worker_Pool_B", weight=0.15),
        SpilloverEdge(source="Worker_Pool_A", target="State_Store", weight=0.20),
        SpilloverEdge(source="Worker_Pool_B", target="State_Store", weight=0.15),
    ]

    action_costs = ActionCostConfig(
        reroute_cost_per_unit=2.5,
        throttle_cost_per_unit=6.0,
        shed_cost_per_unit=15.0,
        max_reroute_fraction=0.35,
        max_throttle_fraction=0.25,
        max_shed_fraction=0.20,
        lookahead_horizon=3,
        rollout_count=32,
    )

    return ClientSystemConfig(
        client_name="ExampleClient",
        environment="shadow-calibration",
        nodes=nodes,
        spillover_edges=spillover_edges,
        action_costs=action_costs,
        metadata={
            "data_mode": "synthetic_placeholder",
            "calibration_notes": "Update capacities, edge weights, and costs from client telemetry.",
        },
    )


if __name__ == "__main__":
    import json

    cfg = build_default_client_config()
    print(json.dumps(cfg.to_payload(), indent=2))