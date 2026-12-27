# ShopBot Pro — Telegram storefront for sellers

**Sell inside Telegram.** Catalog, cart, checkout, promo codes, USDT/manual
payments, broadcasts, abandoned-cart reminders, and a web sales dashboard —
in **English and Persian (فارسی)**, for one shop or many.

Built by **Erfan Azari** (Backend & AI Engineer) as a client-ready product:
the conversation core is a **pure, testable FSM** with zero Telegram
dependencies, the core runs on the **Python standard library only**, and
every feature below is covered by the test suite.

> Portfolio product — see [docs/CASE_STUDY.md](docs/CASE_STUDY.md) for honest
> framing and measured demo metrics, and
> [docs/SELLER_ONBOARDING.md](docs/SELLER_ONBOARDING.md) for the seller guide.

## Features

- 🛍️ **Storefront bot** — catalog with stock, inline-keyboard cart, FSM
  checkout (name/phone/address), order lifecycle
  `pending_payment → paid → shipped → delivered`
- 🏬 **Multi-shop tenancy** — many seller storefronts in one deployment;
  products, orders, customers, and discounts are tenant-scoped and
  isolation-tested
- 🎟️ **Discount codes** — percent or fixed amount, minimum subtotal, expiry,
  max uses; customers apply with `/promo CODE`
- 📣 **Broadcasts** — announcements queued for opted-in customers, with
  audience size recorded per campaign
- 🛒 **Abandoned-cart reminders** — idle carts get exactly one nudge with
  their total and a promo hook; checkout/cancel clears the cart
- 📊 **Web admin dashboard** — revenue/orders/customers, top products, daily
  sales, orders, products, discount + broadcast forms, **CSV export**,
  JSON analytics API, optional token gate
- 💵 **Payments abstraction** — USDT invoice flow + manual transfer;
  production verifier swaps in with zero FSM changes
- 🌐 **EN/FA i18n**, 🗄️ SQLite with additive migrations (Postgres schema
  included), 🐳 Docker, ✅ **29 pytest tests** + GitHub Actions CI

## Quick start

```bash
python demo.py                 # offline chat-flow transcript, no token
make dashboard                 # web dashboard + demo data → localhost:8090
pip install pytest && pytest   # 29 tests

cp .env.example .env           # BOT_TOKEN (from @BotFather), ADMIN_IDS
python -m app.main polling     # or: webhook | dashboard
docker compose up -d           # containerized bot
```

Dashboard in production: set `DASHBOARD_TOKEN` and put it behind HTTPS.

## Architecture

```mermaid
flowchart LR
    U[Telegram customer] -->|polling / webhook| A[BotAdapter]
    S[Seller] -->|browser| D[Web dashboard<br/>app/dashboard.py]
    S -->|admin commands| A
    A --> FSM[Engine FSM<br/>pure core]
    FSM --> SVC[Shop services<br/>cart · checkout · discounts]
    D --> SVC
    SVC --> AN[Analytics · CSV export]
    SVC --> BC[Broadcasts · cart reminders]
    FSM --> PAY[Payments<br/>USDT · manual]
    SVC --> REPO[(Repository<br/>SQLite → Postgres<br/>tenant-scoped by shop_id)]
```

Conversation states: `IDLE → BROWSING → CART → NAME → PHONE → ADDRESS → PAYMENT → DONE`

## Seller commands (Telegram)

```
/admin_add Name | 12.50 | 40 | description     /admin_orders
/admin_status <order_id> shipped               /admin_paid <order_id>
/admin_stock <product_id> 10                   /admin_stats
/admin_discount SAVE15 15% 20                  /admin_broadcast <message>
/admin_reminders                               /admin_export
```

Customers: `/catalog`, `/cart`, `/promo CODE`, `/checkout`, `lang:fa`.

## Packages & pricing

| Package | Includes | From |
|---|---|---|
| Menu / info bot | Commands, menus, FAQ, lead capture | $120 |
| **ShopBot Pro — Starter** | Catalog, cart, orders, admin commands, EN/FA | $300 |
| **ShopBot Pro — Growth** | Starter + USDT payments, discount codes, broadcasts, cart reminders | $450 |
| **ShopBot Pro — Platform** | Growth + web dashboard, analytics, CSV export, multi-shop | $650 |
| Shop + AI assistant | LLM product Q&A / RAG over your catalog | $600 |
| Custom development | Integrations, new channels, automation | $20/hr |

50% upfront or escrow. Source code + Docker deployment included,
1 week of bug-fix support. Seller onboarding guide included with every
package — see [docs/SELLER_ONBOARDING.md](docs/SELLER_ONBOARDING.md).

## FAQ

**Do I need a website or marketplace account?** No — your Telegram bot is
the storefront, and the dashboard is a private link only you use.

**How do customers pay?** USDT (crypto) invoice in chat, or manual bank
transfer you confirm with `/admin_paid`. Card processors can be added.

**Can I run several shops?** Yes — Platform package is multi-tenant: each
shop's catalog, orders, customers, and discounts are isolated.

**What do I need to start?** A bot token from @BotFather, your product
list, and payment details. Onboarding takes one day; see the seller guide.

**Is my data locked in?** No — orders export to CSV anytime, the database
is standard SQLite/Postgres, and you receive the full source code.

**What languages?** English and Persian out of the box; adding a language
is one translation dict.

## Project layout

```
app/fsm.py         pure conversation engine (states, promo, keyboards)
app/services.py    catalog/cart/checkout, discounts, broadcasts, reminders,
                   analytics, CSV export
app/dashboard.py   web admin dashboard (stdlib HTTP, token gate)
app/models.py      domain models incl. tenants, discounts, campaigns, carts
app/repository.py  SQLite repository, tenant-scoped, additive migrations
app/payments.py    payment provider protocol + USDT mock + manual
app/admin.py       seller admin commands
app/bot.py         Telegram update adapter (+ optional PTB wiring)
app/main.py        polling / webhook / dashboard entrypoints
demo.py            offline end-to-end transcript
docs/              case study + seller onboarding guide
tests/             29 tests: shop, FSM+payments, admin/i18n, product features
```

## Contact

Telegram **@erfan_azarii** · eazari.dev@gmail.com · github.com/eazariDev

*Portfolio product: payment verification is mocked and demo sales are
labelled seed data; no real funds move and no client results are claimed.*
