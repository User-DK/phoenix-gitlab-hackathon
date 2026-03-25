"""
PHOENIX Sample App — Payment Gateway (Downstream Dependency)
Simulates a third-party payment processor.
"""
from fastapi import FastAPI
from pydantic import BaseModel
import uuid
import random
import asyncio
import logging

app = FastAPI(title="Payment Gateway", version="1.0.0")
logger = logging.getLogger("payment-gateway")
logging.basicConfig(level=logging.INFO)


class ChargeRequest(BaseModel):
    customer_id: str
    amount: float
    currency: str = "USD"
    payment_method: str = "card"
    type: str = "one_time"


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "payment-gateway"}


@app.post("/charge")
async def charge(request: ChargeRequest):
    """Process a charge — normally responds in ~100ms."""
    logger.info(f"Processing charge: {request.amount} {request.currency}")
    
    # Simulate normal processing time
    await asyncio.sleep(0.05 + random.uniform(0, 0.1))
    
    transaction_id = f"txn_{uuid.uuid4().hex[:12]}"
    
    return {
        "transaction_id": transaction_id,
        "status": "approved",
        "amount": request.amount,
        "currency": request.currency,
        "processor": "stripe_demo"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
