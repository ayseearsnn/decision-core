from dataclasses import dataclass, field
from typing import Dict, List


@dataclass(frozen=True)
class NodeSpec:
    """Defines capacity, baseline operating range, and failure thresholds for a node."""
    name: str
    role: str
    capacity: float = 100.0
    baseline_load: float = 35.0
    drift_tolerance: float = 12.0      # Allowed deviation from baseline before drift penalty grows
    slo_warn_threshold: float = 75.0   # Latency / queue pressure starts hurting user experience
    slo_breach_threshold: float = 90.0 # SLO breach begins (elevated error / timeout risk)
    overload_threshold: float = 98.0   # Critical saturation / cascade failure threshold
    reroute_targets: List[str] = field(default_factory=list)
    max_reroute_share: float = 0.25    # Max fraction of load that can be shifted to a target


@dataclass(frozen=True)
class CostModel:
    """Defines economic and operational penalty weights per simulation step."""
    # Cost per unit of load above slo_warn_threshold
    slo_warn_cost_per_unit: float = 12.0
    # Extra cost per unit of load above slo_breach_threshold
    slo_breach_cost_per_unit: float = 45.0
    # Heavy penalty per node hitting overload_threshold
    overload_penalty_per_node: float = 350.0
    # Cost per unit of excess drift above (baseline_load + drift_tolerance)
    drift_penalty_per_unit: float = 8.0
    # Operational / UX cost of control actions
    throttle_cost_per_unit: float = 6.0     # Delayed / rate-limited requests
    reroute_cost_per_unit: float = 9.0      # Cross-node transfer / serialization overhead
    shed_cost_per_unit: float = 35.0        # Hard-dropped requests (highest direct user impact)


@dataclass(frozen=True)
class ActionPolicy:
    """Bounds how strongly the decision engine can act in a single step."""
    lookahead_horizon: int = 2
    monte_carlo_rollouts: int = 25
    intervention_trigger_load: float = 82.0
    max_throttle_fraction: float = 0.25
    max_reroute_fraction: float = 0.20
    max_shed_fraction: float = 0.15


# Directed spillover graph: when source node exceeds its spillover_start load,
# a fraction of excess load propagates to downstream nodes.
SPILLOVER_START_LOAD: float = 55.0
SPILLOVER_GAIN: float = 0.25

SPILLOVER_GRAPH: Dict[str, Dict[str, float]] = {
    "Matchmaking": {"Shard_A": 0.35, "Shard_B": 0.25},
    "Shard_A": {"Wallet": 0.30, "Inventory": 0.15},
    "Shard_B": {"Wallet": 0.25, "Inventory": 0.20},
    "Wallet": {"Inventory": 0.20},
    "Inventory": {},
}


def default_topology() -> Dict[str, NodeSpec]:
    """Default high-concurrency platform / live economy topology."""
    return {
        "Matchmaking": NodeSpec(
            name="Matchmaking",
            role="ingress_and_queue_coordinator",
            baseline_load=35.0,
            slo_warn_threshold=75.0,
            slo_breach_threshold=90.0,
            reroute_targets=["Shard_A", "Shard_B"],
            max_reroute_share=0.20,
        ),
        "Shard_A": NodeSpec(
            name="Shard_A",
            role="compute_state_shard",
            baseline_load=36.0,
            slo_warn_threshold=74.0,
            slo_breach_threshold=89.0,
            reroute_targets=["Shard_B"],
            max_reroute_share=0.20,
        ),
        "Shard_B": NodeSpec(
            name="Shard_B",
            role="compute_state_shard",
            baseline_load=36.0,
            slo_warn_threshold=74.0,
            slo_breach_threshold=89.0,
            reroute_targets=["Shard_A"],
            max_reroute_share=0.20,
        ),
        "Wallet": NodeSpec(
            name="Wallet",
            role="transaction_and_ledger_service",
            baseline_load=32.0,
            slo_warn_threshold=72.0,
            slo_breach_threshold=88.0,
            reroute_targets=[],
            max_reroute_share=0.0,
        ),
        "Inventory": NodeSpec(
            name="Inventory",
            role="asset_and_state_store",
            baseline_load=34.0,
            slo_warn_threshold=75.0,
            slo_breach_threshold=90.0,
            reroute_targets=[],
            max_reroute_share=0.0,
        ),
    }


def default_cost_model() -> CostModel:
    return CostModel()


def default_action_policy() -> ActionPolicy:
    return ActionPolicy()