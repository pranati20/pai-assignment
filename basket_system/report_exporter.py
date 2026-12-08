"""Exporting DataFrames and multi-sheet reports to CSV / Excel."""
from __future__ import annotations

import io
import re
from datetime import datetime
from pathlib import Path

import pandas as pd

from .activity_logger import ActivityLogger


class ReportExporter:
    def __init__(self, output_dir: Path | str, logger: ActivityLogger | None = None) -> None:
        self.output_dir = Path(output_dir)
        self.logger = logger

    @staticmethod
    def _safe_name(name: str) -> str:
        return re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_") or "export"

    def _path(self, name: str, ext: str, timestamp: bool) -> Path:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        stem = self._safe_name(name)
        if timestamp:
            stem += datetime.now().strftime("_%Y%m%d_%H%M%S")
        return self.output_dir / f"{stem}.{ext}"

    # ------------------------------------------------------------- to disk
    def to_csv(self, df: pd.DataFrame, name: str, timestamp: bool = True) -> Path:
        path = self._path(name, "csv", timestamp)
        df.to_csv(path, index=False)
        if self.logger:
            self.logger.info(f"EXPORT CSV {path.name} ({len(df)} rows)")
        return path

    def to_excel(self, sheets: dict[str, pd.DataFrame], name: str, timestamp: bool = True) -> Path:
        path = self._path(name, "xlsx", timestamp)
        path.write_bytes(self.excel_bytes(sheets))
        if self.logger:
            self.logger.info(f"EXPORT Excel {path.name} ({len(sheets)} sheets)")
        return path

    # ----------------------------------------------- in memory (for downloads)
    @staticmethod
    def csv_bytes(df: pd.DataFrame) -> bytes:
        return df.to_csv(index=False).encode("utf-8")

    @staticmethod
    def excel_bytes(sheets: dict[str, pd.DataFrame]) -> bytes:
        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            for sheet, df in sheets.items():
                # Excel sheet names: max 31 chars, no []:*?/\
                safe = re.sub(r"[\[\]:*?/\\]", "", sheet)[:31] or "Sheet"
                df.to_excel(writer, sheet_name=safe, index=False)
        return buffer.getvalue()
