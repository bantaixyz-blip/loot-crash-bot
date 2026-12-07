"""Affiliate links - EarnKaro auto-conversion + fallbacks.

Flow (v2, implemented here):
  bot finds a deal
    -> convert_link(url) tries EarnKaro first (if EARNKARO_API_TOKEN set)
    -> EarnKaro returns a short profit link (fktr.in / fkrt.cc)
    -> that profit link is posted as the Buy link to @LootCrashIndia

EarnKaro API (Bearer-token mode) — VERIFIED LIVE 7 Dec 2026 on
  ek.affiliaters.in/developers:
  - Token location: EarnKaro.com > Profile > Account Settings >
    Developer / API Token. Copy the Bearer Token string.
  - Endpoint: POST https://ekaro-api.affiliaters.in/api/converter/public
    with header  Authorization: Bearer <EARNKARO_API_TOKEN>
    and  Content-Type: application/json.
  - Request body (verified): {"deal": "<text containing the product
    link>", "convert_option": "convert_only"}.
    "convert_option" is "convert_only" or "convert_share".
    Primary payload is {"deal": url, "convert_option": "convert_only"};
    fallback payload is {"deal": url} (no convert_option).
  - The old payload {"url": "<product url>"} / {"link": ...} is
    WRONG and was replaced on 7 Dec 2026 — do not use it.
  - If your dashboard shows a different converter URL, set
    EARNKARO_API_URL to that URL in Railway Variables - do not
    edit code for it.
  - Supported retailers via EarnKaro: Flipkart, Myntra, Ajio,
    Croma (and, via the same converter, other EarnKaro partners
    such as Amazon / Meesho when EarnKaro supports them).

Fallbacks (never invent a profit link):
  - No EARNKARO_API_TOKEN set -> skip the API call entirely
    (no network call), fall through to the fallbacks below.
  - API fails / times out / returns no usable link -> log it and
    fall through. The post is NEVER blocked by a failed conversion.
  - Amazon + AMAZON_TAG set -> append ?tag=<AMAZON_TAG> to the
    amazon.in link (direct Associates tag).
  - Flipkart + no EarnKaro link -> post the original Flipkart link.
    Convert it manually in the EarnKaro app / web converter
    (earnkaro.com > Make Links) for your first posts if you want.
  - Everything else -> post the original product link.

Never paste a real token / tag into a public repo - use env vars.
Never hardcode a fake fktr.in link: a returned link is only used
if it came back from the EarnKaro API in this run and starts
with http(s).
"""
import logging
import re
from urllib.parse import urlparse, parse_qsl, urlencode, urlunparse

import requests

import config

log = logging.getLogger(__name__)

# Retailers EarnKaro is documented to convert. Other EarnKaro
# partners are also tried through the same converter - if EarnKaro
# says it cannot convert a URL, it returns no link and we fall back.
EARNKARO_DOMAINS = (
    "flipkart.com",
    "myntra.com",
    "ajio.com",
    "croma.com",
    "amazon.in",
    "amazon.com",
    "meesho.com",
    "blinkit.com",
    "zepto.com",
)

# Keys the EarnKaro converter may return the profit link under.
# We search the JSON response (top level, then nested "data")
# for the first of these that looks like a real http(s) URL.
_LINK_KEYS = (
    "profit_link",
    "short_link",
    "converted_url",
    "converted_link",
    "affiliate_link",
    "link",
    "url",
    "shortUrl",
)


_LINK_RE = re.compile(r"https?://[^\s\"'<>]+")

# Text fields the converter may return the converted deal in
# (e.g. a message / converted text containing the fktr.in link).
_TEXT_KEYS = (
    "converted_text",
    "converted_deal",
    "text",
    "message",
    "deal",
    "result",
)


def _extract_link_from_text(text: str) -> str | None:
    """Extract the first http(s) link from free text.

    Prefer an EarnKaro short link (fktr.in / fkrt.cc) when one is
    present, otherwise return the first http(s) link found.
    Returns None when no link is present.
    """
    if not isinstance(text, str):
        return None
    links = [m.rstrip(".,);]") for m in _LINK_RE.findall(text)]
    if not links:
        return None
    for link in links:
        if "fktr.in" in link or "fkrt.cc" in link:
            return link
    return links[0]


