# Nikkei 225 | Forecast lab

Can a model improve on a zero next-day return forecast, and does that help after trading costs? This Japanese and English Streamlit dashboard compares five models, simulates delayed trades and tracks shifts in the distribution of daily returns. Educational research only. No investment advice.

![Forecast dashboard](docs/forecast.png)

## Run

From the repository root run `docker compose up`. Open [localhost:8501](http://localhost:8501). No credentials, database or model download required. For native development use Python 3.12, `pip install -r requirements.txt`, then `streamlit run app.py`.

- **Forecast lab** shows the frozen historical experiment. Switch between validation and test metrics in the comparison chart.
- **Backtest** changes the one-way cost assumption across the same model signals.
- **Drift monitor** flags quarters above a user-selected population stability index (PSI).
- **Market & Excel** opens on clearly labelled fictional values. Choose FRED for the original history since 1985 or upload an authorized UTF-8 CSV with one `date` and one `close` column (other columns, such as `open`, are ignored and the order does not matter) and at least 201 distinct valid observations. Select Naive or ARIMA to estimate the next trading session. The other three models run in the research pipeline. Changing this series never changes the locked benchmark.
- **Guide** explains costs, variance scoring and drift in both languages.

The original 50/200-day trend, 30-day volatility annualized with 245 sessions, monthly heatmap with red gains and blue losses, drawdown recovery dates and editable Excel report remain available. FRED uses a 12-hour disk cache. When a download fails or the newest value is over 10 days old, the page says so. The Excel file has an About sheet naming the series and its source, so exported fictional values stay labelled. Uploads are limited to 5 MB and 50,000 rows. FRED returned HTTP 403 during development. No proprietary daily series is committed.

## Architecture

```mermaid
flowchart LR
    A[Official monthly archive] --> B[Local CSV and SHA-256 check]
    B --> C[64-session windows]
    C --> D[Expanding quarterly fits and frozen Chronos]
    D --> E[Next-session estimates]
    E --> F[Scores, delayed backtests, PSI]
    F --> G[Local MLflow]
    F --> H[Aggregate JSON]
    H --> I[Streamlit]
    J[Synthetic, FRED or local CSV] --> K[Charts and lightweight forecasts]
    K --> I
    K --> L[Excel]
    M[Optional fixed-question guide] --> I
```

## Measured comparison

[Nikkei Indexes daily archives](https://indexes.nikkei.co.jp/en/nkave/archives/data) supplied 1,707 closes from 4 January 2019 through 30 December 2025. Rights remain with Nikkei Inc. Observe its terms. [The lock](results/lock.json) was committed before fitting. Training begins in 2019, validation covers 246 sessions in 2023 and the locked test covers 488 sessions in 2024–2025. All dates refer to Tokyo trading sessions. Each prediction uses only earlier closes. At each quarter boundary the trainable models refit using all earlier eligible observations, including previously observed test outcomes. Timing is a single CPU run across both evaluation periods, including model setup and excluding weight download.

| Test model | Return MAE | RMSE | Direction | Vol MAE | QLIKE | Seconds |
|---|---:|---:|---:|---:|---:|---:|
| Naive | 1.01993 | 1.58258 | — | .90501 | 1.73902 | .03 |
| ARIMA | 1.01784 | 1.58103 | 54.10% | .78566 | 1.58528 | .04 |
| LightGBM | 1.01829 | 1.58721 | 55.12% | .81610 | 1.63205 | 2.96 |
| LSTM | 1.01521 | 1.58027 | 52.25% | .76787 | 1.74425 | 30.28 |
| Chronos-Bolt Small | 1.07760 | 1.73719 | 45.70% | .69446 | 2.82028 | 42.33 |

[Full measured results](results/metrics.json). Returns are 100 times the log price ratio. Absolute and root mean square errors use percentage points. Direction compares signs. The zero forecast abstains. The squared return is a noisy proxy for variance. Vol MAE compares forecast standard deviation with absolute return. QLIKE averages log(v) + r²/v with a variance floor of 0.0001. Lower is better.

- **Naive** uses zero and a trailing 20-session mean squared return. It is the low-cost default.
- **ARIMA(1,0,0)** uses conditional least squares with an intercept for each target. It had the lowest test QLIKE.
- **LightGBM** (MIT) uses lagged returns, squares and rolling statistics, with 50 trees for each target.
- **LSTM** (PyTorch, BSD-style) shares a 12-unit recurrent layer between return and positive variance heads. Its MAE gain over zero was only 0.00472 percentage points. It lost to zero on validation MAE. There is no demonstrated stable edge.
- **[Chronos-Bolt Small](https://huggingface.co/amazon/chronos-bolt-small)** (Apache-2.0) runs frozen on returns and squared returns. Its median squared-return prediction can underestimate large moves. It had the lowest Vol MAE and worst QLIKE. The pretraining corpus may overlap market history. Treat this as a retrospective comparison.

## Execution and drift

A positive prediction generated after close t enters at close t+1 and earns the following close-to-close return. The day the model forecast is therefore not itself traded: this is a cautious execution rule, not a test of the forecast on its own day. `simulate(..., delay=0)` in `nikkei/evaluate.py` runs that test once the local archive is rebuilt; it is not part of the published results. Other signals stay in cash. There is no leverage or shorting. Initial entry and final liquidation incur costs. The reference cost is five basis points in fees plus five in slippage per side. Figures below are cumulative simulations over the test period.

| Signal | Zero cost | 10 bp per side | Max drawdown at 10 bp | One-way trades |
|---|---:|---:|---:|---:|
| Naive / cash | 0% | 0% | 0% | 0 |
| ARIMA | 20.72% | 14.14% | −35.16% | 56 |
| LightGBM | 31.14% | 6.08% | −24.60% | 212 |
| LSTM | 44.39% | 34.89% | −26.11% | 68 |
| Chronos | 34.86% | 16.06% | −19.96% | 150 |
| Buy and hold | 50.43% | 50.13% | −26.26% | 2 |

**Buy and hold beat every model strategy.** The index is a hypothetical exposure. No dividends, tracking error, financing, interest, taxes or market impact are modelled. PSI uses pre-2024 return deciles and 0.5 pseudo-count smoothing. Q2 and Q4 of 2025 crossed 0.25. Quarterly samples are small. An alert prompts review and does not retrain automatically.

![Backtest](docs/backtest.png)

## Reproduce

Use the [free CPU notebook](notebooks/walk_forward.ipynb) or a separate Python 3.12 environment with curl and libgomp. Notebook cells were syntax checked. Training ran locally. Use the archive only where permitted. A changed publisher response will stop the fingerprint check. Keep the holdout fixed. The training packages are frozen at the measured versions, some with published security advisories: use a separate environment.

```sh
pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-training.txt
python -m nikkei.archive
python -m nikkei.forecast Naive ARIMA LightGBM LSTM Chronos
python -m nikkei.evaluate --track
python -m pytest -q
```

Set CHRONOS_PATH to a local snapshot or CHRONOS_MODEL to a compatible model in the training shell. The measured snapshot was a910a04544e1ca518777f0ebc30f0ca2a0ea08bb. Partial runs stay in ignored data/. An unavailable model cannot silently replace a benchmark row. The app can still serve the shipped aggregates. MLflow stores five runs in experiments.db. With the full MLflow package, run `mlflow ui --backend-store-uri sqlite:///experiments.db`. CI checks the deterministic calculations, Docker startup, both languages, navigation and Excel download. CI does not retrain.

## Optional one-key guide

Copy .env.example to .env locally, set LLM_API_KEY and LLM_MODEL, then run `docker compose up -d --force-recreate`. Provider detection recognizes Groq, Gemini, OpenRouter and OpenAI project keys. Set LLM_PROVIDER explicitly for ambiguous keys, or LLM_BASE_URL for a trusted compatible endpoint. Hosted calls can cost money. No paid inference was used. Only a fixed glossary question goes to the model when the user selects the check button. Responses must match the reviewed concept ID. All explanations are prewritten. Prices, personal data and uploads stay outside the model request. Offline mode provides the same definitions.

[Demo and 10 interview answers](docs/interview.md) · [Japanese view](docs/ja.png) · [Synthetic market demo](docs/market.png) · [Drift](docs/drift.png) · [Guide](docs/guide.png)

## 日本語概要

日経平均株価の翌営業日リターンと変動性を5手法で比較しました。2024〜2025年の488営業日では、LSTMの平均絶対誤差はゼロ予測より約0.0047ポイント小さくなりました。一方、約定の遅れと片道10bpの費用を考慮すると、全モデル戦略が買い持ちを下回りました。実測評価と合成デモは別画面で確認できます。教育用の分析であり、投資助言ではありません。
