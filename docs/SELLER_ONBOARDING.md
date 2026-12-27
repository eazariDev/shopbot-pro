# Seller onboarding — your ShopBot Pro store in one day

For sellers buying a ShopBot Pro deployment. No technical skills needed
after handover; your developer (Erfan) handles setup.

## 1. What you provide (15 minutes)

- A bot token: message [@BotFather](https://t.me/BotFather) → `/newbot` →
  send Erfan the token (never share it publicly).
- Your product list: name, price, stock, short description, category
  (a spreadsheet or even a chat message is fine).
- How customers pay you: USDT wallet address (TRC20) and/or bank details
  for manual transfers.
- Shop name, language (English / فارسی / both), and your Telegram user ID
  (for admin commands — Erfan will show you how to find it).

## 2. What you get

- Your storefront bot: catalog, cart, checkout, promo codes, order tracking
- Web dashboard (private link + token): sales, orders, top products,
  discount codes, broadcasts, CSV export for your accountant
- Admin commands inside Telegram for day-to-day work
- Source code + Docker deployment on your server/VPS, 1 week bug-fix support

## 3. Daily seller routine (5 minutes)

| Task | How |
|---|---|
| See today's sales | Dashboard overview, or `/admin_stats` in the bot |
| Add a product | `/admin_add Name \| 12.50 \| 40 \| description` |
| Restock | `/admin_stock <product_id> 25` |
| Ship an order | `/admin_status <order_id> shipped` |
| Confirm a bank transfer | `/admin_paid <order_id>` |
| Run a promotion | `/admin_discount SAVE15 15% 20` (15% off orders ≥ $20), announce it with `/admin_broadcast` |
| Win back browsers | `/admin_reminders` lists abandoned carts due a nudge |
| Monthly bookkeeping | Dashboard → **Export CSV** |

## 4. Customer experience

`/start` → browse catalog → tap ➕ → `/cart` → optional `/promo CODE` →
`/checkout` → name/phone/address → pay USDT or manual transfer → order
confirmed in chat. Customers can switch language anytime (`lang:fa`).

## 5. Rules that keep you safe

- Never share your bot token or dashboard token; anyone with them controls
  your shop. If leaked, ask Erfan to rotate them immediately.
- Broadcasts only reach customers who interacted with your bot and stayed
  opted in — don't buy follower lists; Telegram bans spam bots.
- Check USDT payments in your wallet before shipping high-value orders
  until auto-verification is enabled for your deployment.

## 6. Upgrades when you grow

Auto-verified crypto payments, card payments, AI product assistant
(RAG over your catalog), multi-shop/franchise mode, Postgres + analytics
warehouse, Instagram/WhatsApp storefronts. Ask for a quote: @erfan_azarii.
