"""Affiliate links - placeholders only, no real IDs in this repo.

How it works:
- With no affiliate setup, the bot posts the plain product link.
  You earn nothing from that - but the bot still works for testing.
- With EarnKaro (recommended first step): open the EarnKaro app,
  paste the product link, copy the "Profit Link" it gives you, and
  either (a) set EARNKARO_TAG and let the bot append it, or
  (b) convert links manually for your first posts. EarnKaro's
  profit links are per-product, so a fully automatic converter
  needs their API - that is a v2 feature, not faked here.
- With a direct Amazon tag (e.g. lootcrash-21): the bot appends
  ?tag=<your-tag> to amazon.in links. Flipkart direct affiliate
  links are made in the affiliate.flipkart.com dashboard.

Never paste a real tag into a public repo - use env vars.
"""
from urllib.parse import urlparse, parse_qsl, urlencode, urlunparse

import config


def make_affiliate_link(url: str, site: str) -> str:
    """Return the link to post for a deal. Plain link if no tag set."""
    if "amazon" in url and config.AMAZON_TAG:
        return _with_param(url, "tag", config.AMAZON_TAG)
    # EarnKaro / Flipkart: no reliable automatic conversion without
    # their API, so return the plain link and let the owner convert
    # it in the app for now. The post still carries the disclosure.
    return url


def _with_param(url: str, key: str, value: str) -> str:
    parts = urlparse(url)
    query = dict(parse_qsl(parts.query))
    query[key] = value
    return urlunparse(parts._replace(query=urlencode(query)))
