"""Daily closing values of the Nikkei 225, downloaded from FRED."""

import io
import time
from pathlib import Path

import pandas as pd
import requests

URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
CACHE = Path(__file__).parent.parent / "data" / "nikkei225.csv"
MAX_AGE = 12 * 60 * 60
MAX_ROWS = 50_000
OLD_DAYS = 10  # longer than any Tokyo holiday closure


def clean(text: str) -> pd.Series:
    """Parse the download and drop the days the Tokyo market was closed."""
    table = pd.read_csv(io.StringIO(text), index_col=0, parse_dates=True, na_values=".")
    if table.shape[1] == 0:  # an error page, for example
        raise ValueError("Expected a date column and a close column")
    return (
        pd.to_numeric(table.iloc[:, 0], errors="raise")
        .dropna()
        .sort_index()
        .rename("close")
        .rename_axis("date")
    )


def load() -> pd.Series:
    """Use today's copy if there is one, and an older copy when the download isn't available.

    ``attrs["download_failed"]`` is True when the older copy had to be used.
    """
    failed = False
    if not (CACHE.exists() and time.time() - CACHE.stat().st_mtime < MAX_AGE):
        try:
            reply = requests.get(
                URL, {"id": "NIKKEI225", "cosd": "1985-01-01"}, timeout=8
            )
            reply.raise_for_status()
            valid(clean(reply.text))  # never replace a good copy with an error page
            CACHE.parent.mkdir(exist_ok=True)
            partial = CACHE.with_suffix(".tmp")  # a crash must not leave half a file behind
            partial.write_text(reply.text, encoding="utf-8")
            partial.replace(CACHE)
        except (requests.RequestException, ValueError):
            if not CACHE.exists():
                raise
            failed = True
    close = valid(clean(CACHE.read_text(encoding="utf-8")))
    close.attrs["download_failed"] = failed
    return close


def is_old(close, today=None) -> bool:
    today = pd.Timestamp(today or pd.Timestamp.now()).normalize()
    return (today - close.index[-1]).days > OLD_DAYS


def synthetic():
    """Fictional trading days, with a volatile period to exercise the monitor."""
    import numpy as np

    dates = pd.bdate_range("2019-01-01", "2025-12-31", name="date")
    rng = np.random.default_rng(225)
    returns = rng.normal(0.00015, 0.009, len(dates))
    returns[-60:] *= 2
    return pd.Series(20000 * np.exp(returns.cumsum()), index=dates, name="close")


def valid(series):
    import numpy as np

    if (
        not isinstance(series.index, pd.DatetimeIndex)
        or series.index.hasnans
        or series.index.has_duplicates
        or not 201 <= len(series) <= MAX_ROWS
        or not np.isfinite(series).all()
        or (series <= 0).any()
    ):
        raise ValueError(
            "Expected 201 to 50,000 unique dates with finite positive closing prices"
        )
    return series
