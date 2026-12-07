# Loot Crash Bot 🤖🔥

A Telegram bot that watches 8 Indian shopping sites for **crash-price
deals — 90–95% off, or under ₹100 — and auto-posts them to your
Telegram channel**. Runs 24×7 on a free Railway server, so your PC
never needs to stay on. You manage it from your phone on Telegram.

**Channel name: LootCrashIndia — `@LootCrashIndia`**
(If that username is taken, try `@LootCrashDeals` or `@CrashLootIndia`.
Keep it short, English, and easy to spell out loud.)

## The v1 rule — pan-India only

**Only post deals anyone in India can order. Do NOT post
city / store / pincode-specific deals in v1.**

Why: if a deal only works in one city or store, most members click
it, cannot order it, and leave the channel. A 95%-off deal that
only 1% of members can buy is worse than no post at all.

How the code enforces it:
- Every deal has a `pan_india` flag (`checker/base.py`).
  `is_crash_deal()` returns `False` for any deal with
  `pan_india=False`, no matter how big the discount is.
- National sites (Flipkart, Meesho, Amazon, Amazon Minutes) set
  `pan_india=True` — they deliver across India.
- Hyperlocal sites (Zepto, Blinkit, Flipkart Minutes, Instamart)
  set `pan_india=False` — their stock is city/store-limited — so
  their deals are logged as skipped and never posted in v1.
- Posts have **no location field** — no pincode, no city, no store
  in the message. `PINCODE` is not used in v1 at all.

**Location-specific deals are out of scope for v1.** They can be
added later (v2) with a clear label at the top of the post, e.g.
"📍 Only for Mumbai" — never without that label. Do not just flip
`PAN_INDIA_ONLY` off; v2 needs the label in `formatter.py` first.

## The 8 sites

| # | Site | Status in v1 | Pan-India? |
|---|------|--------------|------------|
| 1 | Zepto | Checker built, deals **skipped in v1** (hyperlocal) | No — city/store |
| 2 | Swiggy Instamart | **Stub** — needs Swiggy sign-in (phone OTP), and hyperlocal | No — city/store |
| 3 | Flipkart Minutes | Checker built, deals **skipped in v1** (hyperlocal) | No — city/store |
| 4 | Amazon Minutes (Amazon Now / Fresh) | Wrapper over Amazon, last priority | Yes (national) |
| 5 | Blinkit | Checker built, deals **skipped in v1** (hyperlocal) | No — city/store |
| 6 | Flipkart | Checker built, posts pan-India deals | Yes |
| 7 | Amazon India (amazon.in) | Checker built, **last** — see Amazon warning below | Yes |
| 8 | Meesho | Checker built, posts pan-India deals | Yes |

Priority order in code (`checker/__init__.py`): Zepto, Instamart,
Flipkart Minutes, Blinkit, Flipkart, Meesho, Amazon Minutes,
Amazon. The bot stops a round early once it has 5 new deals, so
Amazon is only hit when the other sites found nothing.

Filter (all sites): discount **≥90% OR sale price ≤ ₹99**, in stock
only. Change with `MIN_DISCOUNT` / `MAX_PRICE_INR` in Railway.
No deal is reposted within 24 hours (`DEDUP_HOURS`, SQLite
`posted.db`).

## All categories — any product, not just electronics

The bot used to search only 7 terms (earphones, usb cable, …),
so a 95%-off shoe or mixer would never be seen. Since v1.1
(7 Dec 2026) it searches **28 broad terms across all categories**:

- **Electronics:** earphones, usb cable, mobile charger, smartwatch,
  bluetooth speaker, power bank, mouse, keyboard
- **Fashion:** shoes, tshirt, kurti, saree, sunglasses, handbag
- **Home & kitchen:** mixer grinder, pressure cooker, bedsheet,
  water bottle, wall sticker, lamp
