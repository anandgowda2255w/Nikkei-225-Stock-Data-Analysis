import io
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import pytest
from openpyxl import load_workbook

from nikkei import data, metrics, report


def series(values, start="2024-01-01", freq="D"):
    return pd.Series(values, pd.date_range(start, periods=len(values), freq=freq, name="date"), dtype=float, name="close")


def test_closed_days_are_dropped():
    close = data.clean("observation_date,NIKKEI225\n2024-01-04,100\n2024-01-05,\n2024-01-06,.\n2024-01-07,110\n")
    assert close.tolist() == [100, 110]


def ohlc(header, row, n=201):
    days = pd.date_range("2025-01-01", periods=n)
    return "\n".join([header, *(row(i, f"{d:%Y-%m-%d}") for i, d in enumerate(days))])


@pytest.mark.parametrize("text", [
    ohlc("date,close", lambda i, d: f"{d},{101 + i}"),
    ohlc("date,open,close", lambda i, d: f"{d},{11 + i},{101 + i}"),
    ohlc("close,volume,date,open", lambda i, d: f"{101 + i},7,{d},{11 + i}"),
    ohlc("Date, Open, Close ", lambda i, d: f"{d}, {11 + i}, {101 + i}"),
    "\ufeff" + ohlc("date,open,close", lambda i, d: f"{d},{11 + i},{101 + i}"),
    ohlc("observation_date,NIKKEI225", lambda i, d: f"{d},{101 + i}")])
def test_the_closing_price_is_found_by_name(text):
    close = data.valid(data.clean(text))
    assert close.iloc[0] == 101 and close.iloc[-1] == 301
    daily = load_workbook(io.BytesIO(report.workbook(close)))["Daily"]
    assert daily.cell(daily.max_row, 2).value == 301


@pytest.mark.parametrize("text, problem", [
    ("date,open,high\n2025-01-01,1,2", "no close"),
    ("day,close\n2025-01-01,1", "no date"),
    ("date,close,close\n2025-01-01,1,2", "more than one close"),
    ("date,close,nikkei225\n2025-01-01,1,2", "more than one close"),
    ("date,close\n2025-01-01,1\n2025-01-02,abc", "Row 3"),
    ("date,close\nsoon,1", "Row 2"),
    ("<html>blocked</html>", "no date")])
def test_unclear_files_say_what_is_wrong(text, problem):
    with pytest.raises(data.CsvError, match=problem):
        data.clean(text)


def test_duplicate_days_are_refused():
    with pytest.raises(data.CsvError, match="more than once"):
        data.valid(data.clean(ohlc("date,close", lambda i, d: f"{d},5") + "\n2025-01-01,6"))


@pytest.fixture
def fred(monkeypatch, tmp_path):
    """A stale copy, and a download whose reply the test chooses."""
    monkeypatch.setattr(data, "CACHE", tmp_path / "n.csv")
    data.synthetic().to_csv(data.CACHE)
    old = time.time() - 2 * data.MAX_AGE
    os.utime(data.CACHE, (old, old))
    fresh = ohlc("observation_date,NIKKEI225", lambda i, d: f"{d},{101 + i}")
    reply = type("R", (), {"text": fresh, "raise_for_status": lambda self: None})()
    monkeypatch.setattr(data.requests, "get", lambda *a, **k: reply)
    return reply


def test_many_refreshes_at_once(fred, monkeypatch, tmp_path):
    ready = threading.Barrier(8)
    reply = data.requests.get()

    def together(*args, **kwargs):
        ready.wait(10)
        return reply

    monkeypatch.setattr(data.requests, "get", together)
    with ThreadPoolExecutor(8) as pool:
        series = list(pool.map(lambda _: data.load(), range(8)))
    assert all(s.iloc[-1] == 301 and not s.attrs["download_failed"] for s in series)
    assert [p.name for p in tmp_path.iterdir()] == ["n.csv"]


