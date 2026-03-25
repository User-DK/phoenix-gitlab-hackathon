"""
PHOENIX Chaos Scenarios
Defines the chaos scenarios that PHOENIX runs against deployed services.
"""
from dataclasses import dataclass, field
from typing import List, Optional
from enum import Enum


class ChaosType(str, Enum):
    LATENCY_SPIKE = "latency_spike"
    SERVICE_KILL = "service_kill"
    INTERMITTENT_ERRORS = "intermittent_errors"
    DATABASE_SLOW = "database_slow"
    MEMORY_PRESSURE = "memory_pressure"


@dataclass
class ChaosScenario:
    """A chaos scenario to run against a service."""
    name: str
    type: ChaosType
    target_service: str
    description: str
    detection_target: str
    duration_seconds: int = 30
    
    # Scenario-specific parameters
    latency_ms: int = 5000
    error_rate: float = 0.3
    jitter_ms: int = 500
    
    def __str__(self):
        return f"{self.type.value} on {self.target_service} ({self.duration_seconds}s)"


@dataclass
class FailureSignature:
    """What PHOENIX observed during a chaos scenario."""
    service: str
    chaos_scenario: str
    failure_mode: str
    error_pattern: str
    stack_trace_summary: str
    affected_endpoints: List[str]
    error_rate_peak: str
    recovery_time_seconds: Optional[float]
    existing_timeout_config: Optional[str]
    existing_retry_config: Optional[str]
    existing_circuit_breaker: Optional[str]
    raw_logs: List[str] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)


# === Predefined scenarios for the sample payment service ===

PAYMENT_GATEWAY_LATENCY = ChaosScenario(
    name="payment_gateway_latency",
    type=ChaosType.LATENCY_SPIKE,
    target_service="payment-gateway",
    description="Inject 5000ms latency on payment gateway — simulates slow third-party processor",
    detection_target="Missing timeout / connection pool exhaustion",
    duration_seconds=30,
    latency_ms=5000,
    jitter_ms=500
)

PAYMENT_GATEWAY_KILL = ChaosScenario(
    name="payment_gateway_kill",
    type=ChaosType.SERVICE_KILL,
    target_service="payment-gateway",
    description="Kill payment gateway entirely — simulates complete downstream outage",
    detection_target="Missing circuit breaker / fallback",
    duration_seconds=30
)

NOTIFICATION_INTERMITTENT = ChaosScenario(
    name="notification_intermittent",
    type=ChaosType.INTERMITTENT_ERRORS,
    target_service="notification-service",
    description="30% of notification requests return errors — simulates flaky downstream",
    detection_target="Missing retry / graceful degradation",
    duration_seconds=30,
    error_rate=0.3
)

# Default scenario suite
DEFAULT_SCENARIOS = [
    PAYMENT_GATEWAY_LATENCY,
    PAYMENT_GATEWAY_KILL,
    NOTIFICATION_INTERMITTENT,
]


def get_scenarios_for_config(config: dict) -> List[ChaosScenario]:
    """Build scenario list from .gitlab-phoenix.yml config."""
    enabled = config.get("chaos", {}).get("scenarios", ["latency_spike", "service_kill", "intermittent_errors"])
    
    scenario_map = {
        "latency_spike": PAYMENT_GATEWAY_LATENCY,
        "service_kill": PAYMENT_GATEWAY_KILL,
        "intermittent_errors": NOTIFICATION_INTERMITTENT,
    }
    
    scenarios = []
    for name in enabled:
        if name in scenario_map:
            scenario = scenario_map[name]
            # Override parameters from config
            if "latency_ms" in config.get("chaos", {}):
                scenario.latency_ms = config["chaos"]["latency_ms"]
            if "kill_duration_seconds" in config.get("chaos", {}):
                scenario.duration_seconds = config["chaos"]["kill_duration_seconds"]
            if "intermittent_error_rate" in config.get("chaos", {}):
                scenario.error_rate = config["chaos"]["intermittent_error_rate"]
            scenarios.append(scenario)
    
    return scenarios or DEFAULT_SCENARIOS
