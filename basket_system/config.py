"""Application configuration loaded from ``config.ini``."""
from __future__ import annotations

import configparser
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_FILE = PROJECT_ROOT / "config.ini"


@dataclass(frozen=True)
class AppConfig:
    """Immutable settings object shared by every component."""

    dataset_path: Path
    database_path: Path
    cleaned_csv_path: Path
    output_dir: Path
    log_file: Path
    date_format: str = "%d-%m-%Y"
    duplicate_strategy: str = "aggregate"
    top_n: int = 10
    min_pair_support: int = 10
    recommendation_k: int = 5

    @classmethod
    def load(cls, config_file: Path | str = DEFAULT_CONFIG_FILE) -> "AppConfig":
        """Read an INI file; relative paths are resolved against the project root."""
        config_file = Path(config_file)
        parser = configparser.ConfigParser()
        if not parser.read(config_file, encoding="utf-8"):
            raise FileNotFoundError(f"Configuration file not found: {config_file}")
        root = config_file.resolve().parent

        def path(key: str) -> Path:
            return (root / parser.get("paths", key)).resolve()

        strategy = parser.get("cleaning", "duplicate_strategy", fallback="aggregate").strip().lower()
        if strategy not in {"aggregate", "drop"}:
            raise ValueError("duplicate_strategy must be 'aggregate' or 'drop'")

        return cls(
            dataset_path=path("dataset"),
            database_path=path("database"),
            cleaned_csv_path=path("cleaned_csv"),
            output_dir=path("output_dir"),
            log_file=path("log_file"),
            date_format=parser.get("cleaning", "date_format", fallback="%d-%m-%Y", raw=True),
            duplicate_strategy=strategy,
            top_n=parser.getint("analytics", "top_n", fallback=10),
            min_pair_support=parser.getint("analytics", "min_pair_support", fallback=10),
            recommendation_k=parser.getint("analytics", "recommendation_k", fallback=5),
        )
