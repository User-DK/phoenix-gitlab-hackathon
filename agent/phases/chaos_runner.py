"""
PHOENIX Phase 2: Chaos Runner
Injects chaos scenarios and collects failure observations.
"""
import time
import logging
from typing import List, Dict, Any

logger = logging.getLogger("phoenix.phases.chaos_runner")

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from agent.tools.chaos_inject import ChaosInjectTool
from agent.tools.chaos_observe import ChaosObserveTool, ObservationResult
from chaos.scenarios import ChaosScenario, FailureSignature, get_scenarios_for_config


class ChaosRunner:
    """Phase 2: Run chaos scenarios and collect failure data."""
    
    def __init__(self, toxiproxy_url: str = "http://localhost:8474",
                 service_url: str = "http://localhost:8000"):
        self.injector = ChaosInjectTool(toxiproxy_url)
        self.observer = ChaosObserveTool(service_url)
    
    def run_scenarios(self, config: dict = None) -> List[FailureSignature]:
        """Run all configured chaos scenarios and return failure signatures."""
        scenarios = get_scenarios_for_config(config or {})
        signatures = []
        
        logger.info(f"Phase 2: Running {len(scenarios)} chaos scenarios")
        
        for scenario in scenarios:
            logger.info(f"Running scenario: {scenario}")
            signature = self._run_single_scenario(scenario)
            if signature:
                signatures.append(signature)
        
        logger.info(f"Chaos complete: {len(signatures)} failure signatures collected")
        return signatures
    
    def _run_single_scenario(self, scenario: ChaosScenario) -> FailureSignature:
        """Run a single chaos scenario and observe results."""
        
        # Inject chaos
        session = self.injector.inject(scenario)
        
        # Observe during chaos
        observation = self.observer.observe_during_chaos(
            service_name=scenario.target_service,
            session_id=session.session_id,
            duration_seconds=scenario.duration_seconds,
            requests_per_second=2
        )
        
        # Stop chaos
        self.injector.stop(session.session_id)
        
        # Check recovery
        recovery = self.observer.check_recovery(timeout_seconds=30)
        
        # Build failure signature
        return FailureSignature(
            service=scenario.target_service,
            chaos_scenario=str(scenario),
            failure_mode=self._classify_failure(observation),
            error_pattern=self._extract_error_pattern(observation),
            stack_trace_summary="\n".join(observation.stack_traces[:3]),
            affected_endpoints=["/api/v1/checkout", "/api/v1/subscription/renew"],
            error_rate_peak=f"{observation.error_rate:.0%}",
            recovery_time_seconds=recovery,
            existing_timeout_config=None,
            existing_retry_config=None,
            existing_circuit_breaker=None,
            metrics={
                "avg_latency_ms": observation.avg_latency_ms,
                "p99_latency_ms": observation.p99_latency_ms,
                "status_distribution": observation.status_distribution,
                "total_requests": observation.total_requests,
            }
        )
    
    def _classify_failure(self, obs: ObservationResult) -> str:
        if obs.error_rate > 0.8:
            if "TimeoutException" in obs.error_types:
                return "connection_pool_exhaustion"
            elif "ConnectError" in obs.error_types:
                return "service_unreachable"
            else:
                return "cascade_failure"
        elif obs.error_rate > 0.2:
            return "partial_degradation"
        return "resilient"
    
    def _extract_error_pattern(self, obs: ObservationResult) -> str:
        if obs.error_types:
            top_error = max(obs.error_types, key=obs.error_types.get)
            return f"{top_error} ({obs.error_types[top_error]} occurrences)"
        return "No errors detected"
    
    def generate_simulated_signatures(self) -> List[FailureSignature]:
        """Generate realistic failure signatures for demo without live services."""
        return [
            FailureSignature(
                service="payment-service",
                chaos_scenario="downstream_latency_5000ms on payment-gateway",
                failure_mode="connection_pool_exhaustion",
                error_pattern="TimeoutException after 30000ms (default httpx timeout)",
                stack_trace_summary=(
                    "PaymentGatewayClient.charge() → httpx.AsyncClient.post() → "
                    "SocketTimeoutException\n"
                    "All connection pool slots exhausted after ~15 concurrent blocked requests"
                ),
                affected_endpoints=["/api/v1/checkout", "/api/v1/subscription/renew"],
                error_rate_peak="94%",
                recovery_time_seconds=None,
                existing_timeout_config=None,
                existing_retry_config=None,
                existing_circuit_breaker=None,
                metrics={
                    "avg_latency_ms": 28500,
                    "p99_latency_ms": 30100,
                    "error_rate": 0.94,
                    "total_requests": 60,
                }
            ),
            FailureSignature(
                service="payment-service",
                chaos_scenario="intermittent_errors_30% on notification-service",
                failure_mode="cascade_failure",
                error_pattern="HTTP 503 propagated from notification-service to checkout",
                stack_trace_summary=(
                    "checkout() → http_client.post(notification-service/send) → "
                    "HTTPStatusError 503\n"
                    "raise HTTPException(503, 'Failed to send notification')\n"
                    "Non-critical notification failure crashes entire checkout"
                ),
                affected_endpoints=["/api/v1/checkout"],
                error_rate_peak="28%",
                recovery_time_seconds=2.0,
                existing_timeout_config=None,
                existing_retry_config=None,
                existing_circuit_breaker=None,
                metrics={
                    "avg_latency_ms": 120,
                    "p99_latency_ms": 350,
                    "error_rate": 0.28,
                    "total_requests": 60,
                }
            )
        ]
    
    def cleanup(self):
        self.injector.close()
        self.observer.close()
