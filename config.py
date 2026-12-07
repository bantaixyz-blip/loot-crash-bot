"""Configuration for Loot Crash Bot.

All secrets come from environment variables - never hardcode a token
or affiliate ID in this file. Copy .env.example to .env for local
testing, and set the same variables in Railway (Variables tab).
"""
import os
from dotenv import load_dotenv

load_dotenv()

# --- Telegram (required) ---
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
# e.g. @LootCrashIndia  (public channel username) or -1001234567890 (private id)
CHANNEL_ID = os.getenv("TELEGRAM_CHANNEL_ID", "@LootCrashIndia")

# --- Pan-India only (v1) ---
# Only post deals anyone in India can order. Never post a
# pincode/city/store-limited deal in v1. Do not turn this off -
# a local deal is useless to most members, who click and cannot
# order. Location-specific deals are out of scope for v1 and can
# be added later with a clear location label (see README).
PAN_INDIA_ONLY = os.getenv("PAN_INDIA_ONLY", "true").lower() != "false"
# PINCODE is NOT used in v1 - no pincode filter, no pincode in
# posts. Reserved for a possible future v2 location label.
PINCODE = os.getenv("PINCODE", "")

# --- Deal filter ---
# Post a deal if discount >= MIN_DISCOUNT %  OR  sale price <= MAX_PRICE_INR
MIN_DISCOUNT = int(os.getenv("MIN_DISCOUNT", "90"))
MAX_PRICE_INR = int(os.getenv("MAX_PRICE_INR", "99"))

# How often (minutes) the bot checks all sites. Production is 2
# (CHECK_INTERVAL_MINUTES=2 in Railway, set 7 Dec 2026). Faster
# checks catch flash deals sooner, but sites rate-limit / block
# more (Amazon 503, Zepto 202, Blinkit/Meesho 403 at 5 min already),
# and a round itself takes ~4 min, so a 2-min schedule may skip
# some runs while a round is still going - that is expected.
CHECK_INTERVAL_MINUTES = int(os.getenv("CHECK_INTERVAL_MINUTES", "5"))

# --- Affiliate (optional - fill in when you have them) ---
# EarnKaro auto-conversion (v2):
#   EARNKARO_API_TOKEN = Bearer Token from EarnKaro.com > Profile >
#   Account Settings > Developer / API Token. Set it in Railway
#   Variables - NEVER commit it to git. Leave blank to skip the
#   EarnKaro API call entirely (the bot then posts the fallback link).
#   EARNKARO_API_URL = converter endpoint. Default is EarnKaro's
#   public converter; override it only if your EarnKaro dashboard
#   shows a different URL for your account.
EARNKARO_API_TOKEN = os.getenv("EARNKARO_API_TOKEN", "")
EARNKARO_API_URL = os.getenv(
    "EARNKARO_API_URL",
    "https://ekaro-api.affiliaters.in/api/converter/public",
)
# Legacy EarnKaro tag placeholder - kept for backwards compat,
# not used by the auto-converter. Leave blank.
EARNKARO_TAG = os.getenv("EARNKARO_TAG", "")
AMAZON_TAG = os.getenv("AMAZON_TAG", "")          # e.g. lootcrash-21
FLIPKART_AFFILIATE_ID = os.getenv("FLIPKART_AFFILIATE_ID", "")

# --- Bot mode ---
# If WEBHOOK_URL is set (e.g. https://your-app.up.railway.app),
# the bot runs as a webhook. Otherwise it runs with long-polling,
# which is simpler and works fine on Railway's free tier.
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "")
PORT = int(os.getenv("PORT", "8000"))

# --- Storage ---
DB_PATH = os.getenv("DB_PATH", "posted.db")
# Don't repost the same product link within this many hours.
DEDUP_HOURS = int(os.getenv("DEDUP_HOURS", "24"))

# How many search terms to use per check round. A full round already
# takes ~4 min (sites are slow / rate-limit), and the scheduler
# fires every 2 min, so one round must NOT try all 28 terms at once.
# Rotation (see queries_for_round below) covers all 28 terms over
# 4 rounds (~8 min at a 2-min interval) without timing out.
QUERIES_PER_ROUND = int(os.getenv("QUERIES_PER_ROUND", "8"))

# Sites, in priority order (see checker/__init__.py):
# Zepto, Instamart, Flipkart Minutes, Blinkit, Flipkart, Meesho,
# Amazon Minutes, Amazon India. Amazon is last - it 503-blocks bots.
# Search terms the bot cycles through on each site.
# ALL CATEGORIES (v1.1, 7 Dec 2026): the bot is no longer
# electronics-only. These 28 short, broad terms cover electronics,
# fashion, home & kitchen, beauty, toys/sports, baby and home
# essentials, so a crash deal in ANY category can be found.
# Keep terms short and broad - a few broad terms find more loot
# than 50 narrow ones, and the search is sorted price-ascending,
# so the cheapest (most discounted) listings surface first.
SEARCH_QUERIES = [
    # Electronics
    "earphones",
    "usb cable",
    "mobile charger",
    "smartwatch",
    "bluetooth speaker",
    "power bank",
    "mouse",
    "keyboard",
    # Fashion
    "shoes",
    "tshirt",
    "kurti",
    "saree",
    "sunglasses",
    "handbag",
    # Home & kitchen
    "mixer grinder",
    "pressure cooker",
    "bedsheet",
    "water bottle",
    "wall sticker",
    "lamp",
    # Beauty / personal care
    "earrings",
    "shampoo",
    "perfume",
    # Toys / sports
    "toy",
    "football",
    # Baby / home essentials / stationery
    "diaper",
    "soap",
    "notebook",
]


def queries_for_round(round_no: int) -> list[str]:
    """Return the SEARCH_QUERIES subset for check round `round_no`.

    Chunked round-robin, deterministic: the list is split into
    chunks of QUERIES_PER_ROUND (8) and each round takes one
    chunk in turn — round 0 → terms 0–7, round 1 → 8–15, round 2 →
    16–23, round 3 → 24–27 (only 4 left), round 4 → back to 0–7.
    No term repeats within a round, and every term is covered
    exactly once per 4-round cycle. A single round stays fast
    (~8 terms) instead of trying all 28 and timing out.
    """
    if not SEARCH_QUERIES:
        return []
    per = max(1, QUERIES_PER_ROUND)
    total = len(SEARCH_QUERIES)
    import math as _math
    chunks = max(1, _math.ceil(total / per))
    chunk = round_no % chunks
    return SEARCH_QUERIES[chunk * per:(chunk + 1) * per]

def validate() -> list[str]:
    """Return a list of missing required settings (empty = OK)."""
    missing = []
    if not BOT_TOKEN:
        missing.append("TELEGRAM_BOT_TOKEN")
    if not CHANNEL_ID:
        missing.append("TELEGRAM_CHANNEL_ID")
    return missing
