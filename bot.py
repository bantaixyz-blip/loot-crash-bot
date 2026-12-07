"""Loot Crash Bot - main entry point.

Monitors 8 sites for crash-price deals (90%+ off OR under Rs 99,
pan-India only, ANY product category) and auto-posts them to a
Telegram channel.

Run:  python bot.py
  - Polling mode by default (recommended on Railway free tier).
  - Webhook mode if WEBHOOK_URL is set in the environment.

Commands (DM the bot):
  /start  - hello + what the bot does
  /check  - run one check round now and report how many new deals
  /test   - post the sample deal to the channel (tests formatting)

The bot checks sites in priority order (quick commerce first,
Amazon last) and stops a round early once it has enough new deals,
so Amazon - which 503-blocks bots - is only hit when needed.
No deal is ever posted twice within DEDUP_HOURS (default 24h).
"""
import asyncio
import logging

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

import config
from affiliate import convert_link
from checker import ALL_CHECKERS
from dedup import Dedup
from formatter import format_deal, sample_deal

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("loot-crash-bot")

MAX_NEW_PER_ROUND = 5  # don't flood the channel in one round


async def check_once(app: Application, dedup: Dedup) -> list[dict]:
    """Run one check round (blocking HTTP in a thread). Returns new deals.

    Query rotation (all categories, v1.1): each round checks only
    QUERIES_PER_ROUND terms (default 8 of 28), rotating round-robin
    via dedup.next_round(), so all 28 terms are covered over 4
    rounds (~8 min at a 2-min interval) without one round trying
    all 28 and timing out. The round number is persisted in the
    dedup DB, so rotation survives a bot restart.
    """
    round_no = dedup.next_round()
    queries = config.queries_for_round(round_no)
    log.info("round %d: checking queries %s", round_no, queries)

    def _run() -> list[dict]:
        found: list[dict] = []
        for checker in ALL_CHECKERS:
            for query in queries:
                try:
                    deals = checker(
                        query,
                        pincode=config.PINCODE,
                        min_discount=config.MIN_DISCOUNT,
                        max_price=config.MAX_PRICE_INR,
                    )
                except Exception:
                    log.exception("checker %s failed on %r",
                                  checker.__name__, query)
                    continue
                for deal in deals:
                    if dedup.seen_recently(deal["url"]):
                        continue
                    found.append(deal)
                    if len(found) >= MAX_NEW_PER_ROUND:
                        return found
            if len(found) >= MAX_NEW_PER_ROUND:
                break
        return found

    return await asyncio.to_thread(_run)


async def post_deal(app: Application, dedup: Dedup, deal: dict) -> bool:
    """Post one deal to the channel. Returns True if posted.

    Before posting, convert the product link via EarnKaro
    (convert_link runs the HTTP call in a thread so the event
    loop is not blocked). If conversion succeeds, the returned
    profit link is the Buy link. If it fails / no token is set,
    the original (or Amazon-tagged) link is posted instead and
    the failure is logged - a failed conversion never blocks
    the post.
    """
    try:
        buy_link, source = await asyncio.to_thread(
            convert_link, deal["url"], deal.get("site", "")
        )
    except Exception:
        log.exception("affiliate conversion error for %s", deal["url"])
        buy_link, source = deal["url"], "original"
    deal["buy_link"] = buy_link
    deal["link_source"] = source
    if source == "earnkaro":
        log.info("EarnKaro profit link ready for %s", deal["url"])
    elif source == "original":
        log.info(
            "no EarnKaro conversion for %s - posting original link "
            "(token missing or API failed)", deal["url"])
    try:
        await app.bot.send_message(
            chat_id=config.CHANNEL_ID,
            text=format_deal(deal),
            parse_mode="HTML",
            disable_web_page_preview=False,
        )
    except Exception:
        log.exception("failed to post %s", deal["url"])
        return False
    dedup.mark_posted(deal["url"])
    log.info("posted: %s Rs %s (%s%% off) on %s via %s",
             deal["name"][:60], deal["sale_price"],
             deal["discount_pct"], deal["site"], source)
    return True


async def scheduled_round(context: ContextTypes.DEFAULT_TYPE) -> None:
    """JobQueue callback: one check round + post any new deals."""
    dedup: Dedup = context.job.data["dedup"]
    deals = await check_once(context.application, dedup)
    for deal in deals:
        await post_deal(context.application, dedup, deal)
    dedup.prune()
    log.info("round done: %d new deal(s)", len(deals))


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "🔥 Loot Crash Bot is running.\n"
        "I post crash-price deals (90%+ off or under Rs 99, "
        "pan-India only, any product category) to the channel every "
        f"{config.CHECK_INTERVAL_MINUTES} minutes.\n"
        "Commands: /check (run one check now), /test (post a sample deal)."
    )


async def cmd_check(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("Checking all sites now…")
    dedup: Dedup = context.bot_data["dedup"]
    deals = await check_once(context.application, dedup)
    for deal in deals:
        await post_deal(context.application, dedup, deal)
    await update.message.reply_text(
        f"Done: {len(deals)} new deal(s) posted."
        if deals else "Done: no new crash deals found this round.")


async def cmd_test(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Post the sample deal - tests formatting without hitting any site."""
    dedup: Dedup = context.bot_data["dedup"]
    deal = sample_deal()
    await post_deal(context.application, dedup, deal)
    await update.message.reply_text("Sample deal posted to the channel.")


def main() -> None:
    missing = config.validate()
    if missing:
        raise SystemExit(
            "Missing required settings: " + ", ".join(missing) +
            ". Set them in Railway Variables (or a local .env). "
            "See README.md step 1-2.")
    if not config.PAN_INDIA_ONLY:
        log.warning("PAN_INDIA_ONLY is off - v1 rule is pan-India only. "
                    "Local deals should not be posted.")

    dedup = Dedup(config.DB_PATH, config.DEDUP_HOURS)
    app = (Application.builder()
           .token(config.BOT_TOKEN)
           .build())
    app.bot_data["dedup"] = dedup
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("check", cmd_check))
    app.add_handler(CommandHandler("test", cmd_test))

    interval = config.CHECK_INTERVAL_MINUTES * 60
    app.job_queue.run_repeating(
        scheduled_round, interval=interval, first=10,
        data={"dedup": dedup},
    )
    log.info("Loot Crash Bot starting: channel=%s, interval=%sm, "
             "filter=%s%% off or <=Rs %s, pan-India only, "
             "earnkaro=%s",
             config.CHANNEL_ID, config.CHECK_INTERVAL_MINUTES,
             config.MIN_DISCOUNT, config.MAX_PRICE_INR,
             "on" if config.EARNKARO_API_TOKEN else "off (no token)")

    if config.WEBHOOK_URL:
        app.run_webhook(
            listen="0.0.0.0", port=config.PORT,
            url_path=config.BOT_TOKEN,
            webhook_url=f"{config.WEBHOOK_URL.rstrip('/')}/{config.BOT_TOKEN}",
        )
    else:
        app.run_polling()


if __name__ == "__main__":
    main()
