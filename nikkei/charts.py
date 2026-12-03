"""Charts. In Japan red means a rise and blue a fall, so these follow that."""
import altair as alt
import pandas as pd
import seaborn as sns
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure

RED, BLUE, INK, GREY = "#c8321e", "#2563a8", "#22201d", "#8a857d"
RISE_FALL = LinearSegmentedColormap.from_list("rise_fall", [BLUE, "#f1efeb", RED])
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def lines(table: pd.DataFrame, colours: list[str], number: str, height: int, area: bool = False) -> alt.LayerChart:
    """Lines that share a vertical marker and show every value for the day under the pointer."""
    names = list(table.columns)
    wide = table.reset_index()
    x = alt.X("date:T", title=None, axis=alt.Axis(grid=False))
    base = alt.Chart(wide).transform_fold(names, ["series", "value"]).encode(
        x=x, y=alt.Y("value:Q", title=None, scale=alt.Scale(zero=area), axis=alt.Axis(format=number)),
        color=alt.Color("series:N", scale=alt.Scale(domain=names, range=colours), sort=names,
                        legend=alt.Legend(title=None, orient="top") if len(names) > 1 else None))
    hover = alt.selection_point(on="pointerover", nearest=True, fields=["date"], empty=False, clear="pointerout")
    marker = alt.Chart(wide).mark_rule(color=GREY).encode(
        x=x, opacity=alt.condition(hover, alt.value(1), alt.value(0)),
        tooltip=[alt.Tooltip("date:T", title="Date"), *[alt.Tooltip(f"{n}:Q", format=number) for n in names]],
    ).add_params(hover)
    layers = [base.mark_line(strokeWidth=2, strokeJoin="round"), marker]
    if area:
        layers.insert(0, base.mark_area(opacity=0.12))
    return alt.layer(*layers).properties(height=height)


def monthly_heatmap(returns: pd.DataFrame) -> Figure:
    figure = Figure(figsize=(11, 0.42 * len(returns) + 0.6), layout="constrained")
    axes = figure.subplots()
    sns.heatmap(returns.sort_index(ascending=False), cmap=RISE_FALL, center=0, vmin=-12, vmax=12, annot=True, fmt=".1f",
                linewidths=2, linecolor="white", cbar=False, ax=axes, annot_kws={"size": 9.5})
    axes.set(xlabel="", ylabel="", xticklabels=[MONTHS[m - 1] for m in returns.columns])
    axes.tick_params(length=0, labeltop=True, labelbottom=False, rotation=0, labelcolor=INK)
    return figure