def _find_link(obj) -> str | None:
    """Recursively find the first plausible profit-link URL in a JSON body."""
    if isinstance(obj, str):
        # Converted text / message containing an embedded link.
        return _extract_link_from_text(obj)
    if isinstance(obj, dict):
        for key in _LINK_KEYS:
            val = obj.get(key)
            if isinstance(val, str) and val.startswith(("http://", "https://")):
                return val
        # Text fields may embed the profit link inside a longer string.
        for key in _TEXT_KEYS:
            val = obj.get(key)
            if isinstance(val, str):
                found = _extract_link_from_text(val)
                if found:
                    return found
        for val in obj.values():
            found = _find_link(val)
            if found:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _find_link(item)
            if found:
                return found
    return None


def convert_via_earnkaro(url: str) -> str | None:
    """Call EarnKaro's link converter. Return the profit link, or None.

    Returns None (without raising) when:
    - no EARNKARO_API_TOKEN is set (no network call is made),
    - the URL is not on an EarnKaro-convertible domain,
    - the API times out / errors / returns no usable link.
    Callers must fall back to make_affiliate_link() in that case.
    """
    token = (config.EARNKARO_API_TOKEN or "").strip()
    if not token:
        return None
    if not url or not url.startswith(("http://", "https://")):
        return None
    host = (urlparse(url).netloc or "").lower()
    if host and not any(d in host for d in EARNKARO_DOMAINS):
        log.debug("EarnKaro: %s not a convertible domain, skipping", host)
        return None

    endpoint = (config.EARNKARO_API_URL or "").strip()
    if not endpoint:
        return None

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    # Verified payload (ek.affiliaters.in/developers, 7 Dec 2026):
    # primary {"deal": url, "convert_option": "convert_only"},
    # fallback {"deal": url}. The old {"url": ...} / {"link": ...}
    # payloads are wrong and are NOT sent.
    for payload in (
        {"deal": url, "convert_option": "convert_only"},
        {"deal": url},
    ):
        try:
            resp = requests.post(
                endpoint, json=payload, headers=headers, timeout=10
            )
        except requests.RequestException as exc:
            log.warning("EarnKaro conversion failed for %s: %s", url, exc)
            return None
        if resp.status_code in (401, 403):
            log.warning(
                "EarnKaro conversion rejected (%s) - check "
                "EARNKARO_API_TOKEN in Railway Variables", resp.status_code
            )
            return None
        if resp.status_code != 200:
            log.warning(
                "EarnKaro conversion HTTP %s for %s: %s",
                resp.status_code, url, resp.text[:200],
            )
            continue
        # Success: the reply may be JSON with a profit-link key, or
        # converted text containing a fktr.in link, or plain text.
        link = None
        try:
            data = resp.json()
        except ValueError:
            data = None
        if data is not None:
            link = _find_link(data)
        if not link:
            # Fall back to extracting the first link from the raw
            # response text (covers converted-text replies).
            link = _extract_link_from_text(resp.text or "")
        if link and link != url:
            log.info("EarnKaro converted %s -> %s", url, link)
            return link
        # 200 but no link in this payload shape - try the other shape.
        log.debug("EarnKaro: no profit link in reply for %s (%s)", url, payload)
    return None


def make_affiliate_link(url: str, site: str) -> str:
    """Fallback link builder (no network). Used when EarnKaro is
    unavailable or returns no link. Plain link if no tag set."""
    if "amazon" in url and config.AMAZON_TAG:
        return _with_param(url, "tag", config.AMAZON_TAG)
    # Flipkart direct affiliate links are made in the
    # affiliate.flipkart.com dashboard; without an EarnKaro
    # conversion there is no reliable automatic form, so return
    # the plain link and let the owner convert it in EarnKaro.
    return url


def convert_link(url: str, site: str = "") -> tuple[str, str]:
    """Return (link_to_post, source).

    source is one of: "earnkaro", "amazon_tag", "original".
    Tries EarnKaro first, then the Amazon-tag / original fallbacks.
    Never raises for a conversion failure, and never invents a link.
    """
    try:
        profit = convert_via_earnkaro(url)
    except Exception:
        log.exception("EarnKaro conversion error for %s", url)
        profit = None
    if profit:
        return profit, "earnkaro"
    fallback = make_affiliate_link(url, site)
    if fallback != url and "amazon" in url:
        return fallback, "amazon_tag"
    return fallback, "original"


def _with_param(url: str, key: str, value: str) -> str:
    parts = urlparse(url)
    query = dict(parse_qsl(parts.query))
    query[key] = value
    return urlunparse(parts._replace(query=urlencode(query)))
