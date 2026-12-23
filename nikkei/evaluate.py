"""Market simulator and release metrics. No individual quotes leave the cache."""

import json
from pathlib import Path
import numpy as np
import pandas as pd
from .forecast import LOCK, OUT, snapshot

MODELS = ["Naive", "ARIMA", "LightGBM", "LSTM", "Chronos"]


def score(frame):
    y = frame.actual.to_numpy()
    m = frame["mean"].to_numpy()
    v = frame.variance.to_numpy()
    if not np.all(v > 0):
        raise ValueError("Forecast variance must be positive")
    return dict(
        n=len(y),
        mae=np.mean(abs(y - m)),
        rmse=np.sqrt(np.mean((y - m) ** 2)),
        direction=np.mean(np.sign(y) == np.sign(m)) if np.any(m) else None,
        vol_mae=np.mean(abs(abs(y) - np.sqrt(v))),
        qlike=np.mean(np.log(v) + y * y / v),
    )


def simulate(frame, bps=10, buy=False, delay=1):
    """Long or cash on the sign of the forecast.

    A row holds the forecast for its own day, made at the previous close. ``delay=1`` (the published
    results) trades one close later than that, so the forecast for day t earns the return of day t+1.
    This is a caution against acting on a price that is not known in time, not a test of the forecast
    on its own day: ``delay=0`` is that test, and assumes trading at the very close the forecast uses.
    """
    if delay < 0:
        raise ValueError("A negative delay would trade on the future")
    if not 0 <= bps <= 100:
        raise ValueError("Expected one-way costs in basis points")
    pos = (
        np.ones(len(frame))
        if buy
        else (frame["mean"].shift(delay, fill_value=0).to_numpy() > 0).astype(float)
    )
    change = np.abs(np.diff(np.r_[0, pos]))
    change[-1] += pos[-1]
    net = (1 + pos * np.expm1(frame.actual.to_numpy() / 100)) * (
        1 - bps / 10000
    ) ** change
    wealth = np.cumprod(net)
    peak = np.maximum.accumulate(np.r_[1, wealth])[1:]
    return dict(
        net_pct=(wealth[-1] - 1) * 100,
        drawdown_pct=np.min(wealth / peak - 1) * 100,
        turnover=int(change.sum()),
        monthly=pd.Series(wealth, index=frame.index)
        .resample("ME")
        .last()
        .rename(index=lambda d: d.strftime("%Y-%m"))
        .round(5)
        .to_dict(),
    )


def psi(reference, current):
    edges = np.r_[
        -np.inf, np.unique(np.quantile(reference, np.arange(1, 10) / 10)), np.inf
    ]

    def freq(x):
        a = np.histogram(x, edges)[0] + 0.5
        return a / a.sum()

    p, q = freq(reference), freq(current)
    return float(((q - p) * np.log(q / p)).sum())


def evaluate():
    close = snapshot()
    ret = np.log(close).diff().dropna() * 100
    ref = ret[ret.index < LOCK["test"]]
    hold = ret[ret.index >= LOCK["test"]]
    rows = {}
    bt = {}
    for name in MODELS:
        f = pd.read_csv("data/" + name + ".csv", index_col=0, parse_dates=True)
        if not f.index.equals(ret.loc[LOCK["validation"] :].index) or not np.allclose(
            f.actual, ret.loc[f.index]
        ):
            raise ValueError(name)
        test = f.loc[LOCK["test"] :]
        rows[name] = dict(
            validation=score(f[f.index < LOCK["test"]]),
            test=score(test),
            seconds=float(Path("data/" + name + ".time").read_text()),
        )
        bt[name] = {str(c): simulate(test, c) for c in [0, 5, 10, 20]}
    bt["Buy & hold"] = {str(c): simulate(test, c, True) for c in [0, 5, 10, 20]}
    drift = {str(q): psi(ref, r) for q, r in hold.groupby(hold.index.to_period("Q"))}
    report = dict(lock=LOCK["sha256"], models=rows, strategies=bt, drift=drift)
    (OUT / "metrics.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    return report


def track(report):
    import mlflow

    mlflow.set_tracking_uri("sqlite:///experiments.db")
    mlflow.set_experiment("Nikkei walk-forward")
    for model, row in report["models"].items():
        with mlflow.start_run(run_name=model):
            mlflow.log_params(
                dict(
                    sha256=report["lock"],
                    refit="quarterly except frozen Chronos and naive",
                    model=model,
                    seed=42,
                    fees_bp=5,
                    slippage_bp=5,
                )
            )
            mlflow.log_metrics(
                {
                    s + "_" + k: v
                    for s in ["test", "validation"]
                    for k, v in row[s].items()
                    if v is not None
                }
            )
            mlflow.log_metric("net_pct", report["strategies"][model]["10"]["net_pct"])
            mlflow.log_artifact("results/lock.json")


if __name__ == "__main__":
    import sys

    report = evaluate()
    if "--track" in sys.argv:
        track(report)
