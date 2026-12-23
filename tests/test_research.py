import numpy as np
import pandas as pd
import pytest
from nikkei import data, guide
from nikkei.evaluate import simulate, score, psi
from nikkei.forecast import windows, walk


def test_no_future():
    s = data.synthetic()
    t, x, y = windows(s)
    assert x[0, -1] == pytest.approx(np.log(s.iloc[64] / s.iloc[63]) * 100)
    changed = s.copy()
    changed.iloc[-1] *= 2
    for name in ["Naive", "ARIMA"]:
        np.testing.assert_allclose(
            walk(s, name)[["mean", "variance"]],
            walk(changed, name)[["mean", "variance"]],
        )


def test_delay_and_costs():
    f = pd.DataFrame(
        {"actual": [50.0, 0.0, 0.0], "mean": [1.0, -1.0, 1.0]},
        index=pd.date_range("2020-01-01", periods=3),
    )
    assert simulate(f, 0)["net_pct"] == 0
    assert simulate(f, 10)["net_pct"] == pytest.approx((0.999**2 - 1) * 100)
    assert simulate(f, 10)["turnover"] == 2
    assert simulate(f, 0, True)["net_pct"] > 0
    # without the delay the first forecast earns its own day
    assert simulate(f, 0, delay=0)["net_pct"] == pytest.approx((np.exp(0.5) - 1) * 100)
    with pytest.raises(ValueError):
        simulate(f, delay=-1)


def test_drift():
    a = np.arange(100)
    assert psi(a, a) == 0 and psi(a, a + 100) > 0.2


def test_bad_data():
    for v in [np.inf, 0, -1, np.nan]:
        s = data.synthetic()
        s.iloc[0] = v
        with pytest.raises(ValueError):
            data.valid(s)


def test_policy(monkeypatch):
    monkeypatch.delenv("LLM_MODEL", raising=False)
    assert guide.explain("cost", True)[1] == "Offline"
    monkeypatch.setenv("LLM_MODEL", "test")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.org/v1")
    monkeypatch.setenv("LLM_API_KEY", "fake")

    def call(*args, **kw):
        assert kw["json"]["messages"][1]["content"] == guide.TOPICS["cost"][1]
        return type(
            "R",
            (),
            {
                "raise_for_status": lambda self: None,
                "json": lambda self: {
                    "choices": [{"message": {"content": '{"id":"drift"}'}}]
                },
            },
        )()

    monkeypatch.setattr(guide.requests, "post", call)
    assert guide.explain("cost", True)[1] == "Offline"


def test_positive_variance():
    with pytest.raises(ValueError):
        score(pd.DataFrame(dict(actual=[1], mean=[0], variance=[0])))


def test_release_consistency():
    import json
    from nikkei.forecast import OUT, LOCK

    r = json.loads((OUT / "metrics.json").read_text())
    assert r["lock"] == LOCK["sha256"]
    assert set(r["models"]) == {"Naive", "ARIMA", "LightGBM", "LSTM", "Chronos"}
    assert len(r["drift"]) == 8
    for name, m in r["models"].items():
        assert m["test"]["n"] == 488 and m["validation"]["n"] == 246
        assert np.isfinite(
            [m["test"][k] for k in ("mae", "rmse", "qlike", "vol_mae")]
        ).all()
        costs = r["strategies"][name]
        paths = [costs[str(b)]["net_pct"] for b in (0, 5, 10, 20)]
        assert paths == sorted(paths, reverse=True)
        assert len(costs["10"]["monthly"]) == 24