def test_a_failed_write_keeps_the_last_copy(fred, monkeypatch, tmp_path):
    before = data.CACHE.read_bytes()

    def full(*args):
        raise OSError("disk full")

    monkeypatch.setattr(data.os, "replace", full)
    assert data.load().attrs["download_failed"]
    assert data.CACHE.read_bytes() == before and [p.name for p in tmp_path.iterdir()] == ["n.csv"]


def test_falls_find_the_peak_the_low_and_the_recovery():
    table = metrics.falls(series([100, 80, 90, 101, 99, 50, 60]))
    assert table["Fall %"].round(1).tolist() == [-50.5, -20.0]
    assert table.Recovered[1] == pd.Timestamp("2024-01-04") and pd.isna(table.Recovered[0])


def test_returning_to_the_same_value_counts_as_recovered():
    table = metrics.falls(series([100, 80, 100, 90]))
    assert table.Recovered[0] == pd.Timestamp("2024-01-03")


def test_monthly_returns():
    table = metrics.monthly_returns(series([100, 110, 99], "2024-01-31", "ME"))
    assert table.loc[2024, 2] == pytest.approx(10) and table.loc[2024, 3] == pytest.approx(-10)


def test_steady_growth_has_no_volatility():
    assert metrics.volatility(series([1.01 ** i for i in range(60)])).iloc[-1] == pytest.approx(0, abs=1e-6)


def test_report_opens_in_excel():
    book = load_workbook(io.BytesIO(report.workbook(series(range(100, 500)))))
    assert book.sheetnames == ["Daily", "Monthly returns %", "Biggest falls", "About"]
    assert len(book["Daily"]._charts) == 1


def test_report_names_its_source():
    book = load_workbook(io.BytesIO(report.workbook(series(range(100, 500)), None, "Fictional demo data", "Not real")))
    about = {row[0].value: row[1].value for row in book["About"].iter_rows(min_row=2)}
    assert about["Series"] == "Fictional demo data" and about["Source"] == "Not real"
    assert about["Last date"] == "2025-02-03"


def test_failed_download_uses_and_flags_the_old_copy(monkeypatch, tmp_path):
    cache = tmp_path / "n.csv"
    data.synthetic().to_csv(cache)
    monkeypatch.setattr(data, "CACHE", cache)
    assert not data.load().attrs["download_failed"]
    monkeypatch.setattr(data, "MAX_AGE", -1)

    def fail(*args, **kwargs):
        raise data.requests.ConnectionError

    monkeypatch.setattr(data.requests, "get", fail)
    close = data.load()
    assert close.attrs["download_failed"] and len(close) > 201
    assert data.is_old(close, "2026-02-01") and not data.is_old(close, "2026-01-05")


def test_error_page_never_replaces_the_copy(monkeypatch, tmp_path):
    cache = tmp_path / "n.csv"
    data.synthetic().to_csv(cache)
    before = cache.read_bytes()
    monkeypatch.setattr(data, "CACHE", cache)
    monkeypatch.setattr(data, "MAX_AGE", -1)
    page = type("R", (), {"text": "<html>blocked</html>", "raise_for_status": lambda self: None})()
    monkeypatch.setattr(data.requests, "get", lambda *a, **k: page)
    assert data.load().attrs["download_failed"] and cache.read_bytes() == before


def test_too_many_rows(monkeypatch):
    monkeypatch.setattr(data, "MAX_ROWS", 300)
    with pytest.raises(ValueError):
        data.valid(data.synthetic())


def test_filtered_report_retains_indicator_history():
    close = series(range(100, 500))
    start = close.index[220]
    daily = load_workbook(io.BytesIO(report.workbook(close, start)))["Daily"]
    assert daily["A2"].value.date() == start.date()
    assert daily["D2"].value == round(metrics.trend(close).loc[start, "200-day average"], 2)
    assert daily["E2"].value == round(metrics.volatility(close).loc[start], 2)
