import asyncio
import hashlib
import logging
from datetime import datetime
import pandas as pd
from playwright.async_api import async_playwright
from .models import WhaleOverview, WhaleActivity, WhaleTopPosition
from .database import SessionLocal

def clean_column_name(name):
    if not name or pd.isna(name):
        return "unknown"
    clean_name = str(name).strip()
    clean_name = clean_name.replace("%", "").replace("(", "").replace(")", "")
    clean_name = clean_name.replace(" ", "_")
    return clean_name

def parse_overview_data_intelligently(labels, values):
    parsed_data = {}
    for i, (label, value) in enumerate(zip(labels, values)):
        if label and value:
            parsed_data[label.strip()] = value.strip()
    return parsed_data

async def scrape_overview(page):
    await page.wait_for_selector("div.MuiCard-root", timeout=30000)
    cards = await page.query_selector_all("div.MuiCard-root")
    all_labels, all_values = [], []
    for card in cards:
        labels = await card.eval_on_selector_all("div.font3", "els => els.map(e => e.innerText.trim())")
        values = await card.eval_on_selector_all("div.Number", "els => els.map(e => e.innerText.trim())")
        all_labels.extend(labels)
        all_values.extend(values)
    parsed_data = parse_overview_data_intelligently(all_labels, all_values)
    return pd.DataFrame([parsed_data]) if parsed_data else pd.DataFrame()

async def scrape_latest_whales(page, max_rows=None):
    headers = ["Address", "Symbol", "Activity", "Position", "Price", "Time"]
    await page.wait_for_selector("div.hyperliquid-live-table", timeout=30000)
    row_elements = await page.query_selector_all("div.hyperliquid-live-table")
    if max_rows:
        row_elements = row_elements[:max_rows]
    rows = []
    for row_element in row_elements:
        cells = await row_element.query_selector_all(":scope div.MuiGrid-container > div")
        if len(cells) == 6:
            texts = [await cell.inner_text() for cell in cells]
            rows.append([t.strip() for t in texts])
    return pd.DataFrame(rows, columns=headers) if rows else pd.DataFrame()

async def scrape_bottom_table(page):
    await page.wait_for_selector("div.ant-table-header table", timeout=30000)
    await page.wait_for_selector("div.ant-table-body table", timeout=30000)
    headers = await page.eval_on_selector_all(
        "div.ant-table-header table thead th",
        "ths => ths.map(th => th.innerText.trim()).filter(text => text.length > 0)"
    )
    if not headers or len(headers) < 5:
        headers = ["#", "User", "Symbol", "Side", "Position", "Unrealized PNL", "Entry Price", "Liq.Price", "Margin", "Funding Fee", "Current Price", "Entry Time"]
    rows = await page.eval_on_selector_all(
        "div.ant-table-body table tbody tr",
        "trs => trs.map(tr => Array.from(tr.querySelectorAll('td')).map(td => td.innerText.trim()))"
    )
    if rows and len(rows[0]) > len(headers):
        headers.extend([f"Column_{i}" for i in range(len(headers), len(rows[0]))])
    elif rows and len(rows[0]) < len(headers):
        headers = headers[:len(rows[0])]
    return pd.DataFrame(rows, columns=headers) if rows else pd.DataFrame()

async def fetch_all():
    URL = "https://www.coinglass.com/hyperliquid"
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(viewport={'width': 1920, 'height': 1080})
        page = await context.new_page()
        await page.goto(URL, timeout=30000, wait_until="networkidle")
        df_overview = await scrape_overview(page)
        df_whales = await scrape_latest_whales(page)
        df_bottom = await scrape_bottom_table(page)
        await browser.close()
        return df_overview, df_whales, df_bottom

def hash_whale_activity(row):
    relevant = f"{row['Address'].lower()}|{row['Symbol'].upper()}|{row['Activity'].lower()}|{row['Position']}|{row['Price']}"
    return hashlib.md5(relevant.encode()).hexdigest()

def hash_top_position(row):
    relevant = f"{row.get('User','').lower()}|{row.get('Symbol','').upper()}|{row.get('Side','').lower()}|{row.get('Position','')}|{row.get('Entry Price','')}"
    return hashlib.md5(relevant.encode()).hexdigest()

def save_to_db():
    session = SessionLocal()
    try:
        logging.info("Iniciando scraping de Whale Data...")
        df_overview, df_whales, df_bottom = asyncio.run(fetch_all())
        # Save overview (snapshot)
        if not df_overview.empty:
            logging.info(f"Overview obtenido: columnas={list(df_overview.columns)} valores={df_overview.iloc[0].to_dict()}")
            overview = WhaleOverview(timestamp=datetime.utcnow(), data=df_overview.iloc[0].to_dict())
            session.add(overview)
        else:
            logging.warning("No se obtuvieron datos de overview.")
        # Save whale activity (dedup, limit 100)
        if not df_whales.empty:
            new_activities = 0
            for _, row in df_whales.iterrows():
                h = hash_whale_activity(row)
                exists = session.query(WhaleActivity).filter_by(hash=h).first()
                if not exists:
                    wa = WhaleActivity(
                        timestamp=datetime.utcnow(),
                        address=row['Address'],
                        symbol=row['Symbol'],
                        activity=row['Activity'],
                        position=row['Position'],
                        price=row['Price'],
                        time_str=row['Time'],
                        hash=h
                    )
                    session.add(wa)
                    new_activities += 1
            logging.info(f"Nuevas whale activities guardadas: {new_activities}")
            # Limitar historial
            ids = [r[0] for r in session.query(WhaleActivity.id).order_by(WhaleActivity.timestamp.desc()).all()]
            if len(ids) > 100:
                for old_id in ids[100:]:
                    session.query(WhaleActivity).filter_by(id=old_id).delete()
                logging.info(f"Whale activity: historial recortado a 100 entradas.")
        else:
            logging.warning("No se obtuvieron datos de whale activity.")
        # Save top positions (dedup, limit 200)
        if not df_bottom.empty:
            new_positions = 0
            for _, row in df_bottom.iterrows():
                h = hash_top_position(row)
                exists = session.query(WhaleTopPosition).filter_by(hash=h).first()
                if not exists:
                    wtp = WhaleTopPosition(
                        timestamp=datetime.utcnow(),
                        user=row.get('User',''),
                        symbol=row.get('Symbol',''),
                        side=row.get('Side',''),
                        position=row.get('Position',''),
                        entry_price=row.get('Entry Price',''),
                        extra=row.to_dict(),
                        hash=h
                    )
                    session.add(wtp)
                    new_positions += 1
            logging.info(f"Nuevas top positions guardadas: {new_positions}")
            # Limitar historial
            ids = [r[0] for r in session.query(WhaleTopPosition.id).order_by(WhaleTopPosition.timestamp.desc()).all()]
            if len(ids) > 200:
                for old_id in ids[200:]:
                    session.query(WhaleTopPosition).filter_by(id=old_id).delete()
                logging.info(f"Top positions: historial recortado a 200 entradas.")
        else:
            logging.warning("No se obtuvieron datos de top positions.")
        session.commit()
        logging.info("Scraping y guardado de Whale Data completado exitosamente.")
    except Exception as e:
        session.rollback()
        logging.error(f"Error guardando datos de whale scraper: {e}")
        import traceback
        logging.error(traceback.format_exc())
    finally:
        session.close()
