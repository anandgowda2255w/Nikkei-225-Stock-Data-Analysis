"""The analysis as an Excel workbook, with a chart that stays editable."""
import io

import pandas as pd
from openpyxl.chart import LineChart, Reference
from openpyxl.formatting.rule import ColorScaleRule

from . import metrics


def workbook(close: pd.Series, start=None, title="Nikkei 225", source="") -> bytes:
    """``title`` names the series on the chart; ``source`` says where the values came from."""
    daily = metrics.trend(close).assign(**{"Volatility %": metrics.volatility(close)}).round(2)
    daily = daily.loc[start:]
    daily.index = daily.index.date
    visible = close.loc[start:]
    returns = metrics.monthly_returns(visible).round(1)
    falls = metrics.falls(visible).round({"Fall %": 1})
    for column in ("Peak", "Lowest", "Recovered"):
        falls[column] = falls[column].dt.date

    about = pd.DataFrame(
        [
            ("Series", title),
            ("Source", source or "Not stated"),
            ("First date", str(visible.index[0].date())),
            ("Last date", str(visible.index[-1].date())),
            ("Created", str(pd.Timestamp.now().date())),
            ("Note", "Educational research only. No investment advice."),
        ],
        columns=["Item", "Value"],
    )

    file = io.BytesIO()
    with pd.ExcelWriter(file, engine="openpyxl") as writer:
        daily.to_excel(writer, sheet_name="Daily", index_label="Date")
        returns.to_excel(writer, sheet_name="Monthly returns %")
        falls.to_excel(writer, sheet_name="Biggest falls", index=False)
        about.to_excel(writer, sheet_name="About", index=False)
        for sheet in writer.sheets.values():
            sheet.freeze_panes = "B2"
            for column in sheet.columns:
                sheet.column_dimensions[column[0].column_letter].width = 16
        writer.sheets["About"].column_dimensions["B"].width = 70

        sheet = writer.sheets["Daily"]
        chart = LineChart()
        chart.title, chart.width, chart.height = title, 30, 14
        chart.add_data(Reference(sheet, min_col=2, max_col=4, min_row=1, max_row=sheet.max_row), titles_from_data=True)
        chart.set_categories(Reference(sheet, min_col=1, min_row=2, max_row=sheet.max_row))
        chart.x_axis.number_format, chart.x_axis.delete, chart.y_axis.delete = "yyyy-mm", False, False
        chart.x_axis.tickLblSkip = max(sheet.max_row // 12, 1)
        for series in chart.series:
            series.smooth = False
        sheet.add_chart(chart, "H2")

        sheet = writer.sheets["Monthly returns %"]
        sheet.conditional_formatting.add(f"B2:M{sheet.max_row}", ColorScaleRule(
            start_type="num", start_value=-12, start_color="2563A8", mid_type="num", mid_value=0, mid_color="F1EFEB",
            end_type="num", end_value=12, end_color="C8321E"))
    return file.getvalue()
