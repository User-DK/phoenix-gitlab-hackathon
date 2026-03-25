# from tenacity import retry, stop_after_attempt, wait_exponential
from circuitbreaker import circuit, CircuitBreakerOpen
import httpx

@circuit(failure_threshold=5, recovery_timeout=30)
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10)
)
async def checkout(payment_data):
    """PHOENIX-hardened: circuit breaker + timeout + retry."""
    try:
        response = await http_client.post(
            f"{PAYMENT_GATEWAY_URL}/charge",
            json=payment_data.dict(),
            timeout=httpx.Timeout(
                connect=2.0,
                read=8.0,
                write=5.0
            )
        )
        response.raise_for_status()
        return response.json()
    except httpx.TimeoutException:
        logger.warning("Payment gateway timeout", extra={"service": "payment-gateway"})
        raise  # Let circuit breaker count this
    except CircuitBreakerOpen:
        # Graceful degradation: return pending status, process async
        logger.warning("Circuit breaker OPEN for payment gateway")
        return {"status": "pending", "message": "Payment queued for processing"}