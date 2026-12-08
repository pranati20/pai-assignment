"""Facade that wires every component together (composition root)."""
from __future__ import annotations

from pathlib import Path
from typing import IO

import pandas as pd

from .activity_logger import ActivityLogger
from .algorithms import AlgorithmService
from .basket_analytics import BasketAnalytics
from .basket_repository import BasketRepository
from .config import AppConfig
from .data_cleaner import CleaningReport, DataCleaner
from .data_loader import DataLoader
from .database_manager import DatabaseManager
from .report_exporter import ReportExporter
from .visualisation import VisualisationService


class BasketSystem:
    """Single entry point used by the dashboard, scripts and tests.

    Each collaborator has one responsibility; this class only coordinates them.
    """

    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.logger = ActivityLogger(config.log_file)
        self.loader = DataLoader(self.logger)
        self.cleaner = DataCleaner(config.date_format, config.duplicate_strategy, self.logger)
        self.db = DatabaseManager(config.database_path, self.logger)
        self.repo = BasketRepository(self.db, self.logger)
        self.exporter = ReportExporter(config.output_dir, self.logger)
        self.charts = VisualisationService(config.output_dir / "charts")
        self.raw: pd.DataFrame | None = None
        self.clean: pd.DataFrame | None = None
        self.cleaning_report: CleaningReport | None = None

    @classmethod
    def from_config_file(cls, path: Path | str | None = None) -> "BasketSystem":
        return cls(AppConfig.load(path) if path else AppConfig.load())

    # ---------------------------------------------------------------- pipeline
    def import_dataset(self, source: Path | str | IO | None = None) -> CleaningReport:
        """Load -> validate -> clean -> save cleaned CSV -> (re)build database."""
        source = source if source is not None else self.config.dataset_path
        self.raw = self.loader.load(source)
        self.clean = self.cleaner.clean(self.raw)
        self.cleaning_report = self.cleaner.report
        self.config.cleaned_csv_path.parent.mkdir(parents=True, exist_ok=True)
        self.clean.assign(date=self.clean["date"].dt.strftime("%Y-%m-%d")).to_csv(
            self.config.cleaned_csv_path, index=False)
        self.db.load_clean_data(self.clean)
        return self.cleaning_report

    def ensure_database(self) -> None:
        """Build the database on first run; reuse it (and any CRUD edits) afterwards."""
        if not self.db.is_populated():
            self.import_dataset()

    def close(self) -> None:
        self.logger.close()

    # ------------------------------------------------- services on current data
    def analytics(self, lines: pd.DataFrame | None = None) -> BasketAnalytics:
        return BasketAnalytics(self.repo.all_lines() if lines is None else lines)

    def algorithms(self) -> AlgorithmService:
        return AlgorithmService(self.repo.baskets())
