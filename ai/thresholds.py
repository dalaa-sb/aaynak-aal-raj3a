"""
Detection thresholds set by an admin on the Settings page.

The AI module starts with the defaults in ai_config and asks the backend for the
saved values every REFRESH_SECONDS. If the backend can't be reached, it keeps
the last values it had.
"""
import time

import aiohttp

from ai.ai_config import (
    API_URL, INTERNAL_API_KEY, QUEUE_CRITICAL, QUEUE_WARNING,
    SUSPICIOUS_LOITER_MINUTES, YOLO_CONFIDENCE,
)

REFRESH_SECONDS = 30


class Thresholds:
    def __init__(self):
        self.confidence = YOLO_CONFIDENCE
        self.queue_warning = QUEUE_WARNING
        self.queue_critical = QUEUE_CRITICAL
        self.loiter_minutes = SUSPICIOUS_LOITER_MINUTES
        self._next_refresh = 0.0

    async def refresh(self, session: aiohttp.ClientSession):
        if time.monotonic() < self._next_refresh:
            return
        self._next_refresh = time.monotonic() + REFRESH_SECONDS
        try:
            async with session.get(
                f"{API_URL}/api/settings/detection",
                headers={"X-Internal-Auth": INTERNAL_API_KEY},
            ) as resp:
                resp.raise_for_status()
                saved = await resp.json()
        except (aiohttp.ClientError, TimeoutError) as e:
            print(f"⚠️ Could not load thresholds, keeping the current ones: {e}")
            return
        self.confidence = saved["confidence_threshold"]
        self.queue_warning = saved["queue_warning"]
        self.queue_critical = saved["queue_critical"]
        self.loiter_minutes = saved["loiter_minutes"]
