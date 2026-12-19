"""Personal research only. Keep Nikkei data local and respect publisher terms."""

from concurrent.futures import ThreadPoolExecutor
import re, subprocess
from pathlib import Path
import pandas as pd

URL = "https://indexes.nikkei.co.jp/en/nkave/statistics/dataload"


def month(pair):
    y, m = pair
    path = Path(f"data/{y}-{m:02}.html")
    if not path.exists():
        raw = subprocess.check_output(
            [
                "curl",
                "-fsSL",
                "--max-time",
                "45",
                "--retry",
                "2",
                f"{URL}?list=daily&year={y}&month={m}",
            ]
        ).decode()
    else:
        raw = path.read_text()
    cells = re.findall(r"<td>([^<]+)</td>", raw)
    rows = [
        (
            pd.to_datetime(cells[i], format="%b/%d/%Y"),
            float(cells[i + 4].replace(",", "")),
        )
        for i in range(0, len(cells), 5)
    ]
    if not 15 <= len(rows) <= 23 or any((d.year, d.month) != pair for d, _ in rows):
        raise ValueError(pair)
    path.write_text(raw)
    return rows


if __name__ == "__main__":
    Path("data").mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        rows = sum(
            pool.map(month, [(y, m) for y in range(2019, 2026) for m in range(1, 13)]),
            [],
        )
    pd.DataFrame(rows, columns=["date", "close"]).sort_values("date").to_csv(
        "data/archive.csv", index=False
    )
