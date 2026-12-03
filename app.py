"""Start it with: streamlit run app.py"""
import pandas as pd
import streamlit as st

from nikkei import charts, data, metrics, report

PERIODS = {"1 year": 1, "5 years": 5, "10 years": 10, "20 years": 20, "Since 1985": None}

st.set_page_config(page_title="Nikkei 225", page_icon="📈", layout="centered")
load = st.cache_data(ttl=3600, show_spinner="Getting the latest prices…")(data.load)
make_report = st.cache_data(show_spinner="Preparing the report…")(report.workbook)

close = load()
latest, day = close.iloc[-1], close.index[-1]
peak = close.idxmax()

st.title(f"{latest:,.0f}", anchor=False)
change = (latest / close.iloc[-2] - 1) * 100
below = "its highest close ever" if peak == day else f"{(1 - latest / close[peak]) * 100:.1f}% below its highest close, {peak:%d %B %Y}"
st.markdown(f"Nikkei 225 on {day:%d %B %Y}: {'up' if change >= 0 else 'down'} {abs(change):.2f}% on the day, {below}.")

period = st.segmented_control("Period", PERIODS, default="5 years", label_visibility="collapsed") or "5 years"
start = day - pd.DateOffset(years=PERIODS[period]) if PERIODS[period] else close.index[0]

# Averages are worked out on the full history, so they are complete from the first day shown
st.subheader("Trend", anchor=False)
st.altair_chart(charts.lines(metrics.trend(close)[start:], [charts.INK, charts.RED, charts.BLUE], ",.0f", 380))

volatility = metrics.volatility(close)[start:].dropna()
st.subheader("Volatility", anchor=False)
st.markdown(f"Over 30 trading days, as a yearly rate. It is {volatility.iloc[-1]:.0f}% now and peaked at "
            f"{volatility.max():.0f}% in {volatility.idxmax():%B %Y}.")
st.altair_chart(charts.lines(volatility.to_frame("Volatility"), [charts.RED], ".0f", 220, area=True))

st.subheader("Monthly returns", anchor=False)
st.markdown("Percent change each month. Red is a rise and blue is a fall, as on Japanese price boards.")
st.pyplot(charts.monthly_heatmap(metrics.monthly_returns(close).loc[start.year:]))

st.subheader(f"Biggest falls since {close.index[0].year}", anchor=False)
dates = st.column_config.DateColumn(format="D MMM YYYY")
st.dataframe(metrics.falls(close), hide_index=True, placeholder="Not yet", column_config={
    "Peak": dates, "Lowest": dates, "Recovered": dates, "Fall %": st.column_config.NumberColumn(format="%.1f%%")})

st.download_button("Download the Excel report", make_report(close[start:]), f"nikkei225-{day:%Y-%m-%d}.xlsx", type="primary")
st.caption("Closing values: Nikkei Inc., through [FRED](https://fred.stlouisfed.org/series/NIKKEI225). For learning, not investment advice.")
