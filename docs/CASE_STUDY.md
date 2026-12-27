# Case study — ShopBot Pro, a Telegram storefront platform

> **Honest framing.** ShopBot Pro is a portfolio product built by
> [Erfan Azari](https://github.com/eazariDev) to demonstrate what he builds
> for sellers. It is **not** presented as a deployed client system: there are
> no invented clients, testimonials, or sales figures. Every number below is
> measured from this repository's own demo seed and test suite, and you can
> reproduce all of it with two commands.

## The problem it solves

Small sellers already live in Telegram: customers ask prices in DMs, orders
get lost in chat history, payment proof is a screenshot, and there is no
catalog, stock count, or sales report. A full e-commerce site is overkill
and a marketplace takes commission. ShopBot Pro turns the chat itself into
the storefront: catalog → cart → checkout → USDT/manual payment → order
tracking, with a web dashboard for the seller.

## What was built

| Area | Implementation |
|---|---|
| Conversation core | Pure FSM (`app/fsm.py`), zero Telegram dependencies; polling/webhook/python-telegram-bot are thin adapters |
| Multi-shop tenancy | Every product/order/customer/discount carries `shop_id`; all queries tenant-scoped and isolation is unit-tested |
| Promotions | Percent/fixed discount codes with minimum subtotal, expiry, and max-uses; applied in chat via `/promo CODE` |
| Retention | Broadcast campaigns to opted-in customers; abandoned-cart reminders that fire exactly once per idle cart |
| Seller dashboard | Stdlib web admin: revenue/orders/customers cards, top products, daily sales chart, orders, products, discount + broadcast forms, CSV export, JSON analytics API, optional token gate |
| Payments | Provider protocol; USDT invoice flow (mock verifier) + manual transfer, swappable for a real explorer/processor with no FSM changes |
| Data | SQLite zero-config with additive migrations from v1; Postgres schema included |
| Languages | English + Persian (فارسی) conversation strings |
| Quality | 29 pytest tests, GitHub Actions CI (Python 3.11/3.12, demo + dashboard smoke tests), Makefile, Docker |

## Measured demo metrics (reproducible)

Seeded demo (`SEED_DEMO=1 python -m app.main dashboard`, 7 labelled demo
orders over 7 days, 1 abandoned cart):

- Revenue (paid/shipped/delivered): **$144.60** across **6 paid orders**
  (7 orders total, 1 pending payment)
- Average paid order: **$24.10**; discounts given: **$5.40** (WELCOME10)
- Top product: Coffee Beans 250g — 4 units, $48.00
- Customers tracked: 7; abandoned carts due a reminder: 1
- Test suite: **29 passed** (`pytest -q`, ~0.3 s); core has **zero runtime
  dependencies** (Python stdlib only), ~1,750 lines including tests

These figures describe the demo dataset only. They prove the analytics,
discount, and reminder pipelines compute correctly — nothing more.

## Design decisions worth asking about

1. **Pure FSM core.** All conversation rules are a function
   `handle(session, text) -> Reply`, so the entire shopping flow — including
   promo codes and payment confirmation — is unit-tested without a bot token.
2. **Money as integer cents** everywhere; discounts floor at zero and are
   consumed only on successful checkout.
3. **Tenant isolation by construction.** Services are bound to one
   `shop_id`; cross-tenant product/order/discount access raises instead of
   leaking, and a test proves it.
4. **Reminders fire once.** A cart snapshot records `reminded_at`; a new
   cart update re-arms it, checkout/cancel clears it.
5. **Additive migrations.** Opening a v1 database upgrades it in place —
   no seller loses their catalog on upgrade.

## What a production deployment adds

Real USDT verification (Tron/EVM explorer or NOWPayments/CryptoBot),
Postgres + Redis-backed sessions, broadcast delivery worker with Telegram
rate-limit handling, HTTPS reverse proxy in front of the dashboard, and
per-seller bot tokens. The seams for each already exist in the code.

## Try it

```bash
python demo.py                                   # chat flow transcript
SEED_DEMO=1 python -m app.main dashboard         # http://localhost:8090
pip install pytest && pytest -q                  # 29 tests
```

Want this for your shop? Telegram **@erfan_azarii** · eazari.dev@gmail.com
