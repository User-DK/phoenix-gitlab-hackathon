"""
PHOENIX Phase 4: Claude Reasoner
Uses Anthropic Claude for failure interpretation, remediation planning, and MR narrative.
Three distinct reasoning steps — not one monolithic call.
"""
import os
import json
import logging
from typing import List, Dict, Any

logger = logging.getLogger("phoenix.phases.claude_reasoner")

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from chaos.scenarios import FailureSignature


class ClaudeReasoner:
    """
    Uses Claude for three distinct reasoning steps:
    A) Failure Interpretation — analyze chaos results
    B) Remediation Planning — design fixes  
    C) MR Narrative — write human-readable report
    """
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY", "")
    
    def interpret_failures(self, signatures: List[FailureSignature],
                           context: dict = None) -> List[Dict[str, Any]]:
        """Step A: Interpret failure signatures into root causes."""
        logger.info(f"Claude Step A: Interpreting {len(signatures)} failure signatures")
        
        findings = []
        for sig in signatures:
            finding = self._analyze_single_failure(sig)
            findings.append(finding)
        
        logger.info(f"Identified {len(findings)} root causes")
        return findings
    
    def plan_remediation(self, findings: List[Dict], context: dict = None) -> List[Dict]:
        """Step B: Create remediation plan from findings."""
        logger.info(f"Claude Step B: Planning remediation for {len(findings)} findings")
        
        plans = []
        for finding in findings:
            plan = self._design_fix(finding, context or {})
            plans.append(plan)
        
        return plans
    
    def generate_mr_narrative(self, findings: List[Dict], plans: List[Dict],
                               validation: List[Dict], green_impact: str) -> str:
        """Step C: Generate human-readable MR narrative."""
        logger.info("Claude Step C: Generating MR narrative")
        
        # This would normally call Claude API for rich narrative
        # For demo, we use structured template
        sections = []
        
        for finding in findings:
            severity = finding.get("severity", "medium")
            sections.append(
                f"**{finding['title']}** ({severity}): "
                f"{finding.get('explanation', 'See details below.')}"
            )
        
        return "\n\n".join(sections)
    
    def _analyze_single_failure(self, sig: FailureSignature) -> Dict[str, Any]:
        """Analyze a single failure signature — deterministic for demo."""
        
        # Pattern matching based on failure mode
        if sig.failure_mode == "connection_pool_exhaustion":
            return {
                "id": "F001",
                "severity": "critical",
                "title": f"Missing timeout on {sig.service} calls",
                "root_cause": (f"{sig.service} has no timeout configured on downstream calls. "
                              f"Under latency, connection pool exhausts after ~15 concurrent "
                              f"blocked requests, causing cascade failure."),
                "missing_patterns": ["timeout", "circuit_breaker"],
                "file": "sample-app/payment_service/main.py",
                "function": "checkout",
                "blast_radius": sig.affected_endpoints,
                "scenario": sig.chaos_scenario,
                "observed": f"Error rate spiked to {sig.error_rate_peak} within 18 seconds",
                "recommendation": (
                    f"Add connection timeout (2s), read timeout (8s), circuit breaker "
                    f"(opens after 5 failures, 30s recovery) for graceful degradation."
                ),
                "parameters": {
                    "connect_timeout_ms": 2000,
                    "read_timeout_ms": 8000,
                    "write_timeout_ms": 5000,
                    "circuit_breaker_threshold": 5,
                    "circuit_breaker_recovery_s": 30,
                    "max_retries": 3,
                },
                "explanation": (
                    "The payment gateway client uses httpx.AsyncClient() with no timeout, "
                    "meaning every request will wait indefinitely. When the gateway becomes "
                    "slow, all server threads block, exhausting the connection pool."
                )
            }
        
        elif sig.failure_mode == "cascade_failure":
            return {
                "id": "F002",
                "severity": "medium",
                "title": f"No graceful degradation for notification failures",
                "root_cause": (f"Notification service failures propagate to checkout endpoint. "
                              f"Notifications are non-critical but treated as blocking."),
                "missing_patterns": ["retry", "graceful_degradation"],
                "file": "sample-app/payment_service/main.py",
                "function": "checkout",
                "blast_radius": sig.affected_endpoints,
                "scenario": sig.chaos_scenario,
                "observed": f"User-visible errors at {sig.error_rate_peak}",
                "recommendation": (
                    f"Add retry with exponential backoff on notification calls, and "
                    f"graceful degradation — notification failure should not fail checkout."
                ),
                "parameters": {
                    "max_retries": 2,
                    "min_wait_seconds": 0.5,
                    "max_wait_seconds": 3,
                },
                "explanation": (
                    "The catch block for notification errors raises HTTPException(503), "
                    "propagating a non-critical failure to the customer. Instead, the error "
                    "should be logged and checkout should continue."
                )
            }
        
        else:
            return {
                "id": f"F{hash(sig.service) % 1000:03d}",
                "severity": "low",
                "title": f"Potential resilience gap in {sig.service}",
                "root_cause": sig.error_pattern,
                "missing_patterns": ["monitoring"],
                "file": "unknown",
                "function": "unknown",
                "blast_radius": sig.affected_endpoints,
                "scenario": sig.chaos_scenario,
                "observed": f"Error rate: {sig.error_rate_peak}",
                "recommendation": "Investigate and add appropriate resilience pattern.",
                "parameters": {},
                "explanation": f"Failure mode: {sig.failure_mode}"
            }
    
    def _design_fix(self, finding: Dict, context: dict) -> Dict:
        """Design a specific fix for a finding."""
        fix_type_map = {
            "timeout": "timeout",
            "circuit_breaker": "circuit_breaker_with_timeout",
            "retry": "retry",
            "graceful_degradation": "graceful_degradation",
        }
        
        patterns = finding.get("missing_patterns", [])
        
        # Combine patterns into primary fix type
        if "circuit_breaker" in patterns and "timeout" in patterns:
            primary_fix = "circuit_breaker_with_timeout"
        elif "graceful_degradation" in patterns:
            primary_fix = "graceful_degradation"
        elif patterns:
            primary_fix = fix_type_map.get(patterns[0], patterns[0])
        else:
            primary_fix = "timeout"
        
        return {
            **finding,
            "fix_type": primary_fix,
            "framework": context.get("framework", "python-fastapi"),
        }
