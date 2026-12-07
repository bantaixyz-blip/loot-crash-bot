"""Amazon Minutes (Amazon Now / Amazon Fresh) - LAST priority, stub.

Amazon Minutes / Amazon Now is Amazon's 10-minute delivery section
(fresh groceries + fast essentials, via amazon.in / Amazon Fresh).
It shares Amazon.in's bot protection, so the same 503 problem
applies - in testing on 7 Dec 2026 Amazon.in would not load at all,
even the Deals page, so no Minutes price could be verified either.

This module is a thin wrapper over the Amazon checker with the
site tagged "Amazon Minutes", so the channel post says where the
fast delivery comes from. It runs last, once per round, slowly.

Preferred route (v2): Amazon Product Advertising API / Associates
API for live prices, or the Amazon app's own deals feed via your
Associates account. Do not try to beat the 503 by hammering the
site faster - that gets the IP blocked longer. See README step 4.
"""
import logging

from .amazon import check_amazon

log = logging.getLogger(__name__)


def check_amazon_minutes(query: str, pincode: str = "",
                         min_discount: int = 90, max_price: int = 99,
                         max_results: int = 3) -> list[dict]:
    log.info("Amazon Minutes check (Amazon Now/Fresh, slow, may be "
             "503-blocked): %r", query)
    deals = check_amazon(query, pincode, min_discount, max_price,
                         max_results)
    for deal in deals:
        deal["site"] = "Amazon Minutes"
        # Amazon Minutes is Amazon's national fast-delivery service;
        # pan_india stays as set by check_amazon (True).
    return deals
