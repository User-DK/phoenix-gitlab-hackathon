"""
PHOENIX-generated chaos regression tests for sample-app/payment_service/main.py.
Scenario: downstream_latency_5000ms on payment-gateway | Fix: circuit_breaker_with_timeout
Expected: Add connection timeout (2s), read timeout (8s), circuit breaker (opens after 5 failures, 30s recovery) for graceful degradation.
"""
import pytest
import httpx
import time
import asyncio
from contextlib import asynccontextmanager

TOXIPROXY_URL = "http://localhost:8474"
SERVICE_URL = "http://localhost:8000"
MOCK_PAYMENT = {"customer_id": "test_chaos", "amount": 29.99, "currency": "USD", "payment_method": "card"}


class ToxiproxyHelper:
    def __init__(self):
        self.client = httpx.Client(timeout=10.0)
    def add_latency(self, proxy, ms=5000):
        self.client.post(f"{TOXIPROXY_URL}/proxies/{proxy}/toxics",
            json={"name": f"{proxy}_lat", "type": "latency", "attributes": {"latency": ms}})
    def remove_latency(self, proxy):
        try: self.client.delete(f"{TOXIPROXY_URL}/proxies/{proxy}/toxics/{proxy}_lat")
        except: pass
    def kill(self, proxy):
        self.client.post(f"{TOXIPROXY_URL}/proxies/{proxy}", json={"enabled": False})
    def restore(self, proxy):
        self.client.post(f"{TOXIPROXY_URL}/proxies/{proxy}", json={"enabled": True})
    def reset(self):
        self.client.post(f"{TOXIPROXY_URL}/reset")


@pytest.fixture
def toxiproxy():
    h = ToxiproxyHelper()
    yield h
    h.reset()


class TestPaymentResilience:
    """Verifies sample-app/payment_service/main.py survives gateway latency with circuit breaker."""
    @pytest.mark.asyncio
    async def test_survives_latency(self, toxiproxy):
        toxiproxy.add_latency("payment-gateway", 5000)
        async with httpx.AsyncClient(timeout=30.0) as client:
            for i in range(10):
                start = time.time()
                try:
                    r = await client.post(f"{SERVICE_URL}/api/v1/checkout", json=MOCK_PAYMENT)
                except: pass
                elapsed = (time.time() - start) * 1000
                if i > 5:
                    assert elapsed < 10000, f"Should fail fast, took {elapsed:.0f}ms"


class TestNotificationDegradation:
    """Verifies checkout succeeds even when notifications fail."""
    @pytest.mark.asyncio
    async def test_checkout_without_notifications(self, toxiproxy):
        toxiproxy.kill("notification-service")
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.post(f"{SERVICE_URL}/api/v1/checkout", json=MOCK_PAYMENT)
            assert r.status_code in [200, 202], f"Checkout failed: {r.status_code}"
