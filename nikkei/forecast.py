"""Walk forward in trading sessions. Units are percentage points and their squares."""

import os, json, hashlib, time, sys
from pathlib import Path
import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1] / "results"
LOCK = json.loads((OUT / "lock.json").read_text())
HISTORY = 64


def snapshot():
    path = Path("data/archive.csv")
    if hashlib.sha256(path.read_bytes()).hexdigest() != LOCK["sha256"]:
        raise ValueError("Archive differs from the locked release")
    return pd.read_csv(path, index_col=0, parse_dates=True).close


def windows(close):
    r = np.diff(np.log(close.to_numpy())) * 100
    seq = np.lib.stride_tricks.sliding_window_view(r, HISTORY + 1)
    return close.index[HISTORY + 1 :], seq[:, :-1].copy(), seq[:, -1].copy()


def naive(x):
    return np.column_stack((np.zeros(len(x)), np.mean(x[:, -20:] ** 2, axis=1)))


def features(x):
    blocks = [x[:, -5:], x[:, -5:] ** 2]
    for k in (5, 20, 60):
        a = x[:, -k:]
        blocks.extend([a.mean(1), a.std(1), np.abs(a).mean(1)])
    return np.column_stack(blocks)


def fit(name, x, y, test):
    if name == "ARIMA":
        # Conditional least squares ARIMA(1,0,0) with intercept on each target.
        def ar(a, b, z):
            c, rho = np.linalg.lstsq(
                np.column_stack((np.ones(len(a)), a)), b, rcond=None
            )[0]
            return c + rho * z

        return np.column_stack(
            [ar(x[:, -1] ** p, y**p, test[:, -1] ** p) for p in (1, 2)]
        )
    if name == "LightGBM":
        from lightgbm import LGBMRegressor

        train = features(x)
        future = features(test)
        preds = []
        for p in (1, 2):
            model = LGBMRegressor(
                n_estimators=50,
                num_leaves=7,
                min_child_samples=40,
                learning_rate=0.04,
                random_state=42,
                n_jobs=2,
                verbosity=-1,
            )
            model.fit(train, y**p)
            preds.append(model.booster_.predict(future, num_threads=2))
        return np.column_stack(preds)
    if name != "LSTM":
        raise ValueError(name)
    import torch
    from torch import nn

    torch.manual_seed(42)
    torch.set_num_threads(2)

    def inputs(a):
        return torch.tensor(np.stack((a, a * a), 2), dtype=torch.float32)

    net = nn.LSTM(2, 12, batch_first=True)
    head = nn.Linear(12, 2)

    def pred(a):
        p = head(net(a)[0][:, -1])
        return p[:, 0], nn.functional.softplus(p[:, 1]) + 0.001

    opt = torch.optim.Adam([*net.parameters(), *head.parameters()], lr=0.008)
    a = inputs(x)
    b = torch.tensor(y, dtype=torch.float32)
    for epoch in range(6):
        for i in torch.randperm(len(a)).split(128):
            mu, v = pred(a[i])
            loss = ((mu - b[i]) ** 2 + torch.log(v) + b[i] ** 2 / v).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
    with torch.no_grad():
        return np.column_stack(pred(inputs(test)))


def bolt(x):
    import torch
    from chronos import ChronosBoltPipeline

    torch.set_num_threads(2)
    model = ChronosBoltPipeline.from_pretrained(
        os.getenv(
            "CHRONOS_PATH", os.getenv("CHRONOS_MODEL", "amazon/chronos-bolt-small")
        ),
        device_map="cpu",
        torch_dtype=torch.float32,
    )

    def infer(a):
        out = []
        for batch in torch.tensor(a, dtype=torch.float32).split(32):
            q, _ = model.predict_quantiles(
                batch, prediction_length=1, quantile_levels=[0.5]
            )
            out.extend(q[:, 0, 0].numpy())
        return out

    return np.column_stack([infer(x), infer(x * x)])


def walk(close, name):
    dates, x, y = windows(close)
    mask = dates >= LOCK["validation"]
    if name == "Naive":
        p = naive(x[mask])
    elif name == "Chronos":
        p = bolt(x[mask])
    else:
        periods = dates.to_period("Q")
        p = np.vstack(
            [
                fit(name, x[periods < q], y[periods < q], x[periods == q])
                for q in periods[mask].unique()
            ]
        )
    if not np.isfinite(p).all():
        raise ValueError("Non-finite prediction")
    return pd.DataFrame(
        dict(actual=y[mask], mean=p[:, 0], variance=np.maximum(p[:, 1], 0.0001)),
        index=dates[mask],
    )


if __name__ == "__main__":
    for name in sys.argv[1:]:
        t = time.perf_counter()
        frame = walk(snapshot(), name)
        frame.to_csv("data/" + name + ".csv")
        elapsed = time.perf_counter() - t
        Path("data/" + name + ".time").write_text(str(elapsed))
        print(name, len(frame), elapsed, flush=True)
