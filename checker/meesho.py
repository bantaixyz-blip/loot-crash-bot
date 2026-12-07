"""Meesho checker - no login needed for search / product pages.

Meesho (meesho.com) is a marketplace where sellers often list a
high MRP and a low sale price, so 80-90%+ "discounts" are common -
but the MRP is frequently inflated, exactly like Flipkart fashion.
The bot still applies the same filter (90%+ off OR under Rs 99)
and only trusts prices read from the product page, never a search
snippet. Tell the channel the MRP is the seller's listed MRP.

Meesho product pages: meesho.com/<slug>/p/<product-id>
Search: https://www.meesho.com/search?q=<query>
"""
import logging
import time
from urllib.parse import quote_plus

from .base import fetch, parse_price, discount_pct, is_crash_deal, clean_url

log = logging.getLogger(__name__)
SITE = "Meesho"
BASE = "https://www.meesho.com"


def _product_from_page(url: str, pincode: str) -> dict | None:
    soup = fetch(url)
    if soup is None:
        return None
    text = soup.get_text(" ", strip=True)
    if "Add to Cart" not in text and "Buy Now" not in text:
        return None

    title_el = soup.find("h1") or soup.find("title")
    name = title_el.get_text(" ", strip=True) if title_el else ""
    name = name.replace(" | Meesho", "")
    if not name:
        return None

    sale = 0
    mrp = 0
    # Meesho shows the selling price large and MRP struck through.
    sale_el = soup.select_one("h4")
    if sale_el:
        sale = parse_price(sale_el.get_text())
    # Fall back: all rupee amounts on the page.
    if not sale or not mrp:
        import re as _re
        amounts = [parse_price(m) for m in
                   _re.findall(r"₹\s*([\d,]+)", text)]
        amounts = [a for a in amounts if a > 0]
        if len(amounts) >= 2:
            sale = sale or min(amounts)
            mrp = max(amounts)
    if not sale or not mrp or sale >= mrp:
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
        "pan_india": True,  # national e-commerce: delivers across India
        # Meesho delivers across India; delivery is confirmed at
        # checkout, so it is "check at checkout", not verified here.
        "delivery": "Pan-India (check at checkout)",
    }
    img = soup.select_one("img[src*='images.meesho.com']")
    if img and img.get("src", "").startswith("http"):
        deal["image_url"] = img["src"]
    return deal


def check_meesho(query: str, pincode: str = "",
                 min_discount: int = 90, max_price: int = 99,
                 max_results: int = 5) -> list[dict]:
    """Search Meesho for `query`, return crash deals only."""
    search_url = f"{BASE}/search?q={quote_plus(query)}"
    soup = fetch(search_url)
    if soup is None:
        log.warning("Meesho search blocked/failed for %r", query)
        return []

    links: list[str] = []
    for a in soup.select("a[href*='/p/']"):
        href = a.get("href", "")
        if "/p/" in href:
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
            log.info("Meesho loot: %s Rs %s (was Rs %s, %s%% off)",
                     deal["name"][:60], deal["sale_price"],
                     deal["mrp"], deal["discount_pct"])
        if len(deals) >= max_results:
            break
    return deals
