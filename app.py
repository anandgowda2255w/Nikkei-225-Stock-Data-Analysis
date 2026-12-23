"""Bilingual Nikkei research dashboard."""

import json, os
import numpy as np
import pandas as pd
import streamlit as st
from nikkei import charts, data, metrics, report, guide
from nikkei.forecast import OUT, LOCK, fit, naive, windows
from nikkei.evaluate import psi

st.set_page_config(page_title="Nikkei 225 · Forecast Lab", layout="wide")
ja = (
    st.sidebar.radio("Language / 言語", ["English", "日本語"], horizontal=True)
    == "日本語"
)


def L(en, jp):
    return jp if ja else en


st.sidebar.markdown("### N225　/　東京")
page = st.sidebar.radio(
    L("Workspace", "メニュー"),
    [
        L("Forecast lab", "予測評価"),
        L("Backtest", "バックテスト"),
        L("Drift monitor", "分布変化"),
        L("Market & Excel", "市場とExcel"),
        L("Guide", "解説"),
    ],
)
st.sidebar.caption(
    L(
        "Educational research only. No investment advice.",
        "学習用です。投資助言ではありません。",
    )
)
r = json.loads((OUT / "metrics.json").read_text())
if r["lock"] != LOCK["sha256"]:
    st.error("Benchmark version mismatch")
    st.stop()
st.caption("NIKKEI 225     /     RESEARCH     •     JAPAN")
f = pd.DataFrame({k: v["test"] for k, v in r["models"].items()}).T
if page == L("Forecast lab", "予測評価"):
    st.header(L("Next-session forecasts", "翌営業日の予測"))
    st.caption(
        L(
            "Locked historical benchmark · 2024–2025 · Nikkei Indexes · quarterly refits",
            "固定評価期間 2024–2025年 · 日経平均株価 · 四半期ごとに再学習",
        )
    )
    a, b, c = st.columns(3)
    a.metric(L("Test sessions", "テスト日数"), int(f.n.iloc[0]))
    b.metric(
        L("Lowest return MAE · LSTM", "最小リターンMAE · LSTM"), f"{f.mae.min():.4f} pp"
    )
    c.metric(L("Lowest QLIKE · ARIMA", "最小QLIKE · ARIMA"), f"{f.qlike.min():.3f}")
    st.info(
        L(
            "LSTM reduced return MAE by just 0.0047 percentage points versus zero in 2024–25, and was worse than zero in the 2023 validation year. There is no demonstrated edge.",
            "LSTMのMAE改善は2024–25年にゼロ予測比で約0.0047ポイントで、2023年の検証期間ではゼロ予測を下回りました。優位性は確認できていません。",
        )
    )
    st.subheader(L("Walk-forward comparison", "ウォークフォワード比較"))
    st.dataframe(
        f.drop(columns="n")
        .rename(
            columns=dict(
                mae="MAE (pp)",
                rmse="RMSE (pp)",
                direction="Direction",
                vol_mae="Vol MAE",
                qlike="QLIKE",
            )
        )
        .style.format("{:.4f}", na_rep="—")
        .highlight_min(
            subset=["MAE (pp)", "RMSE (pp)", "Vol MAE", "QLIKE"], color="#d5f3e3"
        ),
        width="stretch",
    )
    st.caption(
        L(
            "Direction is a fraction. Zero has no directional call. Volatility uses absolute daily log return as a proxy. Lower QLIKE is better.",
            "方向正解率は比率です。ゼロ予測には方向がありません。ボラティリティの代理変数は日次対数リターンの絶対値です。QLIKEは小さいほど良好です。",
        )
    )
    metric = st.selectbox(
        L("Compare periods", "期間別比較"), ["qlike", "mae", "rmse", "vol_mae"]
    )
    st.bar_chart(
        pd.DataFrame(
            {
                s: {k: v[s][metric] for k, v in r["models"].items()}
                for s in ["validation", "test"]
            }
        ),
        stack=False,
        color=["#154b72", "#cf583c"],
        height=230,
    )
    st.caption("Validation 2023 · Test 2024–25 · SHA-256 " + r["lock"][:16])
    st.download_button(
        L("Download metrics", "評価結果を保存"), f.to_csv(), "evaluation.csv"
    )
elif page == L("Backtest", "バックテスト"):
    st.header(L("Trading costs and delayed execution", "取引費用と約定の遅れ"))
    cost = st.select_slider(
        L("One-way cost in basis points", "片道費用（bp）"), [0, 5, 10, 20], value=10
    )
    rows = {k: v[str(cost)] for k, v in r["strategies"].items()}
    st.caption(
        L(
            "2024–25 · long or cash · signal at close, execute next close, so the day the model forecast is not itself traded · fees and slippage included",
            "2024–25年 · 買いまたは現金 · 翌終値で約定（予測対象日そのものの値動きは取引に含まれません） · 手数料とスリッページ込み",
        )
    )
    chart = pd.DataFrame({k: v["monthly"] for k, v in rows.items()})
    chart.index = pd.to_datetime(chart.index)
    st.line_chart(chart, height=310)
    st.dataframe(
        pd.DataFrame(rows).T.drop(columns="monthly").astype(float).round(2),
        width="stretch",
    )
    st.warning(
        L(
            "Buy and hold beat every model strategy at 10 bp. Hypothetical index paths exclude dividends, tracking and funding costs.",
            "片道10bpでは買い持ちが全モデル戦略を上回りました。配当、連動誤差、資金調達費用は含みません。",
        )
    )