- **Beauty / personal care:** earrings, shampoo, perfume
- **Toys / sports:** toy, football
- **Baby / home essentials / stationery:** diaper, soap, notebook

Every search is sorted price-ascending, so the cheapest (most
discounted) listings surface first — that is effectively the
clearance surface for that category.

**Query rotation — why one round does not check all 28 terms:**
a full round already takes ~4 min (sites are slow / rate-limit),
and the scheduler fires every 2 min, so checking all 28 terms in
one round would time out and overlap. Instead each round checks
**8 terms** (`QUERIES_PER_ROUND`, changeable in Railway Variables),
rotating round-robin by a round counter persisted in the dedup
database (`Dedup.next_round()`): round 0 → terms 0–7, round 1 →
8–15, round 2 → 16–23, round 3 → 24–27, round 4 → back to 0–7.
All 28 terms are covered over 4 rounds (~8 min at a 2-min
interval), with no repeats inside a round and no deal reposted
within 24 hours. A category is therefore checked at least once
every ~8 minutes, not every 2 minutes — that is the trade-off
for covering all categories without timing out.

**No separate deals/clearance page:** evaluated 7 Dec 2026 and
deliberately not added. Flipkart's offers page is JS-rendered
(no product links in the HTML the bot reads), Amazon Today's
Deals 503-blocks bots (verified live), and Meesho has no public
clearance URL. The price-ascending search per category already
finds the cheapest listings, which is the same signal a
clearance page would give.

## ⚠️ Amazon warning — read this before expecting Amazon deals

In real testing on 7 Dec 2026, **every Amazon.in page returned
503 "Oops! It's rush hour"** — home page, Today's Deals, even a
plain earphones search — after reloads and 60–120 second waits.
The block was IP / rate-limiting. No Amazon price, stock or
delivery could be verified, so no Amazon deal was posted.

That is expected for a scraper, not a bug. This bot handles it by:
- checking Amazon **last**, once per round, with 5-second gaps,
- backing off hard on 429/503 instead of retrying in a loop,
- returning `[]` when blocked, so the other 7 sites still post.

**Preferred Amazon route (v2):** Amazon Product Advertising API
via your Associates account (`AMAZON_TAG`). That is the legitimate
way to get live Amazon prices. Do not try to beat the 503 by
checking faster — that gets the IP blocked for longer.

## EarnKaro auto-conversion — how the bot earns on every post

**Flow (verified live 7 Dec 2026 on ek.affiliaters.in/developers):**
```
bot finds a crash deal (Flipkart / Amazon / Meesho / Myntra / Ajio / Croma …)
  -> affiliate.convert_link() calls the EarnKaro converter API
       POST https://ekaro-api.affiliaters.in/api/converter/public
       Headers: Authorization: Bearer <EARNKARO_API_TOKEN>
                Content-Type: application/json
       Body: {"deal": "<product url>", "convert_option": "convert_only"}
       ("convert_option" is "convert_only" or "convert_share";
        fallback body if the first fails is {"deal": "<product url>"})
  -> EarnKaro returns a short profit link (fktr.in / fkrt.cc) — as a
     profit_link / short_link / converted_url field, or inside
     converted text — and the code extracts the first fktr.in link
     from the reply text if needed
  -> bot.py stores it as deal["buy_link"] and formatter.py posts
     THAT link as the "Buy here" link to @LootCrashIndia
```
The old body `{"url": "<product url>"}` is wrong and was replaced
on 7 Dec 2026 — the API expects `"deal"`, not `"url"`.

**Where the token comes from:**
EarnKaro.com > Profile > Account Settings > Developer / API Token.
Copy the Bearer Token string and paste it in **Railway → Variables**
as `EARNKARO_API_TOKEN`. Never commit it to git, never paste it
into a public repo, and never send it in a chat — a token in git
history or in a chat log is a leaked credential.

**Fallback behaviour (the post is never blocked):**
- No `EARNKARO_API_TOKEN` set → no API call is made at all; the
  bot posts the fallback link (see below) and logs
  `no EarnKaro conversion … posting original link`.
