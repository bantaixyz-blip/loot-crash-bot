"""Swiggy Instamart checker - STUB (needs login).

Why a stub: Instamart listings only load after sign-in, and the
search needs a delivery location set. A headless
scraper cannot sign in with a phone OTP, so this checker returns []
and logs the reason instead of pretending to work.

Real deals found manually on 7 Dec 2026 in Mumbai:
  Dubstep Buzz X9 earbuds Rs 429 vs Rs 5,999 (92%),
  Dubstep Buzz X11 Rs 499 vs Rs 5,999 (91%),
  HAMMER wired earphones Rs 99 vs Rs 699 (85%).
No 90-95% deal under Rs 100 was found on Instamart that day.

How to enable it later (do NOT put OTPs / passwords in code):
  1. Sign in to Swiggy in a real browser, export the session cookies.
  2. Pass them as env vars (SWIGGY_COOKIES) and add a cookie-aware
     fetch in checker/base.py.
  3. Or use Swiggy's Instamart search page the same way as Zepto
     (swiggy.com/instamart/search?query=...) once cookies are set.
Until then, the bot still works - it just skips Instamart.
PAN-INDIA RULE: even if enabled, Instamart is hyperlocal
(city/store stock), so its deals would be skipped anyway -
only pan-India deals are posted.
"""
import logging

log = logging.getLogger(__name__)


def check_instamart(query: str, pincode: str = "",
                    min_discount: int = 90, max_price: int = 99,
                    max_results: int = 5) -> list[dict]:
    log.info("Instamart skipped: needs Swiggy sign-in (phone OTP), "
             "and it is hyperlocal anyway - see checker/instamart.py.")
    return []
