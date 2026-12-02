"""Parquet tables partitioned by date, queried with DuckDB (a local stand-in for Athena)."""

import shutil
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pandas as pd

# table -> (date column it's partitioned on, partition directory prefix)
PARTITIONS = {
    "costrev": ("date", "dt"),
    "revenue_revisions": ("load_date", "load_dt"),
    "trends": ("date", "dt"),
    "_truth": ("date", "dt"),
}


def write(root: Path, table: str, df: pd.DataFrame) -> None:
    """Write one file per partition, replacing partitions that already exist."""
    col, prefix = PARTITIONS[table]
    for value, part in df.groupby(col):
        path = root / table / f"{prefix}={value}"
        shutil.rmtree(path, ignore_errors=True)
        path.mkdir(parents=True)
        part.to_parquet(path / "part-0.parquet", index=False)


def read(root: Path, table: str, start: date, end: date) -> pd.DataFrame:
    """Rows whose partition date is in [start, end)."""
    col, _ = PARTITIONS[table]
    files = (root / table / "*" / "*.parquet").as_posix()
    query = f"SELECT * FROM read_parquet('{files}') WHERE {col} >= ? AND {col} < ? ORDER BY ALL"
    return duckdb.execute(query, [start, end]).df()


def latest_date(root: Path, table: str = "costrev") -> date | None:
    """The newest partition date of a table, or None if it has no data yet."""
    _, prefix = PARTITIONS[table]
    dates = [
        date.fromisoformat(p.name.split("=", 1)[1]) for p in (root / table).glob(f"{prefix}=*")
    ]
    return max(dates, default=None)


def read_costrev(root: Path, as_of: date, days: int = 90) -> pd.DataFrame:
    """The last `days` days of cost and revenue as known on load date `as_of`."""
    return read(root, "costrev", as_of - timedelta(days=days), as_of)
