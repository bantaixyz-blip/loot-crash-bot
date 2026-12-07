"""Blinkit checker - quick commerce, priority site.

Blinkit (blinkit.com) search pages load without login, but prices /
delivery needs a location set. Like Zepto, this
checker reads the search page, opens the cheapest product pages,
and only trusts a deal when both MRP and sale price are readable
on the product page itself.

Real-world note (7 Dec 2026): Blinkit grocery deals were mostly
20-50% off; the 80-90%+ crash deals on quick-commerce apps were
mostly electronics / accessories, not groceries. Keep the filter
strict - do not lower it just to fill the channel.
"""
import logging
import re
import time
from urllib.parse import quote_plus

from .base import fetch, parse_price, discount_pct, is_crash_deal, clean_url

log = logging.getLogger(__name__)
SITE = "Blinkit"
BASE = "https://blinkit.com"


def _product_from_page(url: str, pincode: str) -> dict | None:
    soup = fetch(url)
    if soup is None:
        return None
    text = soup.get_text(" ", strip=True)
    if "ADD" not in text and "Add to Cart" not in text:
        return None

    title_el = soup.find("h1") or soup.find("title")
    name = title_el.get_text(" ", strip=True) if title_el else ""
    name = name.replace(" | Blinkit", "")
    if not name:
        return None

    amounts = [parse_price(m) for m in re.findall(r"₹\s*([\d,]+)", text)]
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
    img = soup.select_one("img[src*='blinkit']")
    if img and img.get("src", "").startswith("http"):
        deal["image_url"] = img["src"]
    return deal


def check_blinkit(query: str, pincode: str = "",
                  min_discount: int = 90, max_price: int = 99,
                  max_results: int = 5) -> list[dict]:
    """Search Blinkit for `query`, return crash deals only."""
    search_url = f"{BASE}/s/?q={quote_plus(query)}"
    soup = fetch(search_url)
    if soup is None:
        log.warning("Blinkit search blocked/failed for %r", query)
        return []

    links: list[str] = []
    for a in soup.select("a[href*='/prn/']"):
        href = a.get("href", "")
        if "/prn/" in href:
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
            log.info("Blinkit loot: %s Rs %s (was Rs %s, %s%% off)",
                     deal["name"][:60], deal["sale_price"],
                     deal["mrp"], deal["discount_pct"])
        if len(deals) >= max_results:
            break
    return deals
