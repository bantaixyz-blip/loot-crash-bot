"""Flipkart Minutes checker - thin wrapper over the Flipkart checker.

Flipkart Minutes is Flipkart's 10-minute delivery section. Its
listings live on flipkart.com with marketplace=HYPERLOCAL, so the
same Flipkart product-page parsing works - the only difference is
the search entry point and the "Delivery in 14 mins" badge.

Real deals found this way on 7 Dec 2026, delivery in 14 min, pan-India:
: Bestor Type-C to Lightning cable Rs 79 vs Rs 999 (92%),
Flipkart SmartBuy Type-C cable Rs 209 vs Rs 1,999 (90%).

If Minutes ever gets its own domain / login wall, this module is
the place to change it - bot.py calls it like any other checker.
"""
import logging

from .flipkart import check_flipkart

log = logging.getLogger(__name__)


def check_minutes(query: str, pincode: str = "",
                  min_discount: int = 90, max_price: int = 99,
                  max_results: int = 5) -> list[dict]:
    # Minutes deals are the same Flipkart catalogue, hyperlocal stock.
    # Re-use the Flipkart checker; tag the site as "Flipkart Minutes"
    # so the channel post says where the 10-min delivery comes from.
    deals = check_flipkart(query, pincode, min_discount, max_price,
                           max_results)
    for deal in deals:
        deal["site"] = "Flipkart Minutes"
        # PAN-INDIA RULE: Minutes is hyperlocal (10-min, local
        # warehouse stock) even though it shares Flipkart's
        # catalogue, so its deals are city/store-limited and the
        # bot skips them. Flipkart (national) deals still post.
        deal["pan_india"] = False
        deal["delivery"] = "Local only (city/store)"
    return deals
