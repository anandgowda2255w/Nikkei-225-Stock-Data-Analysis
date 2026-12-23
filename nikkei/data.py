"""Daily closing values of the Nikkei 225, downloaded from FRED."""

import io
import os
import tempfile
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
    """Closing prices from a CSV, found by column name. Closed days (no value) are dropped."""
    table = pd.read_csv(io.StringIO(text.lstrip("\ufeff")), na_values=".", dtype=str)
    names = [str(c).strip().lower() for c in table.columns]
    day, close = column(names, DATES, "date"), column(names, CLOSES, "close")
    dates = pd.to_datetime(table.iloc[:, day].str.strip(), format="mixed", errors="coerce")
    if dates.isna().any():
        raise CsvError(f"Row {int(dates.isna().argmax()) + 2} has no readable date.")
    text = table.iloc[:, close].str.strip()
    prices = pd.to_numeric(text, errors="coerce")
    wrong = prices.isna() & text.notna() & (text != "")
    if wrong.any():
        raise CsvError(f"Row {int(wrong.argmax()) + 2}: {text[wrong.argmax()][:20]!r} is not a price.")
    series = pd.Series(prices.to_numpy(float), pd.DatetimeIndex(dates, name="date"), name="close")
    return series.dropna().sort_index()


# "nikkei225" is the name in FRED's own download
DATES, CLOSES = ("date", "observation_date"), ("close", "nikkei225")


class CsvError(ValueError):
    """Says what to change in the file."""


def column(names, accepted, label) -> int:
    """Never guess: an opening price looks just like a closing price."""
    found = [i for i, name in enumerate(names) if name in accepted]
    # pandas renames a second "close" to "close.1"
    repeated = [n for n in names if n.rsplit(".", 1)[0] in accepted and n.rsplit(".", 1)[-1].isdigit()]
    if len(found) != 1 or repeated:
        problem = "more than one" if found else "no"
        raise CsvError(f"The file has {problem} {label} column. Expected one named {label!r}.")
    return found[0]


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
            save(reply.text)
        except (requests.RequestException, ValueError, OSError):
            if not CACHE.exists():
                raise
            # another visitor may have refreshed it meanwhile
            failed = time.time() - CACHE.stat().st_mtime >= MAX_AGE
    close = valid(clean(patiently(lambda: CACHE.read_text(encoding="utf-8"))))
    close.attrs["download_failed"] = failed
    return close


def patiently(action):
    """Windows refuses to replace a file while someone reads it, and the other way round."""
    for wait in (0.02, 0.05, 0.1, 0.2, 0.4):
        try:
            return action()
        except PermissionError:
            time.sleep(wait)
    return action()


def save(text: str) -> None:
    """Replace the copy in one step. Every refresh writes its own temporary file."""
    handle, partial = tempfile.mkstemp(dir=CACHE.parent, prefix=CACHE.stem, suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="") as file:
            file.write(text)
        patiently(lambda: os.replace(partial, CACHE))
    finally:
        Path(partial).unlink(missing_ok=True)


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

    if series.index.has_duplicates:
        raise CsvError(f"{series.index[series.index.duplicated()][0]} appears more than once.")
    if (
        not isinstance(series.index, pd.DatetimeIndex)
        or series.index.hasnans
        or not 201 <= len(series) <= MAX_ROWS
        or not np.isfinite(series).all()
        or (series <= 0).any()
    ):
        raise ValueError(
            "Expected 201 to 50,000 unique dates with finite positive closing prices"
        )
    return series
