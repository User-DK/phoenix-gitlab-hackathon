"""
PHOENIX Tool: Chaos Inject
Wraps Toxiproxy to inject network/service failures into the sandbox.

GitLab Duo Tool Registration:
  Name: chaos_inject
  Description: Injects a network/service failure scenario into the staging sandbox
  Implementation: Toxiproxy REST API calls
"""
import time
import logging
import uuid
from typing import Optional
from dataclasses import dataclass
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from chaos.toxiproxy_client import ToxiproxyClient
from chaos.scenarios import ChaosScenario, ChaosType

logger = logging.getLogger("phoenix.tools.chaos_inject")


@dataclass
class ChaosSession:
    """A chaos injection session for log correlation."""
    session_id: str
    scenario: ChaosScenario
    start_time: float
    end_time: Optional[float] = None
    status: str = "active"


class ChaosInjectTool:
    """
    Injects chaos scenarios into the staging sandbox via Toxiproxy.
    
    Supported scenarios:
    - latency_spike: Inject 3-5s latency on downstream calls
    - service_kill: Kill a downstream dependency entirely
    - intermittent_errors: 30% of requests return errors
    """
    
    def __init__(self, toxiproxy_url: str = "http://localhost:8474"):
        self.client = ToxiproxyClient(toxiproxy_url)
        self.active_sessions: dict[str, ChaosSession] = {}
    
    def inject(self, scenario: ChaosScenario) -> ChaosSession:
        """
        Inject a chaos scenario and return a session for tracking.
        
        Args:
            scenario: The chaos scenario to inject
            
        Returns:
            ChaosSession with session_id for log correlation
        """
        session_id = f"chaos_{uuid.uuid4().hex[:8]}"
        
        logger.info(f"[{session_id}] Injecting chaos: {scenario}")
        
        if scenario.type == ChaosType.LATENCY_SPIKE:
            self.client.inject_latency(
                proxy_name=scenario.target_service,
                latency_ms=scenario.latency_ms,
                jitter_ms=scenario.jitter_ms
            )
        
        elif scenario.type == ChaosType.SERVICE_KILL:
            self.client.inject_service_kill(scenario.target_service)
        
        elif scenario.type == ChaosType.INTERMITTENT_ERRORS:
            self.client.inject_intermittent_errors(
                proxy_name=scenario.target_service,
                error_rate=scenario.error_rate
            )
        
        else:
            raise ValueError(f"Unsupported chaos type: {scenario.type}")
        
        session = ChaosSession(
            session_id=session_id,
            scenario=scenario,
            start_time=time.time()
        )
        self.active_sessions[session_id] = session
        
        logger.info(f"[{session_id}] Chaos injected on '{scenario.target_service}' — "
                     f"type: {scenario.type.value}, duration: {scenario.duration_seconds}s")
        
        return session
    
    def stop(self, session_id: str) -> ChaosSession:
        """Stop a chaos session and restore normal operation."""
        session = self.active_sessions.get(session_id)
        if not session:
            raise ValueError(f"No active session: {session_id}")
        
        scenario = session.scenario
        
        if scenario.type == ChaosType.SERVICE_KILL:
            self.client.restore_service(scenario.target_service)
        else:
            self.client.clear_all_toxics(scenario.target_service)
        
        session.end_time = time.time()
        session.status = "completed"
        
        duration = session.end_time - session.start_time
        logger.info(f"[{session_id}] Chaos stopped on '{scenario.target_service}' — "
                     f"ran for {duration:.1f}s")
        
        return session
    
    def stop_all(self) -> None:
        """Stop all active chaos sessions."""
        for session_id in list(self.active_sessions.keys()):
            if self.active_sessions[session_id].status == "active":
                self.stop(session_id)
        self.client.reset()
        logger.info("All chaos sessions stopped, Toxiproxy reset")
    
    def close(self):
        """Clean up resources."""
        self.stop_all()
        self.client.close()
