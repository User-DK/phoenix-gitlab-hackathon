"""
PHOENIX Tool: Fix Writer
Writes resilience code changes to a branch using Jinja2 templates.

GitLab Duo Tool Registration:
  Name: fix_writer
  Description: Writes resilience code changes to branch
  Implementation: Git operations + framework-specific code templates
"""
import os
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger("phoenix.tools.fix_writer")

# Try to import jinja2
try:
    from jinja2 import Environment, FileSystemLoader
    HAS_JINJA = True
except ImportError:
    HAS_JINJA = False
    logger.warning("Jinja2 not installed — using string templates")


class FixWriterTool:
    """
    Generates resilience code fixes using templates.
    
    Supported fix types:
    - circuit_breaker: Wraps function with circuit breaker pattern
    - retry: Adds retry with exponential backoff
    - timeout: Adds timeout configuration
    - graceful_degradation: Adds fallback behavior
    """
    
    def __init__(self, templates_dir: str = None):
        if templates_dir is None:
            templates_dir = os.path.join(
                os.path.dirname(__file__), '..', 'templates'
            )
        self.templates_dir = templates_dir
        
        if HAS_JINJA and os.path.exists(templates_dir):
            self.jinja_env = Environment(
                loader=FileSystemLoader(templates_dir),
                trim_blocks=True,
                lstrip_blocks=True
            )
        else:
            self.jinja_env = None
    
    def generate_fix(
        self,
        fix_type: str,
        framework: str,
        target_function: str,
        file_path: str,
        parameters: Dict[str, Any],
        existing_code: str = ""
    ) -> Dict[str, str]:
        """
        Generate a resilience fix.
        
        Args:
            fix_type: "circuit_breaker", "retry", "timeout", "graceful_degradation"
            framework: "python-fastapi", "node-express", etc.
            target_function: Name of the function to fix
            file_path: Path to the file being modified
            parameters: Fix-specific parameters (timeout_ms, max_retries, etc.)
            existing_code: Current code of the function
            
        Returns:
            Dict with 'imports', 'code', 'requirements' keys
        """
        language = framework.split("-")[0] if "-" in framework else framework
        
        if language == "python":
            return self._generate_python_fix(fix_type, target_function, parameters, existing_code)
        elif language == "node":
            return self._generate_node_fix(fix_type, target_function, parameters, existing_code)
        else:
            logger.warning(f"Unsupported language: {language}, using Python")
            return self._generate_python_fix(fix_type, target_function, parameters, existing_code)
    
    def _generate_python_fix(
        self,
        fix_type: str,
        target_function: str,
        params: Dict[str, Any],
        existing_code: str
    ) -> Dict[str, str]:
        """Generate Python resilience fix code."""
        
        if fix_type == "circuit_breaker":
            return self._python_circuit_breaker(target_function, params)
        elif fix_type == "retry":
            return self._python_retry(target_function, params)
        elif fix_type == "timeout":
            return self._python_timeout(target_function, params)
        elif fix_type == "graceful_degradation":
            return self._python_graceful_degradation(target_function, params)
        elif fix_type == "circuit_breaker_with_timeout":
            return self._python_circuit_breaker_with_timeout(target_function, params)
        else:
            raise ValueError(f"Unknown fix type: {fix_type}")
    
    def _python_circuit_breaker_with_timeout(self, func_name: str, params: dict) -> dict:
        """Generate circuit breaker + timeout fix for Python."""
        threshold = params.get("circuit_breaker_threshold", 5)
        recovery_s = params.get("circuit_breaker_recovery_s", 30)
        connect_timeout = params.get("connect_timeout_ms", 2000) / 1000
        read_timeout = params.get("read_timeout_ms", 8000) / 1000
        write_timeout = params.get("write_timeout_ms", 5000) / 1000
        
        return {
            "imports": (
                "from tenacity import retry, stop_after_attempt, wait_exponential\n"
                "from circuitbreaker import circuit, CircuitBreakerOpen\n"
                "import httpx"
            ),
            "code": f'''@circuit(failure_threshold={threshold}, recovery_timeout={recovery_s})
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10)
)
async def {func_name}(payment_data):
    """PHOENIX-hardened: circuit breaker + timeout + retry."""
    try:
        response = await http_client.post(
            f"{{PAYMENT_GATEWAY_URL}}/charge",
            json=payment_data.dict(),
            timeout=httpx.Timeout(
                connect={connect_timeout},
                read={read_timeout},
                write={write_timeout}
            )
        )
        response.raise_for_status()
        return response.json()
    except httpx.TimeoutException:
        logger.warning("Payment gateway timeout", extra={{"service": "payment-gateway"}})
        raise  # Let circuit breaker count this
    except CircuitBreakerOpen:
        # Graceful degradation: return pending status, process async
        logger.warning("Circuit breaker OPEN for payment gateway")
        return {{"status": "pending", "message": "Payment queued for processing"}}''',
            "requirements": ["tenacity>=8.2.0", "circuitbreaker>=2.0.0"]
        }
    
    def _python_circuit_breaker(self, func_name: str, params: dict) -> dict:
        """Generate circuit breaker fix for Python."""
        threshold = params.get("failure_threshold", 5)
        recovery = params.get("recovery_timeout", 30)
        
        return {
            "imports": "from circuitbreaker import circuit, CircuitBreakerOpen",
            "code": f'''@circuit(failure_threshold={threshold}, recovery_timeout={recovery})
async def {func_name}(*args, **kwargs):
    """PHOENIX-hardened: circuit breaker added."""
    try:
        return await _original_{func_name}(*args, **kwargs)
    except CircuitBreakerOpen:
        logger.warning("Circuit breaker OPEN for {func_name}")
        return {{"status": "degraded", "message": "Service temporarily unavailable"}}''',
            "requirements": ["circuitbreaker>=2.0.0"]
        }
    
    def _python_retry(self, func_name: str, params: dict) -> dict:
        """Generate retry fix for Python."""
        max_attempts = params.get("max_retries", 3)
        min_wait = params.get("min_wait_seconds", 1)
        max_wait = params.get("max_wait_seconds", 10)
        
        return {
            "imports": "from tenacity import retry, stop_after_attempt, wait_exponential",
            "code": f'''@retry(
    stop=stop_after_attempt({max_attempts}),
    wait=wait_exponential(multiplier=1, min={min_wait}, max={max_wait})
)
async def {func_name}(*args, **kwargs):
    """PHOENIX-hardened: retry with exponential backoff."""
    return await _original_{func_name}(*args, **kwargs)''',
            "requirements": ["tenacity>=8.2.0"]
        }
    
    def _python_timeout(self, func_name: str, params: dict) -> dict:
        """Generate timeout fix for Python."""
        connect_ms = params.get("connect_timeout_ms", 2000)
        read_ms = params.get("read_timeout_ms", 8000)
        write_ms = params.get("write_timeout_ms", 5000)
        
        return {
            "imports": "import httpx",
            "code": f'''# PHOENIX: Timeout configuration for {func_name}
PHOENIX_TIMEOUT = httpx.Timeout(
    connect={connect_ms / 1000},
    read={read_ms / 1000},
    write={write_ms / 1000}
)

# Replace: http_client = httpx.AsyncClient()
# With:
http_client = httpx.AsyncClient(timeout=PHOENIX_TIMEOUT)''',
            "requirements": []
        }
    
    def _python_graceful_degradation(self, func_name: str, params: dict) -> dict:
        """Generate graceful degradation fix for Python."""
        fallback_response = params.get("fallback_response", '{"status": "pending"}')
        
        return {
            "imports": "import logging\nlogger = logging.getLogger(__name__)",
            "code": f'''async def {func_name}(*args, **kwargs):
    """PHOENIX-hardened: graceful degradation — non-critical failures don't cascade."""
    try:
        return await _original_{func_name}(*args, **kwargs)
    except Exception as e:
        logger.warning(
            f"Non-critical service call failed (graceful degradation active): {{e}}",
            extra={{"function": "{func_name}"}}
        )
        return {fallback_response}  # Fail gracefully instead of cascading''',
            "requirements": []
        }
    
    def _generate_node_fix(self, fix_type: str, func_name: str, params: dict, existing: str) -> dict:
        """Generate Node.js resilience fix code."""
        if fix_type == "circuit_breaker":
            threshold = params.get("failure_threshold", 5)
            timeout = params.get("timeout_ms", 10000)
            return {
                "imports": "const CircuitBreaker = require('opossum');",
                "code": f'''// PHOENIX: Circuit breaker for {func_name}
const {func_name}Breaker = new CircuitBreaker({func_name}, {{
  timeout: {timeout},
  errorThresholdPercentage: {threshold * 10},
  resetTimeout: 30000,
  volumeThreshold: 5
}});

{func_name}Breaker.fallback(() => ({{
  status: 'degraded',
  message: 'Service temporarily unavailable'
}}));''',
                "requirements": ["opossum"]
            }
        
        return {"imports": "", "code": f"// TODO: {fix_type} for {func_name}", "requirements": []}
