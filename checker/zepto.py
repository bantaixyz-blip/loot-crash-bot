"""Zepto checker - no login needed for search / product pages.

Zepto product pages are at zepto.com/pn/<slug>/pvid/<id>.
Search page: https://www.zepto.com/search?query=<query>
Real deals found this way on 7 Dec 2026 in Mumbai
(8-12 min delivery): Zoro belt Rs 259 vs Rs 2,998 (91%),
Trajectory eye mask Rs 109 vs Rs 1,200 (90%), rain poncho Rs 87.
PAN-INDIA RULE: Zepto is hyperlocal (city/store stock), so these
deals are skipped by the bot - only pan-India deals are posted.
"""
import logging
import time
from urllib.parse import quote_plus

from .base import fetch, parse_price, discount_pct, is_crash_deal, clean_url

log = logging.getLogger(__name__)
SITE = "Zepto"
BASE = "https://www.zepto.com"


def _product_from_page(url: str, pincode: str) -> dict | None:
    soup = fetch(url)
    if soup is None:
        return None
    text = soup.get_text(" ", strip=True)
    if "Add to Cart" not in text and "ADD" not in text:
        return None

    title_el = soup.find("h1") or soup.find("title")
    name = title_el.get_text(" ", strip=True) if title_el else ""
    name = name.replace(" | Buy Online at Best Price | Zepto", "")
    if not name:
        return None

    # Zepto shows sale price prominently and MRP struck through.
    # Read all ₹ amounts on the page: smallest plausible is sale,
    # largest is MRP. Only trust it when both are present.
    amounts = [parse_price(m) for m in
               __import__("re").findall(r"₹\s*([\d,]+)", text)]
    amounts = [a for a in amounts if a > 0]
    if len(amounts) < 2:
        return None
    sale, mrp = min(amounts), max(amounts)
    if sale >= mrp:
        return None

    deal = {
        "site": SITE,
        "name": name[:200],
        "mrp": mrp,
        "sale_price": sale,
        "discount_pct": discount_pct(mrp, sale),
        "url": clean_url(url, BASE),
        "image_url": "",
        "in_stock": True,
        "pan_india": False,  # PAN-INDIA RULE: hyperlocal, city/store-
        # limited stock - anyone outside the service area cannot
        # order it, so the bot skips it (see is_crash_deal).
        "delivery": "Local only (city/store)",
    }
    img = soup.select_one("img[src*='zeptonow.com']")
    if img and img.get("src", "").startswith("http"):
        deal["image_url"] = img["src"]
    return deal


def check_zepto(query: str, pincode: str = "",
                min_discount: int = 90, max_price: int = 99,
                max_results: int = 5) -> list[dict]:
    """Search Zepto for `query`, return crash deals only."""
    search_url = f"{BASE}/search?query={quote_plus(query)}"
    soup = fetch(search_url)
    if soup is None:
        log.warning("Zepto search blocked/failed for %r", query)
        return []

    links: list[str] = []
    for a in soup.select("a[href*='/pn/']"):
        href = a.get("href", "")
        if "/pn/" in href and "/pvid/" in href:
            full = clean_url(href, BASE)
            if full not in links:
                links.append(full)
        if len(links) >= 8:
            break

    deals: list[dict] = []
    for link in links:
        time.sleep(2)
        deal = _product_from_page(link, pincode)
        if deal and is_crash_deal(deal, min_discount, max_price):
            deals.append(deal)
            log.info("Zepto loot: %s Rs %s (was Rs %s, %s%% off)",
                     deal["name"][:60], deal["sale_price"],
                     deal["mrp"], deal["discount_pct"])
        if len(deals) >= max_results:
            break
    return deals