- API fails / times out / 401 / 403 / returns no link → logged
  (`EarnKaro conversion failed …` / `rejected (401) - check
  EARNKARO_API_TOKEN`), and the bot posts the fallback link.
- Fallback: Amazon + `AMAZON_TAG` set → `?tag=<your-tag>` is
  appended to the amazon.in link. Flipkart / everything else →
  the original product link (convert it manually in the EarnKaro
  app — earnkaro.com > Make Links — if you want that one sale
  tracked).
- A profit link is only ever used if EarnKaro returned it in
  that run and it starts with `http(s)`. No fake `fktr.in` link
  is ever hardcoded or invented.

**If EarnKaro gives you a different endpoint:**
The endpoint and payload above were verified live on
ek.affiliaters.in/developers on 7 Dec 2026. The default in
`config.py` / `.env.example` is the verified converter
`https://ekaro-api.affiliaters.in/api/converter/public`.
If your EarnKaro dashboard shows a different URL, set
`EARNKARO_API_URL` to that URL in Railway Variables — do not
edit the code for it. Supported retailers via EarnKaro:
Flipkart, Myntra, Ajio, Croma (plus other EarnKaro partners
through the same converter).

**Test it without a live call:**
`python test_check.py --sample` mocks the EarnKaro call — it
checks (a) no token → no API call, original link used,
(b) mocked success → the converted link is the Buy link,
(c) mocked failure → falls back to the original link.

## Project layout

```
loot-crash-bot/
├── bot.py               # main bot: polling/webhook, scheduler, /start /check /test
├── config.py            # env-var config (no secrets in code)
├── checker/
│   ├── base.py          # fetch, price parsing, pan-India + crash-deal filter
│   ├── zepto.py         # Zepto (hyperlocal - skipped in v1)
│   ├── instamart.py     # Instamart stub (needs login + hyperlocal)
│   ├── minutes.py       # Flipkart Minutes (hyperlocal - skipped in v1)
│   ├── blinkit.py       # Blinkit (hyperlocal - skipped in v1)
│   ├── flipkart.py      # Flipkart (pan-India)
│   ├── meesho.py        # Meesho (pan-India)
│   ├── amazon_minutes.py# Amazon Minutes, wrapper over Amazon
│   └── amazon.py        # Amazon India (last, slow, often 503)
├── dedup.py             # SQLite: no repost within 24h
├── formatter.py         # channel post format (no location field in v1)
│                        # uses deal["buy_link"] (EarnKaro profit link) when set
├── affiliate.py         # EarnKaro auto-converter + Amazon-tag / original fallbacks
├── test_check.py        # run a check WITHOUT posting (incl. mocked EarnKaro test)
├── requirements.txt
├── Procfile / railway.json   # Railway deployment
├── .env.example         # copy to .env for local testing
└── README.md            # this file
```

## Step 0 — What you need (5 minutes, all on your phone)

1. A Telegram account.
2. An EarnKaro account (easiest affiliate route — see Step 4).
   Direct Amazon / Flipkart affiliate accounts can come later.
3. A free Railway account (railway.app — sign up with Google/GitHub).
4. This code on GitHub (upload the `loot-crash-bot` folder).

No real bot token, password or affiliate ID is in this repo — only
placeholders. Never paste a real token into a public repo.

## Step 1 — Create the channel (2 minutes, on your phone)

1. Telegram → hamburger menu (☰) → **New Channel**.
2. Name: **LootCrashIndia**, description e.g.
   "Crash price loot deals — 90% off or under ₹99, pan-India. Affiliate links."
3. Choose **Public** and set the link to `t.me/LootCrashIndia`.
   (If taken, use `LootCrashDeals` and update `TELEGRAM_CHANNEL_ID`.)
4. Add yourself as the first subscriber to finish creation.

## Step 2 — Create the bot with BotFather (2 minutes)

