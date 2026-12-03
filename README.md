# Nikkei 225 Stock Data Analysis

日経225株価データ分析および可視化

Forty years of Japan's main stock index: its trend, volatility, monthly returns and biggest falls, with an Excel report.

![Trend and volatility of the Nikkei 225](docs/trend.jpg)

## Run it

You need Python 3.12 or newer.

```bash
pip install -r requirements.txt
streamlit run app.py
```

The latest closing values are downloaded when the app starts and kept for 12 hours.

## What it shows

- **Trend:** the closing value with its 50-day and 200-day averages.
- **Volatility:** how much the index moved over 30 trading days, as a yearly rate.
- **Monthly returns:** a heatmap in Japanese market colours, where red is a rise and blue is a fall.
- **Biggest falls:** each peak, the lowest point after it, and when the index recovered.
- **Excel report:** the same numbers with an editable chart, ready for Power BI.

## Where things are

| File | Contents |
| --- | --- |
| `nikkei/data.py` | Download and cleaning |
| `nikkei/metrics.py` | Every calculation |
| `nikkei/charts.py` | Altair and Seaborn charts |
| `nikkei/report.py` | Excel report |
| `app.py` | The page |

Run the tests with `pytest`.

The closing values belong to Nikkei Inc. and come through [FRED](https://fred.stlouisfed.org/series/NIKKEI225), so they aren't stored in this repo. This project is for learning and isn't investment advice.
