"""Amazon India checker - LAST priority. Amazon blocks bots.

What happened in real testing (7 Dec 2026): every Amazon.in page -
home, Today's Deals, even a plain earphones search - returned
503 "Oops! It's rush hour and traffic is piling up on that page."
on the user's own browser, after reloads and 60-120s waits. The
block was ip_or_rate_limit. No price, stock or delivery could be
verified, so no Amazon deal was posted. That is the expected
behaviour for a scraper, not a bug in this bot.

Rules for this checker:
- Check Amazon LAST, and only once per round (not per query).
- Sleep longer between requests (5s+) and back off hard on 429/503.
- Never invent a price. If fetch() returns None, return [].
- Preferred route (v2): Amazon Product Advertising API via your
  Associates account (AMAZON_TAG). That is the legitimate way to
  get live Amazon prices - scraping is the fallback, and it will
  often be blocked. See README step 4.

Until the API route is set up, expect this checker to usually
return [] - that is honest, and the other 7 sites still post.
"""
import logging
import time
from urllib.parse import quote_plus

from .base import fetch, parse_price, discount_pct, is_crash_deal, clean_url

log = logging.getLogger(__name__)
SITE = "Amazon India"
BASE = "https://www.amazon.in"


def _product_from_page(url: str, pincode: str) -> dict | None:
    soup = fetch(url)
    if soup is None:
        return None
    text = soup.get_text(" ", strip=True)
    if "Add to Cart" not in text and "Buy Now" not in text:
        return None

    title_el = soup.select_one("#productTitle") or soup.find("title")
    name = title_el.get_text(" ", strip=True) if title_el else ""
    name = name.replace(" : Amazon.in", "")
    if not name:
        return None

    sale = 0
    mrp = 0
    sale_el = soup.select_one(".a-price-whole")
    if sale_el:
        sale = parse_price("₹" + sale_el.get_text())
    mrp_el = soup.select_one(".a-text-price .a-offscreen")
    if mrp_el:
        mrp = parse_price(mrp_el.get_text())
    if not sale or not mrp or sale >= mrp:
        return None

    return {
        "site": SITE,
        "name": name[:200],
        "mrp": mrp,
        "sale_price": sale,
        "discount_pct": discount_pct(mrp, sale),
        "url": clean_url(url, BASE),
        "image_url": "",
        "in_stock": True,
        "pan_india": True,  # national e-commerce: delivers across India
        "delivery": "Pan-India (check at checkout)",
    }


def check_amazon(query: str, pincode: str = "",
                 min_discount: int = 90, max_price: int = 99,
                 max_results: int = 3) -> list[dict]:
    """Search Amazon.in for `query`, return crash deals only.

    Slow by design: 5s between product pages, max 3 results.
    Usually returns [] when Amazon is rate-limiting (503).
    """
    log.info("Amazon check (slow, may be 503-blocked): %r", query)
    search_url = (f"{BASE}/s?k={quote_plus(query)}"
                  f"&s=price-asc-rank")
    soup = fetch(search_url)
    if soup is None:
        log.warning("Amazon blocked/failed for %r (likely 503) - skipping",
                    query)
        return []

    links: list[str] = []
    for a in soup.select("a[href*='/dp/']"):
        href = a.get("href", "")
        if "/dp/" in href:
            full = clean_url(href, BASE)
            if full not in links:
                links.append(full)
        if len(links) >= 5:
            break

    deals: list[dict] = []
    for link in links:
        time.sleep(5)  # Amazon is the strictest - go slow
        deal = _product_from_page(link, pincode)
        if deal and is_crash_deal(deal, min_discount, max_price):
            deals.append(deal)
            log.info("Amazon loot: %s Rs %s (was Rs %s, %s%% off)",
                     deal["name"][:60], deal["sale_price"],
                     deal["mrp"], deal["discount_pct"])
        if len(deals) >= max_results:
            break
    return deals