1. In Telegram search, open **@BotFather** → Start.
2. Send `/newbot`, then a display name (e.g. `Loot Crash Bot`),
   then a username ending in `bot` (e.g. `lootcrashindia_bot`).
3. BotFather replies with a **token** like `123456789:AAF...`.
   Copy it — it is a password. Never share it or post it publicly.
4. Add the bot to your channel as admin:
   Channel → ⋮ → Manage Channel → Administrators → Add Admin →
   search your bot username → grant **only Post Messages**.
   (A bot that is only a member cannot post — this is the step
   everyone misses.)

## Step 3 — Deploy on Railway, free (10 minutes, no PC needed)

Railway Free gives $5 of usage a month with no card, and a polling
bot stays awake because it keeps sending requests to Telegram.
Render Free is **not** suitable — it sleeps after 15 minutes with
no traffic. Oracle Always Free (2 small VMs) is the other free
option, but needs a card and approval can be slow.

1. Push this folder to a GitHub repo (phone: GitHub app, or ask
   for help uploading it).
2. railway.app → New Project → Deploy from GitHub → pick the repo.
3. Railway detects Python from `requirements.txt` and uses
   `railway.json` (`python bot.py`). No Procfile worker needed
   beyond what is already here.
4. In Railway → Variables, add:
   - `TELEGRAM_BOT_TOKEN` = the token from BotFather
   - `TELEGRAM_CHANNEL_ID` = `@LootCrashIndia`
   - `EARNKARO_API_TOKEN` = your EarnKaro Bearer Token
     (EarnKaro.com > Profile > Account Settings > Developer /
     API Token — see "EarnKaro auto-conversion" above)
   - (Optional) `CHECK_INTERVAL_MINUTES` = `2` (production value
     since 7 Dec 2026; a round takes ~4 min, so 2-min scheduling
     may skip some runs while a round is still going — expected)
   - (Optional) `QUERIES_PER_ROUND` = `8` — how many of the 28
     all-category search terms each round checks (see
     "All categories" above; 4 rounds cover all 28 terms)
   - Leave `PINCODE` empty — not used in v1.
   - Leave `AMAZON_TAG` blank until you have a direct Amazon
     Associates tag; it is only a fallback if EarnKaro fails.
5. Deploy. In the logs you should see:
   `Loot Crash Bot starting: channel=@LootCrashIndia, interval=2m,
   filter=90% off or <=Rs 99, pan-India only, earnkaro=on`
6. DM your bot `/start` — it should reply. Then `/test` — it
   should post the sample deal to the channel. If `/test` works,
   the whole chain (bot → channel → formatting) works.

## Step 4 — Your affiliate links (this is how you earn)

Without affiliate links the bot still posts, but you earn nothing.
The bot now converts links **automatically** via EarnKaro — see
"EarnKaro auto-conversion" above for the full flow.

1. Install the EarnKaro app / go to earnkaro.com, sign up with
   your mobile number. (Sachin's account is already created:
   User ID 2958285.)
2. Inside EarnKaro, apply for Amazon and Flipkart.
   EarnKaro pays up to ~8% on Flipkart and ~4.8% on Amazon
   (check the app for current rates), and you can withdraw
   from ₹10. (Rates change — check the app.)
3. Copy your API Bearer Token: EarnKaro.com > Profile >
   Account Settings > Developer / API Token. Paste it in
   Railway → Variables as `EARNKARO_API_TOKEN`. Never commit
   it to git and never send it in a chat.
4. The bot then does the rest: every deal it finds is sent to
   EarnKaro first, the returned `fktr.in` profit link is posted
   as the Buy link, and if conversion fails the original link
   is posted instead (never blocked, never a fake link).
   To convert a link by hand instead: earnkaro.com > Make Links,
   paste the product link → copy the "Profit Link" → share it.