elif page == L("Drift monitor", "分布変化"):
    st.header(L("Return distribution shift", "リターン分布の変化"))
    st.caption(
        L(
            "Quarterly PSI against 2019–2023 deciles · small samples can trigger false alarms.",
            "2019–2023年の十分位点に対する四半期PSI。標本数が少ない場合は誤検知に注意。",
        )
    )
    floor = st.slider(L("Review threshold", "確認しきい値"), 0.05, 0.6, 0.25, 0.05)
    d = pd.DataFrame({"PSI": r["drift"]})
    d["Review"] = d.PSI >= floor
    st.bar_chart(d.PSI, color="#166259")
    st.dataframe(d, width="stretch")
elif page == L("Guide", "解説"):
    st.header(L("Metric guide", "指標の解説"))
    st.caption(
        L(
            "Optional model routing sends only the selected fixed question. No prices or uploads.",
            "モデル利用時には選択した定型質問のみ送信します。株価やファイルは送信しません。",
        )
    )
    topic = st.selectbox(
        L("Question", "質問"),
        list(guide.TOPICS),
        format_func=lambda k: guide.TOPICS[k][int(ja)],
    )
    st.write(guide.TOPICS[topic][2 + int(ja)])
    if st.button(L("Check with configured model", "設定モデルで確認")):
        # remembered, so repeated clicks do not run up a hosted model bill
        answer, source = st.cache_data(ttl=600, show_spinner=False)(guide.explain)(topic, ja)
        st.info(source + " · " + answer)
else:
    mode = st.radio(
        L("Series", "データ"),
        ["Synthetic / 合成", "FRED", "CSV"],
        horizontal=True,
        index=1 if os.getenv("MARKET_SOURCE") == "fred" else 0,
    )
    try:
        if mode == "CSV":
            upload = st.file_uploader("date,close · CSV", type=["csv"])
            if upload is None:
                st.stop()
            close = data.valid(data.clean(upload.getvalue().decode("utf-8-sig")))
        elif mode == "FRED":
            close = st.cache_data(ttl=3600)(data.load)()
            if close.attrs.get("download_failed") or data.is_old(close):
                st.warning(
                    L(
                        f"FRED could not provide newer values. This copy ends on {close.index[-1]:%Y-%m-%d}.",
                        f"FREDから新しい値を取得できませんでした。{close.index[-1]:%Y-%m-%d}までのデータです。",
                    )
                )
        else:
            close = data.synthetic()
            st.warning(
                L(
                    "Synthetic demonstration. These are fictional values.",
                    "合成データ。実際の株価ではありません。",
                )
            )
    except data.CsvError as e:
        st.error(L(str(e), f"CSVを読み取れません。date列とclose列を確認してください。（{e}）"))
        st.stop()
    except Exception:
        st.error(
            L(
                "Data unavailable or invalid. Use the synthetic demo or a date,close CSV with 201+ observations.",
                "データ取得失敗。合成データまたは201行以上のdate,close形式のCSVを使用してください。",
            )
        )
        st.stop()
    day = close.index[-1]
    latest = close.iloc[-1]
    st.header(f"{latest:,.2f}  ·  {day:%Y-%m-%d}")
    st.caption(
        f"{mode} · Δ {close.pct_change().iloc[-1] * 100:.2f}% · "
        + L("Peak", "最高値")
        + f" {close.max():,.2f} ({close.idxmax():%Y-%m-%d})"
    )
    name = st.selectbox(L("Next session model", "翌営業日モデル"), ["Naive", "ARIMA"])
    _, x, y = windows(close)
    z = np.diff(np.log(close.values))[-64:][None, :] * 100
    pred = naive(z) if name == "Naive" else fit(name, x, y, z)
    st.write(
        L(
            "One-step estimate · log return / volatility",
            "翌営業日推定 · 対数リターン / ボラティリティ",
        ),
        f"{pred[0, 0]:.3f}% / {np.sqrt(max(pred[0, 1], 0.0001)):.3f}%",
    )
    period = (
        st.segmented_control(
            L("Period", "期間"), ["1Y", "5Y", "10Y", "20Y", "All"], default="5Y"
        )
        or "All"
    )
    start = (
        day - pd.DateOffset(years=int(period[:-1]))
        if period != "All"
        else close.index[0]
    )
    st.subheader(L("Trend", "推移"))
    st.altair_chart(
        charts.lines(
            metrics.trend(close)[start:],
            [charts.INK, charts.RED, charts.BLUE],
            ",.0f",
            330,
        ),
        width="stretch",
    )
    vol = metrics.volatility(close)[start:].dropna()
    st.subheader(L("Annualized volatility", "年率ボラティリティ"))
    st.caption(
        f"30d · {vol.iloc[-1]:.1f}% · max {vol.max():.1f}% ({vol.idxmax():%Y-%m-%d})"
    )
    st.altair_chart(
        charts.lines(vol.to_frame("Volatility"), [charts.RED], ".1f", 200, area=True),
        width="stretch",
    )
    st.subheader(L("Monthly returns", "月次リターン"))
    st.pyplot(charts.monthly_heatmap(metrics.monthly_returns(close).loc[start.year :]))
    st.subheader(L("Largest drawdowns", "最大下落率"))
    st.dataframe(metrics.falls(close), hide_index=True)
    st.download_button(
        L("Download Excel", "Excelを保存"),
        report.workbook(
            close,
            start,
            *{
                "CSV": ("Uploaded series", "CSV file uploaded by the user"),
                "FRED": ("Nikkei 225", "FRED series NIKKEI225, Nikkei Inc."),
            }.get(mode, ("Fictional demo data", "Synthetic values made up for the demo. Not real prices.")),
        ),
        f"nikkei-{mode.split()[0]}-{day.date()}.xlsx",
    )
