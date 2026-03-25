"""
PHOENIX Sample App — Notification Service (Downstream Dependency)
Sends notifications to customers.
"""
from fastapi import FastAPI
from pydantic import BaseModel
import logging
import asyncio
import random

app = FastAPI(title="Notification Service", version="1.0.0")
logger = logging.getLogger("notification-service")
logging.basicConfig(level=logging.INFO)


class NotificationRequest(BaseModel):
    customer_id: str
    type: str
    amount: float = 0
    transaction_id: str = ""


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "notification-service"}


@app.post("/send")
async def send_notification(request: NotificationRequest):
    """Send a notification — normally reliable."""
    logger.info(f"Sending {request.type} notification to {request.customer_id}")
    
    # Simulate processing
    await asyncio.sleep(0.02 + random.uniform(0, 0.05))
    
    return {
        "notification_id": f"notif_{request.customer_id}_{request.type}",
        "status": "sent",
        "channel": "email"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
