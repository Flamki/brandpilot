from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

logger = logging.getLogger(__name__)


class IntervalScheduler:
    def __init__(self, interval_seconds: int, job: Callable[[], None]) -> None:
        self.interval_seconds = interval_seconds
        self.job = job
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        logger.info("Interval scheduler started with interval=%ss", self.interval_seconds)

    def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                self.job()
            except Exception:  # noqa: BLE001
                logger.exception("Scheduled BrandPilot run failed")
            self._stop_event.wait(self.interval_seconds)

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)
        logger.info("Interval scheduler stopped")
