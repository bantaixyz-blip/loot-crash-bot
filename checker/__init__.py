"""Price checkers - one module per site. Exactly 8 sites, no others.

Priority order (quick commerce first - easiest crash deals):
  1. Zepto            - implemented, no login wall
  2. Swiggy Instamart - STUB: needs Swiggy sign-in (phone OTP)
  3. Flipkart Minutes - implemented (Flipkart hyperlocal)
  4. Blinkit          - implemented, no login wall for search
  5. Flipkart         - implemented, no login wall
  6. Meesho           - implemented, no login wall
  7. Amazon Minutes   - wrapper over Amazon, LAST (503 blocks)
  8. Amazon India     - implemented but LAST: Amazon blocks bots
                        with 503 "rush hour" - see checker/amazon.py.
                        Prefer the Associates / Product Advertising
                        API route for Amazon (README step 4).

bot.py runs checkers in this order and stops a round early if it
already found enough new deals, so Amazon is only hit when needed.
"""
from .zepto import check_zepto
from .instamart import check_instamart
from .minutes import check_minutes
from .blinkit import check_blinkit
from .flipkart import check_flipkart
from .meesho import check_meesho
from .amazon_minutes import check_amazon_minutes
from .amazon import check_amazon

# Priority order - do not reorder without updating the README.
ALL_CHECKERS = [
    check_zepto,
    check_instamart,
    check_minutes,
    check_blinkit,
    check_flipkart,
    check_meesho,
    check_amazon_minutes,
    check_amazon,
]

__all__ = [
    "check_zepto", "check_instamart", "check_minutes", "check_blinkit",
    "check_flipkart", "check_meesho", "check_amazon_minutes",
    "check_amazon", "ALL_CHECKERS",
]
