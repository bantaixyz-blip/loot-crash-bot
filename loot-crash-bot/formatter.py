"""Formats a deal into the Telegram channel post.

Telegram HTML is used (parse_mode="HTML"). Keep it short - people
scroll fast, and a long post gets skipped.

V1 RULE - pan-India only: the bot only posts deals anyone in
India can order (see checker/base.py: is_crash_deal). There is
NO location field in a post - no pincode, no city, no store.
Location-specific deals are out of scope for v1 (see README) and
can be added later with a clear location label.
"""
from affiliate import make_affiliate_link


def format_deal(deal: dict) -> str:
    """Deal dict -> ready-to-send Telegram HTML message.

    No location field: v1 posts contain name, price, discount,
    site and buy link only.
    Buy link: if the deal already carries a converted link
    (deal["buy_link"], set by bot.py via EarnKaro), use it.
    Otherwise fall back to make_affiliate_link() (Amazon tag /
    original link) - never invent a profit link here.
    """
    link = deal.get("buy_link") or make_affiliate_link(
        deal["url"], deal.get("site", "")
    )
    lines = [
        "🔥 <b>CRASH PRICE LOOT</b> 🔥",
        "",
        f"<b>{deal['name']}</b>",
        "",
        f"💰 Price: <b>₹{deal['sale_price']}</b>  "
        f"<s>₹{deal['mrp']}</s>",
        f"📉 Discount: <b>{deal['discount_pct']}% OFF</b>",
        f"🛒 Site: {deal.get('site', '')}",
        "",
        f"👉 <a href=\"{link}\">Buy here</a>",
        "",
        "⚠️ <i>Affiliate link - I may earn a small commission "
        "if you buy. Price can change / go out of stock fast.</i>",
    ]
    return "\n".join(lines)


def sample_deal() -> dict:
    """A real deal found on 7 Dec 2026, for testing the formatter
    without hitting any site. Not a live price - re-check before posting.
    Pan-India example: this cable was listed on Flipkart
    (national delivery)."""
    return {
        "site": "Flipkart",
        "name": "Bestor Type C to Lightning Cable 27W, 1 m",
        "mrp": 999,
        "sale_price": 79,
        "discount_pct": 92,
        "url": "https://www.flipkart.com/bestor-type-c-3-1-m-usb-lightning-cable-27w-fast-charger/p/itm055747dd4e0d5?pid=ACCHDVNV9SC7R5GS",
        "image_url": "",
        "in_stock": True,
        "pan_india": True,
    }
