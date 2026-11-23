"""Data loader module for Unified Network Intelligence & Action Engine.

Enforces:
- Hard Rule 1: Hidden truth dataset is strictly for evaluation and never loaded or referenced here.
- Hard Rule 2: Live tickets hold out resolution columns in platform view.
- Hard Rule 3: History tickets only for initial statistics and knowledge base.
"""

from pathlib import Path
from typing import Optional
import os
import pandas as pd
import numpy as np

# Held-out columns for live tickets that must be blanked in platform view
HELD_OUT_LIVE_COLUMNS = [
    "resolved_by",
    "attempts",
    "fix_id",
    "fix_name",
    "parameters_changed",
    "root_cause",
    "outcome",
    "response_minutes",
    "resolution_minutes",
    "closed_at",
    "engineer_notes",
]


def get_data_dir(custom_path: Optional[str | Path] = None) -> Path:
    """Resolve data directory path."""
    if custom_path:
        return Path(custom_path)
    env_dir = os.environ.get("DATA_DIR")
    if env_dir:
        return Path(env_dir)
    return Path(__file__).resolve().parent.parent / "data"


def load_cells(data_dir: Optional[str | Path] = None) -> pd.DataFrame:
    """Load cooper_cells.csv."""
    path = get_data_dir(data_dir) / "cooper_cells.csv"
    return pd.read_csv(path)


def load_customers(data_dir: Optional[str | Path] = None) -> pd.DataFrame:
    """Load cooper_customers.csv."""
    path = get_data_dir(data_dir) / "cooper_customers.csv"
    return pd.read_csv(path)


def load_kpi_hourly(data_dir: Optional[str | Path] = None) -> pd.DataFrame:
    """Load cooper_kpi_hourly.csv."""
    path = get_data_dir(data_dir) / "cooper_kpi_hourly.csv"
    df = pd.read_csv(path)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df


def load_incidents(data_dir: Optional[str | Path] = None) -> pd.DataFrame:
    """Load incidents_final.csv."""
    path = get_data_dir(data_dir) / "incidents_final.csv"
    df = pd.read_csv(path)
    df["start_time"] = pd.to_datetime(df["start_time"])
    df["end_time"] = pd.to_datetime(df["end_time"])
    return df


def load_engineers(data_dir: Optional[str | Path] = None) -> pd.DataFrame:
    """Load engineers.csv."""
    path = get_data_dir(data_dir) / "engineers.csv"
    return pd.read_csv(path)


def load_fix_catalogue(data_dir: Optional[str | Path] = None) -> pd.DataFrame:
    """Load fix_catalogue.csv."""
    path = get_data_dir(data_dir) / "fix_catalogue.csv"
    return pd.read_csv(path)


def load_complaints(data_dir: Optional[str | Path] = None) -> pd.DataFrame:
    """Load complaints.csv."""
    path = get_data_dir(data_dir) / "complaints.csv"
    df = pd.read_csv(path)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df


def get_platform_tickets_view(df: pd.DataFrame) -> pd.DataFrame:
    """Return platform view of tickets dataframe.

    Blanks held-out outcome and resolution columns for tickets with status == 'live'.
    """
    view = df.copy()
    live_mask = view["status"] == "live"
    for col in HELD_OUT_LIVE_COLUMNS:
        if col in view.columns:
            view.loc[live_mask, col] = np.nan
    return view


def load_tickets(
    data_dir: Optional[str | Path] = None,
    platform_view: bool = True,
) -> pd.DataFrame:
    """Load tickets_final.csv.

    By default, returns the platform view where status == 'live' has resolution
    and outcome columns blanked to prevent target leakage (Hard Rule 2).
    """
    path = get_data_dir(data_dir) / "tickets_final.csv"
    df = pd.read_csv(path)
    df["opened_at"] = pd.to_datetime(df["opened_at"])
    df["closed_at"] = pd.to_datetime(df["closed_at"])

    if platform_view:
        df = get_platform_tickets_view(df)

    return df


class DataLoader:
    """Cached container for engine datasets."""

    def __init__(self, data_dir: Optional[str | Path] = None):
        self.data_dir = get_data_dir(data_dir)
        self._cells: Optional[pd.DataFrame] = None
        self._customers: Optional[pd.DataFrame] = None
        self._kpis: Optional[pd.DataFrame] = None
        self._incidents: Optional[pd.DataFrame] = None
        self._engineers: Optional[pd.DataFrame] = None
        self._fixes: Optional[pd.DataFrame] = None
        self._tickets: Optional[pd.DataFrame] = None
        self._complaints: Optional[pd.DataFrame] = None

    @property
    def cells(self) -> pd.DataFrame:
        if self._cells is None:
            self._cells = load_cells(self.data_dir)
        return self._cells

    @property
    def customers(self) -> pd.DataFrame:
        if self._customers is None:
            self._customers = load_customers(self.data_dir)
        return self._customers

    @property
    def kpi_hourly(self) -> pd.DataFrame:
        if self._kpis is None:
            self._kpis = load_kpi_hourly(self.data_dir)
        return self._kpis

    @property
    def incidents(self) -> pd.DataFrame:
        if self._incidents is None:
            self._incidents = load_incidents(self.data_dir)
        return self._incidents

    @property
    def engineers(self) -> pd.DataFrame:
        if self._engineers is None:
            self._engineers = load_engineers(self.data_dir)
        return self._engineers

    @property
    def fix_catalogue(self) -> pd.DataFrame:
        if self._fixes is None:
            self._fixes = load_fix_catalogue(self.data_dir)
        return self._fixes

    @property
    def complaints(self) -> pd.DataFrame:
        if self._complaints is None:
            self._complaints = load_complaints(self.data_dir)
        return self._complaints

    @property
    def tickets(self) -> pd.DataFrame:
        if self._tickets is None:
            self._tickets = load_tickets(self.data_dir, platform_view=True)
        return self._tickets
