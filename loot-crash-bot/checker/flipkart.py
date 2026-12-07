"""Flipkart checker - no login needed for search / product pages.

Strategy: search sorted by price ascending, open the cheapest
listings, read MRP + sale price from the product page itself
(listing prices can differ from the product page - the page wins).
Real deals found this way on 7 Dec 2026, all available pan-India:
  EYNK Type-C cable Rs 109 vs Rs 999 (89%), Zusix earphones Rs 139
  vs Rs 699 (80%). 90%+ electronics were rare - fashion / stickers
  hit 90-95% more often, so SEARCH_QUERIES in config.py is broad.
"""
import logging
import time
from urllib.parse import quote_plus

from .base import fetch, parse_price, discount_pct, is_crash_deal, clean_url

log = logging.getLogger(__name__)
SITE = "Flipkart"
BASE = "https://www.flipkart.com"


def _product_from_page(url: str, pincode: str) -> dict | None:
    soup = fetch(url)
    if soup is None:
        return None
    text = soup.get_text(" ", strip=True)

    # In-stock check: Flipkart shows "Add to Cart" / "Buy Now" when buyable.
    in_stock = ("Add to Cart" in text) or ("Buy Now" in text)
    if not in_stock:
        return None

    # Title: <span class="B_NuCI"> on product pages, fallback to <title>.
    title_el = soup.select_one("span.B_NuCI") or soup.find("title")
    name = title_el.get_text(" ", strip=True) if title_el else ""
    name = name.replace(" - Buy Products Online at Best Price in India | Flipkart.com", "")
    if not name:
        return None

    # Prices: sale price is usually in <div class="_30jeq3">, MRP in
    # <div class="_3I9_wc"> (struck through). Fall back to page text.
    sale = 0
    mrp = 0
    sale_el = soup.select_one("div._30jeq3")
    if sale_el:
        sale = parse_price(sale_el.get_text())
    mrp_el = soup.select_one("div._3I9_wc")
    if mrp_el:
        mrp = parse_price(mrp_el.get_text())
    if not sale:
        sale = parse_price(text)
    if not mrp:
        # No MRP on page -> cannot prove a discount, skip it.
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
        "delivery": "Pan-India",
    }
    img = soup.select_one("img._396cs4, img._2r_T1I")
    if img and img.get("src", "").startswith("http"):
        deal["image_url"] = img["src"]
    return deal


def check_flipkart(query: str, pincode: str = "",
                   min_discount: int = 90, max_price: int = 99,
                   max_results: int = 5) -> list[dict]:
    """Search Flipkart for `query`, return crash deals only."""
    search_url = (f"{BASE}/search?q={quote_plus(query)}"
                  f"&sort=price_asc&otracker=search")
    soup = fetch(search_url)
    if soup is None:
        log.warning("Flipkart search blocked/failed for %r", query)
        return []

    # Collect product links from the search page (dedupe, keep order).
    links: list[str] = []
    for a in soup.select("a[href*='/p/itm']"):
        href = a.get("href", "")
        if "/p/itm" in href:
            full = clean_url(href, BASE)
            if full not in links:
                links.append(full)
        if len(links) >= 8:
            break

    deals: list[dict] = []
    for link in links:
        time.sleep(2)  # be polite - don't hammer Flipkart
        deal = _product_from_page(link, pincode)
        if deal and is_crash_deal(deal, min_discount, max_price):
            deals.append(deal)
            log.info("Flipkart loot: %s Rs %s (was Rs %s, %s%% off)",
                     deal["name"][:60], deal["sale_price"],
                     deal["mrp"], deal["discount_pct"])
        if len(deals) >= max_results:
            break
    return deals
