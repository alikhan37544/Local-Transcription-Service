import time
import logging
from typing import Optional
from collections import defaultdict

logger = logging.getLogger(__name__)


class RecoveryManager:
    def __init__(self, max_attempts: int = 3, cooldown_sec: int = 30):
        self.max_attempts = max_attempts
        self.cooldown_sec = cooldown_sec
        self._task_attempts: dict[str, list[float]] = defaultdict(list)
        self._task_success: set[str] = set()
        self._last_restart: Optional[float] = None

    def record_attempt(self, task_id: str):
        self._task_attempts[task_id].append(time.time())

    def get_attempt_count(self, task_id: str) -> int:
        return len(self._task_attempts.get(task_id, []))

    def get_remaining_attempts(self, task_id: str) -> int:
        return max(0, self.max_attempts - self.get_attempt_count(task_id))

    def can_retry(self, task_id: str) -> bool:
        attempts = self._task_attempts.get(task_id, [])
        return len(attempts) < self.max_attempts

    def mark_success(self, task_id: str):
        self._task_success.add(task_id)
        self._task_attempts.pop(task_id, None)

    def is_in_cooldown(self) -> bool:
        if self._last_restart is None:
            return False
        return (time.time() - self._last_restart) < self.cooldown_sec

    def record_restart(self):
        self._last_restart = time.time()
        logger.info(
            "restart_recorded",
            cooldown_ends_in_sec=self.cooldown_sec,
        )

    def should_circuit_break(self) -> bool:
        now = time.time()
        recent_failures = sum(
            1
            for attempts in self._task_attempts.values()
            for t in attempts
            if now - t < 300
        )

        if recent_failures > self.max_attempts * 5:
            logger.critical(
                "circuit_breaker_triggered",
                recent_failures=recent_failures,
                window_sec=300,
            )
            return True

        return False

    def get_stats(self) -> dict:
        return {
            "total_tracked_tasks": len(self._task_attempts),
            "successful_tasks": len(self._task_success),
            "in_cooldown": self.is_in_cooldown(),
            "circuit_breaker_active": self.should_circuit_break(),
        }
