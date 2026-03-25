# import logging
logger = logging.getLogger(__name__)

async def checkout(*args, **kwargs):
    """PHOENIX-hardened: graceful degradation — non-critical failures don't cascade."""
    try:
        return await _original_checkout(*args, **kwargs)
    except Exception as e:
        logger.warning(
            f"Non-critical service call failed (graceful degradation active): {e}",
            extra={"function": "checkout"}
        )
        return {"status": "pending"}  # Fail gracefully instead of cascading