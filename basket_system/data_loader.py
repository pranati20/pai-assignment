"""Loading the raw CSV and validating its structure."""
from __future__ import annotations

from pathlib import Path
from typing import IO

import pandas as pd

from .activity_logger import ActivityLogger


class DataValidationError(Exception):
    """Raised when the input file does not have the expected structure."""


class DataLoader:
    """Reads the supermarket basket CSV and checks the required columns exist."""

    REQUIRED_COLUMNS = ("Member_number", "Date", "itemDescription")

    def __init__(self, logger: ActivityLogger | None = None) -> None:
        self.logger = logger

    def load(self, source: Path | str | IO) -> pd.DataFrame:
        """Load a CSV from a path or file-like object (e.g. a Streamlit upload).

        Everything is read as text so that cleaning, not parsing, decides what
        counts as an invalid value.
        """
        try:
            df = pd.read_csv(source, dtype=str, keep_default_na=True)
        except FileNotFoundError:
            raise
        except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError) as exc:
            raise DataValidationError(f"Could not read CSV: {exc}") from exc

        df.columns = [str(c).strip() for c in df.columns]
        self.validate_columns(df)
        if self.logger:
            self.logger.info(f"Loaded {len(df):,} raw rows from {getattr(source, 'name', source)}")
        return df

    def validate_columns(self, df: pd.DataFrame) -> None:
        missing = [c for c in self.REQUIRED_COLUMNS if c not in df.columns]
        if missing:
            raise DataValidationError(
                f"Missing required column(s): {', '.join(missing)}. "
                f"Found: {', '.join(map(str, df.columns))}"
            )
