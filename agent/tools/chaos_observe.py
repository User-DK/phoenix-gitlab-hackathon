"""
PHOENIX Tool: Chaos Observe
Collects logs, metrics, and traces during chaos window.

GitLab Duo Tool Registration:
  Name: chaos_observe
  Description: Collects logs, metrics, traces during chaos window
  Implementation: Docker logs + HTTP health checks + metrics collection
"""
import time
import logging
import subprocess
import httpx
from typing import List, Optional
from dataclasses import dataclass, field

logger = logging.getLogger("phoenix.tools.chaos_observe")


@dataclass
class ObservationResult:
    """Results from observing a service during chaos."""
    service: str
    chaos_session_id: str
    duration_seconds: float
    
    # Error metrics
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    error_rate: float = 0.0
    
    # Latency metrics
    avg_latency_ms: float = 0.0
    p99_latency_ms: float = 0.0
    max_latency_ms: float = 0.0
    
    # Error details
    error_types: dict = field(default_factory=dict)
    stack_traces: List[str] = field(default_factory=list)
    
    # Recovery
    recovery_time_seconds: Optional[float] = None
    recovered: bool = False
    
    # HTTP status distribution
    status_distribution: dict = field(default_factory=dict)
    
    # Raw logs
    logs: List[str] = field(default_factory=list)


class ChaosObserveTool:
    """
    Observes service behavior during chaos injection.
    
    Collects:
    - Container logs with timestamps
    - Error rates and latency metrics
    - Stack traces and error patterns
    - HTTP status distribution
    - Recovery time after chaos ends
    """
    
    def __init__(self, service_base_url: str = "http://localhost:8000"):
        self.service_url = service_base_url.rstrip("/")
        self.http_client = httpx.Client(timeout=30.0)
    
    def observe_during_chaos(
        self,
        service_name: str,
        session_id: str,
        test_endpoint: str = "/api/v1/checkout",
        test_payload: dict = None,
        duration_seconds: int = 30,
        requests_per_second: int = 5
    ) -> ObservationResult:
        """
        Send test requests during chaos and collect metrics.
        
        Args:
            service_name: Name of the service being tested
            session_id: Chaos session ID for correlation
            test_endpoint: Endpoint to hit during chaos
            test_payload: Request body for POST endpoints
            duration_seconds: How long to observe
            requests_per_second: Rate of test requests
        """
        result = ObservationResult(
            service=service_name,
            chaos_session_id=session_id,
            duration_seconds=duration_seconds
        )
        
        if test_payload is None:
            test_payload = {
                "customer_id": "test_chaos_customer",
                "amount": 29.99,
                "currency": "USD",
                "payment_method": "card"
            }
        
        url = f"{self.service_url}{test_endpoint}"
        interval = 1.0 / requests_per_second
        
        latencies = []
        start_time = time.time()
        
        logger.info(f"[{session_id}] Observing {service_name} at {url} "
                     f"for {duration_seconds}s at {requests_per_second} req/s")
        
        while time.time() - start_time < duration_seconds:
            req_start = time.time()
            
            try:
                response = self.http_client.post(url, json=test_payload)
                req_duration_ms = (time.time() - req_start) * 1000
                latencies.append(req_duration_ms)
                
                result.total_requests += 1
                status = response.status_code
                result.status_distribution[str(status)] = \
                    result.status_distribution.get(str(status), 0) + 1
                
                if 200 <= status < 300:
                    result.successful_requests += 1
                else:
                    result.failed_requests += 1
                    error_type = f"HTTP_{status}"
                    result.error_types[error_type] = \
                        result.error_types.get(error_type, 0) + 1
                    
                    try:
                        body = response.text[:500]
                        result.stack_traces.append(
                            f"[{error_type}] {req_duration_ms:.0f}ms: {body}"
                        )
                    except Exception:
                        pass
                        
            except httpx.TimeoutException as e:
                result.total_requests += 1
                result.failed_requests += 1
                result.error_types["TimeoutException"] = \
                    result.error_types.get("TimeoutException", 0) + 1
                result.stack_traces.append(f"TimeoutException: {e}")
                
            except httpx.ConnectError as e:
                result.total_requests += 1
                result.failed_requests += 1
                result.error_types["ConnectError"] = \
                    result.error_types.get("ConnectError", 0) + 1
                result.stack_traces.append(f"ConnectError: {e}")
                
            except Exception as e:
                result.total_requests += 1
                result.failed_requests += 1
                error_name = type(e).__name__
                result.error_types[error_name] = \
                    result.error_types.get(error_name, 0) + 1
                result.stack_traces.append(f"{error_name}: {e}")
            
            # Wait for next request
            elapsed = time.time() - req_start
            if elapsed < interval:
                time.sleep(interval - elapsed)
        
        # Calculate metrics
        if result.total_requests > 0:
            result.error_rate = result.failed_requests / result.total_requests
        
        if latencies:
            latencies.sort()
            result.avg_latency_ms = sum(latencies) / len(latencies)
            result.max_latency_ms = max(latencies)
            p99_idx = int(len(latencies) * 0.99)
            result.p99_latency_ms = latencies[min(p99_idx, len(latencies) - 1)]
        
        logger.info(
            f"[{session_id}] Observation complete: "
            f"{result.total_requests} requests, "
            f"{result.error_rate:.1%} error rate, "
            f"avg {result.avg_latency_ms:.0f}ms latency"
        )
        
        return result
    
    def collect_container_logs(self, container_name: str, since_seconds: int = 60) -> List[str]:
        """Collect logs from a Docker container."""
        try:
            result = subprocess.run(
                ["docker", "logs", "--since", f"{since_seconds}s", container_name],
                capture_output=True, text=True, timeout=10
            )
            lines = result.stdout.strip().split("\n") if result.stdout else []
            if result.stderr:
                lines.extend(result.stderr.strip().split("\n"))
            return lines
        except Exception as e:
            logger.warning(f"Could not collect logs from {container_name}: {e}")
            return [f"Log collection failed: {e}"]
    
    def check_recovery(
        self,
        health_endpoint: str = "/health",
        timeout_seconds: int = 30,
        check_interval: float = 2.0
    ) -> Optional[float]:
        """Check how long it takes for the service to recover after chaos ends."""
        url = f"{self.service_url}{health_endpoint}"
        start = time.time()
        
        while time.time() - start < timeout_seconds:
            try:
                response = self.http_client.get(url, timeout=5.0)
                if response.status_code == 200:
                    recovery_time = time.time() - start
                    logger.info(f"Service recovered in {recovery_time:.1f}s")
                    return recovery_time
            except Exception:
                pass
            time.sleep(check_interval)
        
        logger.warning(f"Service did not recover within {timeout_seconds}s")
        return None
    
    def close(self):
        self.http_client.close()
