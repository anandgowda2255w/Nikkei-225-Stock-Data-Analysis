"""Trend, volatility, monthly returns and falls from a series of closing values."""
import numpy as np
import pandas as pd

TRADING_DAYS = 245  # a typical year in Tokyo


def trend(close: pd.Series) -> pd.DataFrame:
    return pd.DataFrame({"Close": close, "50-day average": close.rolling(50).mean(),
                         "200-day average": close.rolling(200).mean()})


def volatility(close: pd.Series, days: int = 30) -> pd.Series:
    """How much the index moves, as a yearly percentage."""
    returns = np.log(close).diff()
    return (returns.rolling(days).std() * np.sqrt(TRADING_DAYS) * 100).rename("volatility")


def monthly_returns(close: pd.Series) -> pd.DataFrame:
    """Percentage change per month, one row per year."""
    change = close.resample("ME").last().pct_change() * 100
    return change.groupby([change.index.year, change.index.month]).first().unstack().rename_axis(index="Year", columns="Month")


def falls(close: pd.Series, count: int = 5) -> pd.DataFrame:
    """The deepest falls from a peak, and when the index got back to that peak."""
    # Every day at or above the old peak starts a new stretch
    stretch = (close == close.cummax()).cumsum()
    rows = []
    for _, days in close.groupby(stretch):
        if len(days) > 1:
            later = close.index[close.index > days.index[-1]]
            rows.append({"Peak": days.index[0], "Lowest": days.idxmin(), "Fall %": (days.min() / days.iloc[0] - 1) * 100,
                         "Recovered": later[0] if len(later) else pd.NaT})
    table = pd.DataFrame(rows, columns=["Peak", "Lowest", "Fall %", "Recovered"])
    table = table.astype({"Peak": "datetime64[ns]", "Lowest": "datetime64[ns]", "Fall %": float, "Recovered": "datetime64[ns]"})
    return table.nsmallest(count, "Fall %").reset_index(drop=True)
