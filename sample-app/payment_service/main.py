"""
PHOENIX Sample App — Vulnerable Payment Service
This service intentionally lacks resilience patterns for PHOENIX demo.

Missing patterns (for PHOENIX to discover):
- No timeout on payment gateway calls
- No circuit breaker on downstream services
- No retry on notification service
- No graceful degradation
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import httpx
import logging
import os
import asyncio
from datetime import datetime

app = FastAPI(title="Payment Service", version="2.4.1")
logger = logging.getLogger("payment-service")
logging.basicConfig(level=logging.INFO)

PAYMENT_GATEWAY_URL = os.getenv("PAYMENT_GATEWAY_URL", "http://payment-gateway:8001")
NOTIFICATION_SERVICE_URL = os.getenv("NOTIFICATION_SERVICE_URL", "http://notification-service:8002")

# Global HTTP client — NO timeout configured (vulnerability #1)
http_client = httpx.AsyncClient()


class PaymentRequest(BaseModel):
    customer_id: str
    amount: float
    currency: str = "USD"
    payment_method: str = "card"


class PaymentResponse(BaseModel):
    transaction_id: str
    status: str
    amount: float
    currency: str
    timestamp: str


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "payment-service", "version": "2.4.1"}


@app.post("/api/v1/checkout", response_model=PaymentResponse)
async def checkout(payment: PaymentRequest):
    """
    Process a checkout payment.
    
    VULNERABILITY: No timeout, no circuit breaker, no retry.
    If payment-gateway is slow, this endpoint will hang indefinitely,
    exhausting the connection pool and cascading failure to all endpoints.
    """
    logger.info(f"Processing checkout for customer {payment.customer_id}, amount: {payment.amount}")
    
    # VULNERABLE: No timeout on this call
    # If payment-gateway responds slowly, this hangs forever
    try:
        response = await http_client.post(
            f"{PAYMENT_GATEWAY_URL}/charge",
            json=payment.dict()
        )
        charge_result = response.json()
    except Exception as e:
        logger.error(f"Payment gateway error: {e}")
        raise HTTPException(status_code=503, detail="Payment processing failed")
    
    # VULNERABLE: Notification failure crashes the checkout
    # Notifications are non-critical but treated as critical path
    try:
        await http_client.post(
            f"{NOTIFICATION_SERVICE_URL}/send",
            json={
                "customer_id": payment.customer_id,
                "type": "payment_confirmation",
                "amount": payment.amount,
                "transaction_id": charge_result.get("transaction_id", "unknown")
            }
        )
    except Exception as e:
        logger.error(f"Notification service error: {e}")
        # VULNERABILITY: Notification failure propagates up and fails the checkout
        raise HTTPException(status_code=503, detail="Failed to send notification")
    
    return PaymentResponse(
        transaction_id=charge_result.get("transaction_id", "txn_unknown"),
        status="completed",
        amount=payment.amount,
        currency=payment.currency,
        timestamp=datetime.utcnow().isoformat()
    )


@app.post("/api/v1/subscription/renew")
async def renew_subscription(payment: PaymentRequest):
    """
    Renew a subscription.
    
    VULNERABILITY: Same issues as checkout — no resilience patterns.
    """
    logger.info(f"Renewing subscription for customer {payment.customer_id}")
    
    try:
        response = await http_client.post(
            f"{PAYMENT_GATEWAY_URL}/charge",
            json={**payment.dict(), "type": "subscription_renewal"}
        )
        result = response.json()
    except Exception as e:
        logger.error(f"Subscription renewal failed: {e}")
        raise HTTPException(status_code=503, detail="Subscription renewal failed")
    
    return {
        "subscription_id": f"sub_{payment.customer_id}",
        "status": "renewed",
        "next_billing_date": "2024-02-15",
        "amount": payment.amount
    }


@app.get("/api/v1/transactions/{customer_id}")
async def get_transactions(customer_id: str):
    """Get transaction history — read-only, no resilience issues."""
    return {
        "customer_id": customer_id,
        "transactions": [
            {"id": "txn_001", "amount": 29.99, "status": "completed"},
            {"id": "txn_002", "amount": 49.99, "status": "completed"}
        ]
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
