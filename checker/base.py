"""Shared helpers for all price checkers.

A Deal is a plain dict:
    {
      "site": "Flipkart",
      "name": "EYNK USB Type C Cable 1m",
      "mrp": 999,            # int rupees, 0 if unknown
      "sale_price": 109,     # int rupees
      "discount_pct": 89,    # int, computed from mrp/sale when possible
      "url": "https://...",
      "image_url": "https://..." or "",
      "in_stock": True,
      "delivery": "Pan-India",  # or "Local only" for hyperlocal sites
      "pan_india": True,    # PAN-INDIA RULE (see below): True only if
                             # ANYONE in India can order it. A deal that
                             # is restricted to one pincode / city /
                             # store must set this False - the bot
                             # will NOT post it.
    }

Rules every checker must follow:
- Never invent a price. If a price can't be read from the page, skip it.
- If the site returns 429 / 503 (rate-limit / "rush hour"), back off
  and return [] - do NOT retry in a tight loop.
- Keep requests slow: one request at a time, a few seconds apart.
"""
import re
import time
import logging

import requests
from bs4 import BeautifulSoup

log = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-IN,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

PRICE_RE = re.compile(r"₹\s*([\d,]+)")


def parse_price(text: str) -> int:
    """'₹1,299' -> 1299. Returns 0 when no price is found."""
    if not text:
        return 0
    m = PRICE_RE.search(text.replace("\u20b9", "₹"))
    if not m:
        # Plain number fallback, e.g. "1299"
        m = re.search(r"([\d,]{2,})", text)
        if not m:
            return 0
    try:
        return int(m.group(1).replace(",", ""))
    except ValueError:
        return 0


def discount_pct(mrp: int, sale: int) -> int:
    if not mrp or not sale or sale >= mrp:
        return 0
    return round((mrp - sale) * 100 / mrp)


def is_pan_india_deal(deal: dict) -> bool:
    """PAN-INDIA RULE: only post deals anyone in India can order.

    A pincode/city/store-limited offer looks like a loot deal to
    one person and is useless to everyone else - they click, they
    cannot order, they leave the channel. So location-limited
    deals are skipped, even if the discount is 95% off.
    """
    return bool(deal.get("pan_india"))


def is_crash_deal(deal: dict, min_discount: int = 90,
                  max_price: int = 99) -> bool:
    """The loot filter: pan-India AND (90%+ off OR sale <= Rs 99)."""
    if not is_pan_india_deal(deal):
        log.info("skipped (not pan-India, location-limited): %s on %s",
                 deal.get("name", "?")[:60], deal.get("site", "?"))
        return False
    if not deal.get("in_stock"):
        return False
    if not deal.get("sale_price"):
        return False
    if deal.get("discount_pct", 0) >= min_discount:
        return True
    return deal["sale_price"] <= max_price


def fetch(url: str, timeout: int = 20, retries: int = 2) -> BeautifulSoup | None:
    """Fetch a page, returning a parsed soup or None on block/error.

    Handles 429/503 with exponential back-off. Returns None (not an
    exception) when the site blocks us, so the bot just skips that
    round instead of crashing.
    """
    for attempt in range(retries + 1):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=timeout)
        except requests.RequestException as exc:
            log.warning("fetch failed %s: %s", url, exc)
            time.sleep(2 * (attempt + 1))
            continue
        if resp.status_code == 200:
            return BeautifulSoup(resp.text, "html.parser")
        if resp.status_code in (429, 503):
            wait = 30 * (attempt + 1)
            log.warning("rate-limited (%s) on %s - waiting %ss",
                        resp.status_code, url, wait)
            time.sleep(wait)
            continue
        log.warning("HTTP %s on %s", resp.status_code, url)
        return None
    return None


def clean_url(url: str, base: str = "") -> str:
    """Make an absolute URL, strip tracking junk after the product id."""
    if url.startswith("/"):
        url = base.rstrip("/") + url
    return url.split("&lid=")[0].split("&utm_")[0]