5. Later, direct accounts:
   - Amazon: `affiliate-program.amazon.in` — free, but you must
     make **3 qualifying sales within 180 days** or the account
     closes. Commission 0–8% by category. Make links with the
     SiteStripe "Get Link" bar; set the tag as `AMAZON_TAG`
     (e.g. `lootcrash-21`) and the bot appends it to amazon.in links
     only when EarnKaro conversion fails.
   - Flipkart: `affiliate.flipkart.com` — free, commission 0–8%,
     payout only after ₹25,000. Direct sign-up opens and closes,
     so most creators join via EarnKaro / Cuelinks instead.
6. Always keep the "Affiliate link" line in the post — Amazon and
   Indian advertising rules require disclosure.

## Step 5 — Test without posting

On your computer (or Railway shell), after
`pip install -r requirements.txt`:

```bash
# Print the formatted sample post (no site hit, no Telegram post)
python test_check.py --sample

# Check one site, one query, without posting
python test_check.py --site check_flipkart --query earphones
python test_check.py --site check_zepto --query "usb cable"

# All 8 checkers, one query, without posting
python test_check.py --all --query earphones
```

`--sample` also checks the filter: the pan-India sample must pass,
and the same deal with `pan_india=False` must be rejected. It also
tests the EarnKaro path with a mock (no live API call): no token →
no call, original link used; mocked success → converted link is
the Buy link; mocked failure → falls back to the original link.

## Step 6 — Grow the channel and start earning

1. Post 10–20 real crash deals a day, not 100 spam posts.
   The bot caps itself at 5 new deals per round.
2. Share `t.me/LootCrashIndia` in WhatsApp groups, friends,
   Instagram bio. The first 1,000 members are the hardest.
3. Check EarnKaro / Associates dashboards daily for clicks and
   orders. Money comes 30–60 days after delivery, not instantly.
4. Realistic expectation: first month ₹0–500 while you grow.
   With 5,000+ active members, ₹5,000–20,000/month is possible,
   depending on how many buy. No earnings are guaranteed.

## Troubleshooting

| Problem | What to do |
|---|---|
| Bot doesn't reply to `/start` | Wrong token in Railway Variables, or bot not started. Redeploy, check logs. |
| `/test` works but no auto posts | Normal on quiet days — the filter is strict (90%+ / under ₹99, pan-India only). Run `/check` and watch the logs. Also note rotation: each round checks only 8 of the 28 terms, so a category is re-checked about every 8 minutes, not every 2. |
| A category never seems to post | Check the logs for that round's query list (`round N: checking queries [...]`). All 28 terms are covered over 4 rounds; if a term's site is blocked (403/503) that round returns nothing for it. |
| "Bot is not an admin" / post fails | Re-add the bot as channel admin with Post Messages on. |
| Amazon returns nothing | Expected — 503 rate-limit (see Amazon warning). Other sites still post. Wait, don't check faster. |
| Zepto / Blinkit / Minutes return nothing | Expected in v1 — hyperlocal deals are skipped by the pan-India rule. Flipkart / Meesho / Amazon are the posting sites in v1. |
| Instamart returns nothing | Expected — stub, needs Swiggy sign-in. See `checker/instamart.py`. |
| Railway free credit runs out | $5/month covers a small polling bot. If it stops, upgrade to the $5/month Hobby plan or a ₹300/month VPS. |
| EarnKaro conversion returns nothing / 401 | Token missing, wrong, or not approved for API access. Check `EARNKARO_API_TOKEN` in Railway Variables (EarnKaro.com > Profile > Account Settings > Developer / API Token). The bot still posts with the original link — check the logs for `EarnKaro conversion failed / rejected`. If your dashboard shows a different converter URL, set `EARNKARO_API_URL` to it. |

## Out of scope for v1 (later)

- Location-specific deals (city / store / pincode) — needs a clear
  location label at the top of the post first.
- Amazon Product Advertising API (preferred Amazon route).
- Price-history checks (to catch inflated MRPs).
