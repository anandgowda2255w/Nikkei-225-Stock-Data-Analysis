# Demo and interview preparation

## Two minutes

**0:00–0:20** Open Forecast lab. “I wanted to know whether more complex models improve on simply predicting zero for tomorrow’s Nikkei return. I locked 488 trading sessions across 2024 and 2025. Every prediction uses information available by the previous close.”

**0:20–0:45** Compare Naive and LSTM. “LSTM improved mean absolute error by 0.0047 percentage points. That’s a very small difference.” Switch the metric to QLIKE. “ARIMA won this variance comparison. Chronos had the lowest absolute volatility error but the worst QLIKE.”

**0:45–1:10** Open Backtest. “We wait one close to execute, then charge for position changes. At zero costs LightGBM returned about 31% over the period. At ten basis points per side it returned about 6%. A simple buy-and-hold simulation returned about 50% after the same costs.”

**1:10–1:30** Open Drift monitor. “The 2025 second and fourth quarters crossed the default review threshold. A small quarterly sample makes this a reason to investigate.”

**1:30–1:50** Open Market & Excel. Choose ARIMA on the labelled synthetic series. Show the trend, Japanese market colours and editable workbook. “These examples work offline and are separate from the recorded market experiment.”

**1:50–2:00** Switch to 日本語. “The same research can be explained in Japanese. Model output cannot place trades or change a calculation. This is educational only.”

## Ten questions

1. **Why predict returns?** Closing prices have a moving level. Log returns describe the percentage move on a more comparable scale across years.
2. **How do you prevent look-ahead?** The input contains 64 previous returns. Each refit uses targets strictly before its quarter. Tests perturb a future observation and check earlier predictions.
3. **Why keep updating during the test?** On each forecast date, earlier observed test outcomes are legitimate history. The schedule and settings are fixed before testing.
4. **How is volatility observed?** Daily closes cannot reveal intraday realized variance. Squared close-to-close returns provide a noisy proxy for the conditional second moment.
5. **Why two volatility scores?** Absolute error measures typical magnitude misses. QLIKE penalizes small variance forecasts when large moves occur. A median forecast can do well on one metric and poorly on the other.
6. **How was ARIMA fit?** ARIMA(1,0,0) is an autoregression with an intercept. Conditional least squares fits it separately on returns and squared returns.
7. **What did Chronos add?** A frozen pretrained benchmark using median forecasts without local training. Its higher return error and QLIKE did not justify making it the default.
8. **How realistic is the backtest?** Signals trade one close later with explicit costs, including liquidation. The index itself cannot be traded directly. There are no dividends, tax, funding or tracking costs in this illustration.
9. **How do you detect drift?** Compare quarterly return bins to fixed pre-test deciles using a smoothed population stability index. Monitor forecast errors too before changing models.
10. **How do you reproduce results?** Verify the snapshot hash, run the fixed walk-forward protocol, log parameters and metrics in MLflow and compare with the committed aggregates. Timing can vary by machine.

## Resume examples

**English** — Built a bilingual Nikkei 225 forecasting dashboard comparing five models across 488 walk-forward test sessions. Tracked experiments in MLflow, monitored return distribution shifts and measured how delayed execution and trading costs changed simulated performance.

**日本語** — 日経平均株価の翌営業日リターンと変動性を予測する日英対応のアプリを開発。488営業日のウォークフォワード評価で5モデルを比較し、MLflowによる実験管理、分布変化の監視、取引費用を考慮したバックテストを実装。
