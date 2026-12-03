"""Daily closing values of the Nikkei 225, downloaded from FRED."""
import io
import time
from pathlib import Path

import pandas as pd
import requests

URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
CACHE = Path(__file__).parent.parent / "data" / "nikkei225.csv"
MAX_AGE = 12 * 60 * 60


def clean(text: str) -> pd.Series:
    """Parse the download and drop the days the Tokyo market was closed."""
    table = pd.read_csv(io.StringIO(text), index_col=0, parse_dates=True, na_values=".")
    return table.iloc[:, 0].dropna().sort_index().rename("close").rename_axis("date")


def load() -> pd.Series:
    """Use today's copy if there is one, and an older copy when the download isn't available."""
    if not (CACHE.exists() and time.time() - CACHE.stat().st_mtime < MAX_AGE):
        try:
            reply = requests.get(URL, {"id": "NIKKEI225", "cosd": "1985-01-01"}, timeout=30)
            reply.raise_for_status()
            clean(reply.text)  # never replace a good copy with an error page
            CACHE.parent.mkdir(exist_ok=True)
            CACHE.write_text(reply.text, encoding="utf-8")
        except (requests.RequestException, ValueError):
            if not CACHE.exists():
                raise
    return clean(CACHE.read_text(encoding="utf-8"))
