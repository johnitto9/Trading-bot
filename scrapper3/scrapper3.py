import asyncio
import json
import logging
from playwright.async_api import async_playwright, Page
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

URL = "https://www.coinglass.com/hyperliquid"
TIMEOUT = 30000  # ms

# ----------------------------
# Scrape overview panels
# ----------------------------
async def scrape_overview(page: Page) -> pd.DataFrame:
    await page.wait_for_selector("div.MuiCard-root", timeout=TIMEOUT)
    cards = await page.query_selector_all("div.MuiCard-root")
    overview = {}
    for card in cards:
        labels = await card.eval_on_selector_all("div.font3", "els => els.map(e=>e.innerText.trim())")
        values = await card.eval_on_selector_all("div.Number", "els => els.map(e=>e.innerText.trim())")
        for lbl, val in zip(labels, values):
            overview[lbl] = val
    # Convertir a DataFrame de una sola fila
    df = pd.DataFrame([overview])
    # Quedarnos con las primeras 10 columnas (o menos si hay menos)
    return df.iloc[:, :10]

# ----------------------------
# Scrape Latest Whale Activity
# ----------------------------
async def scrape_latest_whales(page: Page, max_rows: int | None = None) -> pd.DataFrame:
    headers = ["Address", "Symbol", "Activity", "Position", "Price", "Time"]
    await page.wait_for_selector("div.hyperliquid-live-table", timeout=TIMEOUT)
    rows = []
    row_els = await page.query_selector_all("div.hyperliquid-live-table")
    if max_rows is not None:
        row_els = row_els[:max_rows]
    for row in row_els:
        cells = await row.query_selector_all(":scope div.MuiGrid-container > div")
        if len(cells) != 6:
            continue
        texts = [await cell.inner_text() for cell in cells]
        rows.append([t.strip() for t in texts])
    df = pd.DataFrame(rows, columns=headers)
    # Quedarnos con las primeras 10 columnas (en este caso hasta 6)
    return df.iloc[:, :10]

# ----------------------------
# Scrape bottom Ant-Design table
# ----------------------------
async def scrape_bottom_table(page: Page) -> pd.DataFrame:
    await page.wait_for_selector("div.ant-table-header table", timeout=TIMEOUT)
    await page.wait_for_selector("div.ant-table-body table", timeout=TIMEOUT)
    headers = await page.eval_on_selector_all(
        "div.ant-table-header table thead th",
        "ths => ths.map(th => th.innerText.trim())"
    )
    rows = await page.eval_on_selector_all(
        "div.ant-table-body table tbody tr",
        "trs => trs.map(tr => Array.from(tr.querySelectorAll('td')).map(td=>td.innerText.trim()))"
    )
    df = pd.DataFrame(rows, columns=headers)
    # Recortar a las primeras 10 columnas disponibles
    return df.iloc[:, :10]

# ----------------------------
# Main
# ----------------------------
async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        logging.info(f"Navegando a {URL}…")
        await page.goto(URL, timeout=TIMEOUT, wait_until="networkidle")

        # 1) Overview
        df_overview = await scrape_overview(page)
        logging.info("Resumen (primeras 10 cols):")
        print(df_overview)
        df_overview.to_csv("overview_first10.csv", index=False)

        # 2) Latest Whale Activity (todas las filas dinámicas, hasta 10 cols)
        df_whales = await scrape_latest_whales(page, max_rows=None)
        logging.info("Latest Whale Activity (primeras 10 cols):")
        print(df_whales.head())
        df_whales.to_csv("latest_whales_first10.csv", index=False)

        # 3) Bottom Table (Top Positions)
        df_bottom = await scrape_bottom_table(page)
        logging.info("Bottom Table (primeras 10 cols):")
        print(df_bottom.head())
        df_bottom.to_csv("top_positions_first10.csv", index=False)

        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
