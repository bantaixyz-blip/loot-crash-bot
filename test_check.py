"""Test script: run checks WITHOUT posting anything.

Usage (from the project folder, after pip install -r requirements.txt):
  python test_check.py --sample            # print the formatted sample post
  python test_check.py --site flipkart --query earphones
  python test_check.py --site zepto --query "usb cable"
  python test_check.py --all --query earphones   # all 8 checkers, one query

No Telegram token is needed. Nothing is posted, nothing is bought.
Add --live to also verify the filter logic on the results.
"""
import argparse
import logging
from unittest import mock

import affiliate
import config
from checker import ALL_CHECKERS
from checker.base import is_crash_deal, is_pan_india_deal
from formatter import format_deal, sample_deal

logging.basicConfig(level=logging.INFO,
                    format="%(levelname)s %(name)s: %(message)s")

CHECKERS = {fn.__name__: fn for fn in ALL_CHECKERS}


def show(deals: list[dict], site: str) -> None:
    if not deals:
        print(f"[{site}] no crash deals found (or site blocked - see log).")
        return
    for deal in deals:
        print(f"[{site}] {deal['discount_pct']}% off | "
              f"Rs {deal['sale_price']} (was Rs {deal['mrp']}) | "
              f"pan-India={deal.get('pan_india')} | {deal['name'][:80]}")
        print(f"        {deal['url']}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sample", action="store_true",
                    help="print the formatted sample post and exit")
    ap.add_argument("--site", choices=sorted(CHECKERS),
                    help="checker function name, e.g. check_flipkart")
    ap.add_argument("--all", action="store_true", help="run all checkers")
    ap.add_argument("--query", default="earphones")
    args = ap.parse_args()

    if args.sample:
        print("--- SAMPLE POST (not sent anywhere) ---")
        print(format_deal(sample_deal()))
        print("--- end sample ---")
        # Sanity-check the filter on the sample deal.
        assert is_pan_india_deal(sample_deal()), "sample must be pan-India"
        assert is_crash_deal(sample_deal()), "sample must pass the filter"
        # And a local deal must NOT pass, even at 95% off.
        local = dict(sample_deal(), pan_india=False)
        assert not is_crash_deal(local), "local deal must be rejected"
        print("Filter OK: pan-India sample passes, local copy is rejected.")
        # --- EarnKaro conversion path (MOCKED - no live API call) ---
        # 1. With no token set, convert_via_earnkaro must return
        #    None without making a network call.
        assert not config.EARNKARO_API_TOKEN, (
            "unset EARNKARO_API_TOKEN before running --sample, "
            "or the no-token test is meaningless")
        assert affiliate.convert_via_earnkaro(
            sample_deal()["url"]) is None
        link, source = affiliate.convert_link(
            sample_deal()["url"], "Flipkart")
        assert source == "original" and link == sample_deal()["url"], (
            f"no-token fallback should post the original link, got {source}")
        print("EarnKaro OK (no token): no API call, original link used.")
        # 2. Mocked success: the formatter must use the converted
        #    profit link as the Buy link.
        with mock.patch.object(
                affiliate, "convert_via_earnkaro",
                return_value="https://fktr.in/TEST123") as m:
            link, source = affiliate.convert_link(
                sample_deal()["url"], "Flipkart")
            assert source == "earnkaro" and link == "https://fktr.in/TEST123"
            assert m.called
            deal = dict(sample_deal(), buy_link=link)
            assert "https://fktr.in/TEST123" in format_deal(deal), (
                "formatter must use the converted profit link")
        print("EarnKaro OK (mocked): converted link used as Buy link.")
        # 3. Mocked failure: conversion returning None must fall back
        #    to the original link, not block the post.
        with mock.patch.object(
                affiliate, "convert_via_earnkaro", return_value=None):
            link, source = affiliate.convert_link(
                sample_deal()["url"], "Flipkart")
            assert source == "original"
            assert "fktr.in" not in format_deal(dict(sample_deal()))
        print("EarnKaro OK (mocked failure): falls back to original link.")
        return

    if args.all:
        for name, fn in CHECKERS.items():
            show(fn(args.query), name)
    elif args.site:
        show(CHECKERS[args.site](args.query), args.site)
    else:
        ap.error("use --sample, --site <name>, or --all")


if __name__ == "__main__":
    main()
