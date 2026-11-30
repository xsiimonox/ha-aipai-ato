"""Top-up guard: detects too frequent top-ups (stuck sensor, leak, ...).

The firmware only offers its own fault state (isrun=2) with unknown, fixed
thresholds. This guard watches the daily top-up counter reported by the
device and trips when a configurable limit per hour or per day is exceeded.
Once tripped it stays tripped (latched) until reset.
"""

from __future__ import annotations

import time
from collections import deque


class TopupGuard:
    def __init__(self, max_per_hour: int, max_per_day: int) -> None:
        self.max_per_hour = max_per_hour  # 0 = disabled
        self.max_per_day = max_per_day  # 0 = disabled
        self._last_count: int | None = None
        self._events: deque[tuple[float, int]] = deque()  # (monotonic time, n)
        self.tripped = False
        self.reason: str | None = None
        self.tripped_value: int | None = None
        # day limit acknowledged by a reset -> ignore until the counter resets
        self._day_acked = False

    def last_hour(self, now: float | None = None) -> int:
        now = time.monotonic() if now is None else now
        while self._events and now - self._events[0][0] > 3600:
            self._events.popleft()
        return sum(n for _, n in self._events)

    def observe(self, count_today: int | None, now: float | None = None) -> bool:
        """Feed the current daily counter. Returns True if the guard just tripped."""
        if count_today is None:
            return False
        now = time.monotonic() if now is None else now
        if self._last_count is not None:
            if count_today >= self._last_count:
                delta = count_today - self._last_count
            else:  # counter reset at midnight
                delta = count_today
                self._day_acked = False
            if delta > 0:
                self._events.append((now, delta))
        self._last_count = count_today

        if self.tripped:
            return False
        per_hour = self.last_hour(now)
        if self.max_per_hour and per_hour > self.max_per_hour:
            self._trip("per_hour", per_hour)
            return True
        if self.max_per_day and count_today > self.max_per_day and not self._day_acked:
            self._trip("per_day", count_today)
            return True
        return False

    def _trip(self, reason: str, value: int) -> None:
        self.tripped = True
        self.reason = reason
        self.tripped_value = value

    def reset(self) -> None:
        """Clear the latch. The hourly window is cleared too, so it does not
        trip again immediately on the same top-ups."""
        self._day_acked = self.day_limit_exceeded
        self.tripped = False
        self.reason = None
        self.tripped_value = None
        self._events.clear()

    @property
    def day_limit_exceeded(self) -> bool:
        return bool(
            self.max_per_day and self._last_count is not None
            and self._last_count > self.max_per_day
        )
