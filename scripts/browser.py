import os
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch(
        executable_path=os.getenv("CHROME_PATH"), args=["--no-sandbox"]
    )
    page = b.new_page(viewport=dict(width=1440, height=980))
    page.set_default_timeout(55000)
    page.goto(os.getenv("APP_URL", "http://localhost:8501"))
    for choice, title, name in [
        ("Forecast lab", "Next-session forecasts", "forecast"),
        ("Backtest", "Trading costs and delayed execution", "backtest"),
        ("Drift monitor", "Return distribution shift", "drift"),
        ("Market & Excel", "Largest drawdowns", "market"),
        ("Guide", "Metric guide", "guide"),
        ("日本語", "翌営業日の予測", "ja"),
    ]:
        if name != "forecast":
            page.get_by_text(choice, exact=True).first.click()
        page.get_by_role("heading", name=title).first.wait_for()
        if name in ("forecast", "ja"):
            page.locator('[data-testid="stMetricValue"]').first.wait_for()
        if name in ("forecast", "ja", "backtest", "drift", "market"):
            page.locator("canvas").first.wait_for(state="attached")
        page.wait_for_timeout(3500 if os.getenv("CAPTURE") else 900)
        assert not page.locator('[data-testid="stException"]').count()
        if name == "market":
            with page.expect_download() as download:
                page.get_by_text("Download Excel", exact=True).first.click()
            assert download.value.path().read_bytes()[:2] == b"PK"
        if os.getenv("CAPTURE"):
            page.screenshot(path="docs/" + name + ".png")
        print(name, flush=True)
    b.close()
