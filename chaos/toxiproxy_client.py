"""
PHOENIX Toxiproxy Client
Wraps the Toxiproxy REST API for chaos injection.
Toxiproxy runs as a Docker container — zero cloud cost.
"""
import httpx
import logging
from typing import Optional
from dataclasses import dataclass, field

logger = logging.getLogger("phoenix.chaos.toxiproxy")

DEFAULT_TOXIPROXY_URL = "http://localhost:8474"


@dataclass
class ToxicConfig:
    """Configuration for a Toxiproxy toxic (chaos scenario)."""
    name: str
    type: str  # "latency", "timeout", "slicer", "bandwidth", "limit_data"
    stream: str = "downstream"  # "upstream" or "downstream"
    toxicity: float = 1.0  # Probability 0.0-1.0
    attributes: dict = field(default_factory=dict)


class ToxiproxyClient:
    """Client for Toxiproxy REST API — manages proxies and toxics for chaos injection."""
    
    def __init__(self, base_url: str = DEFAULT_TOXIPROXY_URL):
        self.base_url = base_url.rstrip("/")
        self.client = httpx.Client(timeout=10.0)
    
    # === Proxy Management ===
    
    def list_proxies(self) -> dict:
        """List all configured proxies."""
        response = self.client.get(f"{self.base_url}/proxies")
        response.raise_for_status()
        return response.json()
    
    def get_proxy(self, name: str) -> dict:
        """Get details of a specific proxy."""
        response = self.client.get(f"{self.base_url}/proxies/{name}")
        response.raise_for_status()
        return response.json()
    
    def create_proxy(self, name: str, listen: str, upstream: str, enabled: bool = True) -> dict:
        """Create a new proxy route."""
        response = self.client.post(
            f"{self.base_url}/proxies",
            json={
                "name": name,
                "listen": listen,
                "upstream": upstream,
                "enabled": enabled
            }
        )
        response.raise_for_status()
        logger.info(f"Created proxy: {name} ({listen} -> {upstream})")
        return response.json()
    
    def delete_proxy(self, name: str) -> None:
        """Delete a proxy."""
        response = self.client.delete(f"{self.base_url}/proxies/{name}")
        response.raise_for_status()
        logger.info(f"Deleted proxy: {name}")
    
    def toggle_proxy(self, name: str, enabled: bool) -> dict:
        """Enable or disable a proxy (simulate service kill)."""
        response = self.client.post(
            f"{self.base_url}/proxies/{name}",
            json={"enabled": enabled}
        )
        response.raise_for_status()
        state = "enabled" if enabled else "disabled"
        logger.info(f"Proxy {name} {state}")
        return response.json()
    
    # === Toxic Management (Chaos Scenarios) ===
    
    def add_toxic(self, proxy_name: str, toxic: ToxicConfig) -> dict:
        """Add a toxic to a proxy (inject chaos)."""
        response = self.client.post(
            f"{self.base_url}/proxies/{proxy_name}/toxics",
            json={
                "name": toxic.name,
                "type": toxic.type,
                "stream": toxic.stream,
                "toxicity": toxic.toxicity,
                "attributes": toxic.attributes
            }
        )
        response.raise_for_status()
        logger.info(f"Added toxic '{toxic.name}' ({toxic.type}) to proxy '{proxy_name}'")
        return response.json()
    
    def remove_toxic(self, proxy_name: str, toxic_name: str) -> None:
        """Remove a toxic from a proxy (stop chaos)."""
        response = self.client.delete(
            f"{self.base_url}/proxies/{proxy_name}/toxics/{toxic_name}"
        )
        response.raise_for_status()
        logger.info(f"Removed toxic '{toxic_name}' from proxy '{proxy_name}'")
    
    def list_toxics(self, proxy_name: str) -> list:
        """List all toxics on a proxy."""
        proxy = self.get_proxy(proxy_name)
        return proxy.get("toxics", [])
    
    # === High-Level Chaos Scenarios ===
    
    def inject_latency(
        self,
        proxy_name: str,
        latency_ms: int = 5000,
        jitter_ms: int = 500,
        toxicity: float = 1.0
    ) -> dict:
        """Inject latency on a proxy — simulates slow downstream."""
        toxic = ToxicConfig(
            name=f"{proxy_name}_latency",
            type="latency",
            toxicity=toxicity,
            attributes={"latency": latency_ms, "jitter": jitter_ms}
        )
        return self.add_toxic(proxy_name, toxic)
    
    def inject_timeout(
        self,
        proxy_name: str,
        timeout_ms: int = 0
    ) -> dict:
        """Inject timeout (close connection after delay) — simulates hung connection."""
        toxic = ToxicConfig(
            name=f"{proxy_name}_timeout",
            type="timeout",
            attributes={"timeout": timeout_ms}
        )
        return self.add_toxic(proxy_name, toxic)
    
    def inject_service_kill(self, proxy_name: str) -> dict:
        """Disable the proxy entirely — simulates service down."""
        return self.toggle_proxy(proxy_name, enabled=False)
    
    def restore_service(self, proxy_name: str) -> dict:
        """Re-enable the proxy — end service kill scenario."""
        return self.toggle_proxy(proxy_name, enabled=True)
    
    def inject_intermittent_errors(
        self,
        proxy_name: str,
        error_rate: float = 0.3
    ) -> dict:
        """Inject data limit to simulate errors on a fraction of requests."""
        toxic = ToxicConfig(
            name=f"{proxy_name}_intermittent",
            type="limit_data",
            toxicity=error_rate,
            attributes={"bytes": 1}  # Truncate response to 1 byte = error
        )
        return self.add_toxic(proxy_name, toxic)
    
    def clear_all_toxics(self, proxy_name: str) -> None:
        """Remove all toxics from a proxy — restore normal operation."""
        toxics = self.list_toxics(proxy_name)
        for toxic in toxics:
            self.remove_toxic(proxy_name, toxic["name"])
        logger.info(f"Cleared all toxics from proxy '{proxy_name}'")
    
    def reset(self) -> None:
        """Reset Toxiproxy — remove all toxics from all proxies."""
        response = self.client.post(f"{self.base_url}/reset")
        response.raise_for_status()
        logger.info("Toxiproxy reset — all toxics cleared")
    
    def close(self):
        """Close the HTTP client."""
        self.client.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, *args):
        self.close()
