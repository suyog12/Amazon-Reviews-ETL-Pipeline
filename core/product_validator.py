# amazon_product_fetcher.py
import asyncio
import os
import random
import logging
from typing import List, Dict, Optional
import psycopg2
from dotenv import load_dotenv
from playwright.async_api import async_playwright, Browser, Page, BrowserContext

# Load env
load_dotenv()

# --- Environment Variables ---
PG_HOST = os.getenv("PG_HOST")
PG_PORT = os.getenv("PG_PORT", "5432")
PG_DATABASE = os.getenv("PG_DATABASE")
PG_USER = os.getenv("PG_USER")
PG_PASSWORD = os.getenv("PG_PASSWORD")
PG_SSLMODE = os.getenv("PG_SSLMODE", "require")
PG_SSLROOTCERT = os.getenv("PG_SSLROOTCERT", "ca.pem")

BATCH_SIZE = int(os.getenv("BATCH_SIZE", "50"))
COOLDOWN_SECONDS = int(os.getenv("COOLDOWN_SECONDS", "180"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
HEADLESS = os.getenv("HEADLESS", "true").lower() in ("1", "true", "yes")
PLAYWRIGHT_PROXY = os.getenv("PLAYWRIGHT_PROXY")

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/15.1 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0",
]

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

# --- DB Connection ---
def connect_db():
    global conn, cur
    conn = psycopg2.connect(
        host=PG_HOST,
        dbname=PG_DATABASE,
        user=PG_USER,
        password=PG_PASSWORD,
        port=PG_PORT,
        sslmode=PG_SSLMODE,
        sslrootcert=PG_SSLROOTCERT,
    )
    conn.autocommit = True
    cur = conn.cursor()
    logger.info("Secure connection established.")

def ensure_db_alive():
    global conn, cur
    try:
        if conn.closed:
            logger.warning("[DB] Connection closed. Reconnecting...")
            connect_db()
        elif cur.closed:
            logger.warning("[DB] Cursor closed. Recreating cursor...")
            cur = conn.cursor()
    except Exception as e:
        logger.error(f"[DB] Reconnection failed: {e}")
        connect_db()

try:
    connect_db()
except Exception as e:
    raise SystemExit(f"[ERROR] Database connection failed: {e}")

# --- Utility Helpers ---
def human_delay(min_ms=800, max_ms=2200):
    return random.uniform(min_ms / 1000.0, max_ms / 1000.0)

async def human_like_interact(page: Page):
    try:
        w = page.viewport_size["width"] if page.viewport_size else 1366
        h = page.viewport_size["height"] if page.viewport_size else 768
        for _ in range(random.randint(1, 3)):
            await page.mouse.move(random.randint(50, w - 50), random.randint(50, h - 50))
            await asyncio.sleep(random.uniform(0.05, 0.25))
        await page.mouse.wheel(0, random.randint(50, 400))
        await asyncio.sleep(random.uniform(0.2, 0.8))
    except Exception:
        pass

async def create_context(browser: Browser, ua=None, tz=None, viewport=None) -> BrowserContext:
    ua = ua or random.choice(USER_AGENTS)
    viewport = viewport or {"width": random.randint(1200, 1400), "height": random.randint(700, 900)}
    tz = tz or random.choice(["America/New_York", "America/Los_Angeles", "Europe/London"])
    context = await browser.new_context(
        user_agent=ua,
        locale="en-US",
        timezone_id=tz,
        viewport=viewport,
        extra_http_headers={
            "Accept-Language": "en-US,en;q=0.9",
            "Upgrade-Insecure-Requests": "1"
        },
    )
    try:
        await context.add_cookies([
            {"name": "lc-main", "value": "en_US", "domain": ".amazon.com", "path": "/"},
            {"name": "i18n-prefs", "value": "USD", "domain": ".amazon.com", "path": "/"},
        ])
    except Exception:
        pass
    return context

# --- Scraper Core ---
async def fetch_product_details(pid: str, page: Page, max_attempts: int = MAX_RETRIES) -> Dict:
    """Scrape title/stock while differentiating genuine 404 vs anti-bot."""
    url = f"https://www.amazon.com/dp/{pid}"
    for attempt in range(1, max_attempts + 1):
        try:
            await page.goto(url, timeout=60000, wait_until="domcontentloaded")
            await asyncio.sleep(human_delay(1500, 4000))
            await human_like_interact(page)
            html = await page.content()
            low = html.lower()

            # --- Anti-bot detection ---
            if any(x in low for x in ["enter the characters", "type the characters", "unusual traffic", "robot check", "captcha"]):
                logger.warning(f"[BOT BLOCK] {pid} - Anti-bot page detected (attempt {attempt}). Retrying...")
                await asyncio.sleep(random.uniform(30, 90))
                if attempt == max_attempts:
                    return {"title": "Page Not Found", "in_stock": None, "product_found": False, "bot_blocked": True}
                continue

            # --- Genuine 404 or missing listing ---
            if any(x in low for x in ["looking for something?", "we couldn't find that page", "sorry! we couldn't find that page", "did not match any products"]):
                logger.info(f"[NOT FOUND] {pid} genuinely missing.")
                return {"title": "Page Not Found", "in_stock": None, "product_found": False, "bot_blocked": False}

            # --- Extract product title ---
            title, product_found = None, False
            title_el = await page.query_selector("#productTitle")
            if title_el:
                t = (await title_el.text_content() or "").strip()
                if t:
                    title = t
                    product_found = True
            if not title:
                t = (await page.title() or "").strip()
                if t and "amazon.com" not in t.lower():
                    title = t
                    product_found = True

            # --- Extract stock info ---
            stock_text, in_stock = "", None
            for sel in ["#availability span", ".a-color-price", ".a-color-state", "div#availability"]:
                el = await page.query_selector(sel)
                if el:
                    txt = (await el.text_content() or "").strip()
                    if txt:
                        stock_text = txt.lower()
                        break
            if "in stock" in stock_text:
                in_stock = True
            elif any(k in stock_text for k in ["out of stock", "unavailable", "currently unavailable"]):
                in_stock = False

            # --- Fallback: still no title -> anti-bot disguised ---
            if not title or title.lower() == "page not found":
                logger.warning(f"[WARN] {pid} empty or invalid title, retrying (attempt {attempt})...")
                await asyncio.sleep(random.uniform(15, 45))
                if attempt == max_attempts:
                    return {"title": "Page Not Found", "in_stock": None, "product_found": False, "bot_blocked": True}
                continue

            return {"title": title, "in_stock": in_stock, "product_found": product_found, "bot_blocked": False}

        except Exception as e:
            logger.warning(f"[ERROR] {pid} attempt {attempt} failed: {e}")
            await asyncio.sleep(min(90, (2 ** attempt) + random.random() * 5))

    return {"title": "Page Not Found", "in_stock": None, "product_found": False, "bot_blocked": True}

# --- Retry Helper ---
async def process_batch_list(product_list: List[str]):
    if not product_list:
        return
    async with async_playwright() as p:
        engines = ["chromium", "firefox"]
        engine_index = 0
        for batch_start in range(0, len(product_list), BATCH_SIZE):
            ensure_db_alive()
            batch = product_list[batch_start: batch_start + BATCH_SIZE]
            engine = engines[engine_index % len(engines)]
            engine_index += 1
            logger.info(f"[RETRY] Processing retry batch #{batch_start // BATCH_SIZE + 1} ({len(batch)} items) via {engine}")

            browser = await getattr(p, engine).launch(headless=HEADLESS, args=["--no-sandbox", "--disable-dev-shm-usage"])
            context = await create_context(browser)
            page = await context.new_page()

            for pid in batch:
                await asyncio.sleep(human_delay(300, 1200))
                details = await fetch_product_details(pid, page)
                ensure_db_alive()
                cur.execute("""
                    UPDATE product_catalog
                    SET product_name = %s,
                        in_stock = %s,
                        product_found = %s,
                        bot_blocked = %s,
                        last_checked = NOW()
                    WHERE product_id = %s;
                """, (details["title"], details["in_stock"], details["product_found"], details["bot_blocked"], pid))
                logger.info(f"[RETRY] Updated {pid} → {details['title']}")

            await context.close()
            await browser.close()
            if batch_start + BATCH_SIZE < len(product_list):
                cooldown = COOLDOWN_SECONDS + random.randint(-15, 15)
                logger.info(f"[RETRY] Sleeping {cooldown}s before next retry batch...")
                await asyncio.sleep(cooldown)

# --- Main Validation ---
async def validate_products():
    cur.execute("""
        CREATE TABLE IF NOT EXISTS product_catalog (
            product_id TEXT PRIMARY KEY,
            product_name TEXT,
            in_stock BOOLEAN,
            product_found BOOLEAN,
            bot_blocked BOOLEAN DEFAULT FALSE,
            last_checked TIMESTAMP DEFAULT NOW()
        );
    """)
    logger.info("[INFO] Verified/created product_catalog table.")

    # --- Recheck old failures first ---
    cur.execute("""
        SELECT product_id FROM product_catalog
        WHERE bot_blocked = TRUE OR product_name ILIKE '%%Page Not Found%%'
        ORDER BY last_checked ASC;
    """)
    retry_rows = [r[0] for r in cur.fetchall()]
    if retry_rows:
        logger.info(f"[RETRY] Found {len(retry_rows)} bot-blocked/'Page Not Found' entries to recheck first.")
        await process_batch_list(retry_rows)
    else:
        logger.info("[RETRY] No failed or blocked entries to retry.")

    # --- Resume new items ---
    cur.execute("SELECT DISTINCT productid FROM amazon_reviews_etl;")
    all_ids = [r[0] for r in cur.fetchall() if r and r[0]]
    cur.execute("SELECT product_id FROM product_catalog;")
    done_ids = {r[0] for r in cur.fetchall()}
    remaining_ids = [pid for pid in all_ids if pid not in done_ids]

    total_all, total_done, total_remaining = len(all_ids), len(done_ids), len(remaining_ids)
    logger.info("═════════════════════════════════════════════════════════════════════")
    logger.info(f"TOTAL PRODUCTS IN SOURCE: {total_all:,}")
    logger.info(f"ALREADY PROCESSED:         {total_done:,}")
    logger.info(f"REMAINING TO PROCESS:     {total_remaining:,}")
    logger.info(f"STARTING FROM ITEM #:     {total_done + 1:,}")
    logger.info("═════════════════════════════════════════════════════════════════════")

    if not remaining_ids:
        logger.info("[INFO] All products already processed.")
        return

    async with async_playwright() as p:
        engines = ["chromium", "firefox"]
        engine_index = 0
        processed_count = total_done

        for batch_start in range(0, total_remaining, BATCH_SIZE):
            ensure_db_alive()
            batch = remaining_ids[batch_start: batch_start + BATCH_SIZE]
            engine = engines[engine_index % len(engines)]
            engine_index += 1

            logger.info(f"-------------------------------------------------------------------")
            logger.info(f"Starting Batch #{batch_start // BATCH_SIZE + 1}")
            logger.info(f"Engine: {engine}")
            logger.info(f"Batch Size: {len(batch)} items")
            logger.info(f"Starting Global Index: {total_done + batch_start + 1:,}")
            logger.info(f"Estimated Remaining: {total_remaining - batch_start:,}")
            logger.info(f"-------------------------------------------------------------------")

            browser = await getattr(p, engine).launch(headless=HEADLESS, args=["--no-sandbox", "--disable-dev-shm-usage"])
            context = await create_context(browser)
            page = await context.new_page()

            for pid in batch:
                await asyncio.sleep(human_delay(300, 1200))
                details = await fetch_product_details(pid, page)
                ensure_db_alive()
                cur.execute("""
                    INSERT INTO product_catalog (product_id, product_name, in_stock, product_found, bot_blocked, last_checked)
                    VALUES (%s, %s, %s, %s, %s, NOW())
                    ON CONFLICT (product_id) DO UPDATE SET
                        product_name = EXCLUDED.product_name,
                        in_stock = EXCLUDED.in_stock,
                        product_found = EXCLUDED.product_found,
                        bot_blocked = EXCLUDED.bot_blocked,
                        last_checked = NOW();
                """, (pid, details["title"], details["in_stock"], details["product_found"], details["bot_blocked"]))
                processed_count += 1
                logger.info(f"Processed {pid} → {details['title']} | In Stock: {details['in_stock']} ({processed_count})")

            await context.close()
            await browser.close()
            if batch_start + BATCH_SIZE < total_remaining:
                cooldown = COOLDOWN_SECONDS + random.randint(-20, 20)
                logger.info(f"[INFO] Batch complete. Sleeping {cooldown}s before next batch...")
                await asyncio.sleep(cooldown)

    logger.info("[INFO] Completed product validation.")

# --- Entrypoint ---
if __name__ == "__main__":
    try:
        asyncio.run(validate_products())
    finally:
        try:
            cur.close()
            conn.close()
            logger.info("DB connection closed.")
        except Exception:
            pass