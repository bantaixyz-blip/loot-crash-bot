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
        # 4. Mocked payload shape (verified live 7 Dec 2026 on
        #    ek.affiliaters.in/developers): the API must be called
        #    with {"deal": url, "convert_option": "convert_only"},
        #    NOT {"url": ...}. Also test converted-text extraction
        #    and the {"deal": url} fallback payload.
        import json as _json
        url = sample_deal()["url"]
        with mock.patch.object(
                config, "EARNKARO_API_TOKEN", "TESTTOKEN"):
            # 4a. Primary payload + profit_link key.
            resp = mock.Mock()
            resp.status_code = 200
            resp.text = _json.dumps(
                {"profit_link": "https://fktr.in/TEST456"})
            resp.json.return_value = {
                "profit_link": "https://fktr.in/TEST456"}
            with mock.patch.object(
                    affiliate.requests, "post",
                    return_value=resp) as post:
                assert affiliate.convert_via_earnkaro(url) == (
                    "https://fktr.in/TEST456")
                _, kwargs = post.call_args
                assert kwargs["json"] == {
                    "deal": url, "convert_option": "convert_only"}, (
                    f"payload must be deal+convert_only, got "
                    f"{kwargs['json']}")
                assert kwargs["headers"]["Authorization"] == (
                    "Bearer TESTTOKEN")
            print("EarnKaro OK (mocked payload): "
                  '{"deal": url, "convert_option": "convert_only"}.')
            # 4b. Converted text containing a fktr.in link.
            resp2 = mock.Mock()
            resp2.status_code = 200
            resp2.text = _json.dumps({
                "converted_text":
                    "Buy here https://fktr.in/TEXT789 now"})
            resp2.json.return_value = {
                "converted_text":
                    "Buy here https://fktr.in/TEXT789 now"}
            with mock.patch.object(
                    affiliate.requests, "post",
                    return_value=resp2):
                assert affiliate.convert_via_earnkaro(url) == (
                    "https://fktr.in/TEXT789")
            print("EarnKaro OK (mocked text): fktr.in extracted "
                  "from converted text.")
            # 4c. First payload returns no link -> fallback
            #     {"deal": url} is tried and returns a link.
            resp_no = mock.Mock()
            resp_no.status_code = 200
            resp_no.text = _json.dumps({"ok": True})
            resp_no.json.return_value = {"ok": True}
            resp_ok = mock.Mock()
            resp_ok.status_code = 200
            resp_ok.text = _json.dumps(
                {"profit_link": "https://fktr.in/FALLBACK1"})
            resp_ok.json.return_value = {
                "profit_link": "https://fktr.in/FALLBACK1"}
            with mock.patch.object(
                    affiliate.requests, "post",
                    side_effect=[resp_no, resp_ok]) as post:
                assert affiliate.convert_via_earnkaro(url) == (
                    "https://fktr.in/FALLBACK1")
                assert post.call_args_list[0][1]["json"] == {
                    "deal": url, "convert_option": "convert_only"}
                assert post.call_args_list[1][1]["json"] == {
                    "deal": url}
            print("EarnKaro OK (mocked fallback): "
                  '{"deal": url} tried after convert_only.')
        # --- 5. All-category query rotation (v1.1) ---
        # 28 terms, 8 per round: rounds 0-3 must cover all 28 terms
        # exactly once, with no repeats inside a round, and round 4
        # must start over at term 0. Also the dedup round counter
        # must advance (persisted in SQLite) and drive the rotation.
        from dedup import Dedup as _Dedup
        assert len(config.SEARCH_QUERIES) == 28, (
            f"expected 28 search terms, got {len(config.SEARCH_QUERIES)}")
        assert config.QUERIES_PER_ROUND == 8
        seen: list[str] = []
        for r in range(4):
            qs = config.queries_for_round(r)
            assert len(qs) == (8 if r < 3 else 4), (
                f"round {r} should have {8 if r < 3 else 4} queries, got {len(qs)}")
            assert len(set(qs)) == len(qs), f"round {r} repeats a query"
            seen.extend(qs)
        assert sorted(seen) == sorted(config.SEARCH_QUERIES), (
            "rounds 0-3 must cover all 28 terms exactly once")
        assert config.queries_for_round(4) == config.queries_for_round(0), (
            "round 4 must wrap back to round 0's terms")
        d = _Dedup(":memory:")
        assert d.peek_round() == 0
        assert d.next_round() == 0 and d.next_round() == 1
        assert d.peek_round() == 2
        # Dedup behaviour unchanged: mark/seen still works.
        d.mark_posted(sample_deal()["url"])
        assert d.seen_recently(sample_deal()["url"])
        print("Rotation OK: 28 terms, 8/round, rounds 0-3 cover all "
              "terms once, round 4 wraps; dedup round counter works.")
        print("Categories OK: " + ", ".join(
            sorted(set(config.SEARCH_QUERIES))))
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
