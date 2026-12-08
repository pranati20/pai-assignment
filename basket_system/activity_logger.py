"""User-activity and error logging."""
from __future__ import annotations

import logging
from pathlib import Path


class ActivityLogger:
    """Thin wrapper around :mod:`logging` that writes to a rotating-free text log.

    Every component receives the same logger instance, so all user actions
    (loads, queries, CRUD changes, exports) end up in one audit trail.
    """

    FORMAT = "%(asctime)s | %(levelname)-7s | %(message)s"

    def __init__(self, log_file: Path | str, name: str = "basket_system") -> None:
        self.log_file = Path(log_file)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        self._logger = logging.getLogger(f"{name}:{self.log_file}")
        self._logger.setLevel(logging.INFO)
        self._logger.propagate = False
        if not self._logger.handlers:  # avoid duplicate handlers on Streamlit reruns
            handler = logging.FileHandler(self.log_file, encoding="utf-8")
            handler.setFormatter(logging.Formatter(self.FORMAT, "%Y-%m-%d %H:%M:%S"))
            self._logger.addHandler(handler)

    def info(self, message: str) -> None:
        self._logger.info(message)

    def warning(self, message: str) -> None:
        self._logger.warning(message)

    def error(self, message: str) -> None:
        self._logger.error(message)

    def close(self) -> None:
        """Release the log file (needed before deleting it, e.g. in tests on Windows)."""
        for handler in list(self._logger.handlers):
            handler.close()
            self._logger.removeHandler(handler)

    def recent(self, n: int = 50) -> list[str]:
        """Return the last *n* log lines (newest last)."""
        if not self.log_file.exists():
            return []
        lines = self.log_file.read_text(encoding="utf-8").splitlines()
        return lines[-n:]
