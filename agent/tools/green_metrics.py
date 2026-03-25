"""
PHOENIX Tool: Green Metrics
Calculates estimated compute savings from resilience fixes.
"""
import logging
from dataclasses import dataclass
from typing import Dict, Any

logger = logging.getLogger("phoenix.tools.green_metrics")


@dataclass
class GreenImpact:
    """Green impact estimation for a resilience fix."""
    wasted_compute_before_cpu_seconds: float
    wasted_compute_after_cpu_seconds: float
    reduction_percentage: float
    daily_energy_savings_kwh: float
    annual_co2_savings_kg: float
    annual_co2_savings_equivalent: str

    def to_markdown(self) -> str:
        return f"""### 🌱 Green Impact Estimate

| Metric | Value |
|--------|-------|
| Wasted compute (current, degraded) | ~{self.wasted_compute_before_cpu_seconds:,.0f} CPU-seconds/day |
| Wasted compute (after fix) | ~{self.wasted_compute_after_cpu_seconds:,.0f} CPU-seconds/day |
| Reduction | **{self.reduction_percentage:.0f}%** |
| Estimated energy saved | ~{self.daily_energy_savings_kwh:.1f} kWh/day |
| CO₂ avoided (annual) | ~{self.annual_co2_savings_kg:.0f} kg CO₂/year |

*Assumptions: {self._assumptions()}*
*{self.annual_co2_savings_equivalent}*"""

    def _assumptions(self) -> str:
        return "Based on configured daily request volume, avg CPU/request, grid carbon intensity"


# CPU energy factors (Watts per CPU-second)
CPU_ENERGY_FACTOR_WATTS = 150  # Average server CPU power draw
SECONDS_PER_HOUR = 3600
WATTS_TO_KWH = 1 / 1000


class GreenMetricsTool:
    """Calculates sustainability impact of resilience fixes."""
    
    def calculate_impact(
        self,
        error_rate_before: float,
        error_rate_after: float,
        daily_request_volume: int = 50000,
        avg_request_cpu_ms: float = 12,
        retry_multiplier: float = 3.0,
        grid_carbon_intensity: float = 475,
        config: Dict[str, Any] = None
    ) -> GreenImpact:
        """
        Calculate green impact of a resilience fix.

        Args:
            error_rate_before: Error rate before fix (0.0-1.0)
            error_rate_after: Error rate after fix (0.0-1.0)
            daily_request_volume: Requests per day
            avg_request_cpu_ms: Average CPU time per request in ms
            retry_multiplier: How many retries happen on failure
            grid_carbon_intensity: gCO2/kWh for the region
            config: Override from .gitlab-phoenix.yml
        """
        if config:
            gm = config.get("green_metrics", {})
            daily_request_volume = gm.get("daily_request_volume", daily_request_volume)
            avg_request_cpu_ms = gm.get("avg_request_cpu_ms", avg_request_cpu_ms)
            grid_carbon_intensity = gm.get("grid_carbon_intensity_gco2_per_kwh", grid_carbon_intensity)

        avg_cpu_s = avg_request_cpu_ms / 1000

        # Wasted compute = failed requests × CPU time × retries
        wasted_before = (error_rate_before * daily_request_volume * avg_cpu_s * retry_multiplier)
        # After fix: circuit breaker = near-zero CPU on fail-fast
        wasted_after = (error_rate_after * daily_request_volume * avg_cpu_s * 0.1)

        reduction = ((wasted_before - wasted_after) / wasted_before * 100) if wasted_before > 0 else 0

        # Energy: CPU-seconds → kWh
        saved_cpu_seconds = wasted_before - wasted_after
        saved_kwh = (saved_cpu_seconds * CPU_ENERGY_FACTOR_WATTS) / (SECONDS_PER_HOUR * 1000)

        # CO2: kWh × grid intensity
        daily_co2_g = saved_kwh * grid_carbon_intensity
        annual_co2_kg = (daily_co2_g * 365) / 1000

        # Human-readable equivalent (1 kg CO2 ≈ 6.3 km driving)
        km_equivalent = annual_co2_kg * 6.3
        equivalent = f"Over 1 year: ~{annual_co2_kg:.0f} kg CO₂ avoided (≈ driving {km_equivalent:.0f} km)"

        return GreenImpact(
            wasted_compute_before_cpu_seconds=wasted_before,
            wasted_compute_after_cpu_seconds=wasted_after,
            reduction_percentage=reduction,
            daily_energy_savings_kwh=saved_kwh,
            annual_co2_savings_kg=annual_co2_kg,
            annual_co2_savings_equivalent=equivalent
        )
