"""EN/FA translations. Add a language by adding one dict."""
STRINGS = {
 "en": {
  "welcome": "Welcome to {shop}! Browse the catalog, add items to your cart, and check out in chat.",
  "catalog": "Catalog", "cart": "Cart", "checkout": "Checkout", "empty_cart": "Your cart is empty.",
  "added": "Added {name} x{qty}.", "total": "Total: {total}", "out_of_stock": "Sorry, {name} is out of stock.",
  "ask_name": "What is your full name?", "ask_phone": "What is your phone number?",
  "ask_address": "What is your delivery address?", "choose_payment": "Choose a payment method:",
  "order_created": "Order {order_id} created. Total {total}.",
  "pay_usdt": "Pay {amount} USDT (TRC20) to:\n{address}\nInvoice: {invoice_id}\nThen send: paid {invoice_id} <tx_hash>",
  "pay_manual": "Manual payment: transfer {total} and send a receipt to the admin. Order: {order_id}",
  "paid_ok": "Payment confirmed for order {order_id}. Thank you!",
  "cancelled": "Cancelled. Send /start to begin again.",
  "unknown": "I didn't understand. Send /catalog or /cart.",
  "admin_only": "Admins only.", "language_set": "Language set to English.",
  "promo_applied": "Promo {code} applied: -{amount}.", "promo_invalid": "That promo code is not valid for this cart.",
  "discount_line": "Discount ({code}): -{amount}", "ask_promo": "Send /promo CODE to apply a discount.",
 },
 "fa": {
  "welcome": "به {shop} خوش آمدید! محصولات را ببینید، به سبد اضافه کنید و همین‌جا پرداخت کنید.",
  "catalog": "کاتالوگ", "cart": "سبد خرید", "checkout": "تسویه", "empty_cart": "سبد خرید شما خالی است.",
  "added": "{name} ×{qty} اضافه شد.", "total": "مجموع: {total}", "out_of_stock": "متأسفیم، {name} موجود نیست.",
  "ask_name": "نام و نام خانوادگی شما چیست؟", "ask_phone": "شماره تماس شما چیست؟",
  "ask_address": "آدرس تحویل چیست؟", "choose_payment": "روش پرداخت را انتخاب کنید:",
  "order_created": "سفارش {order_id} ثبت شد. مجموع {total}.",
  "pay_usdt": "مبلغ {amount} USDT (TRC20) را به آدرس زیر بفرستید:\n{address}\nفاکتور: {invoice_id}\nسپس بفرستید: paid {invoice_id} <tx_hash>",
  "pay_manual": "پرداخت دستی: مبلغ {total} را واریز کنید و رسید را برای مدیر بفرستید. سفارش: {order_id}",
  "paid_ok": "پرداخت سفارش {order_id} تأیید شد. ممنون!",
  "cancelled": "لغو شد. برای شروع دوباره /start را بفرستید.",
  "unknown": "متوجه نشدم. /catalog یا /cart را بفرستید.",
  "admin_only": "فقط مدیران.", "language_set": "زبان روی فارسی تنظیم شد.",
  "promo_applied": "کد تخفیف {code} اعمال شد: ‎-{amount}", "promo_invalid": "این کد تخفیف برای سبد شما معتبر نیست.",
  "discount_line": "تخفیف ({code}): ‎-{amount}", "ask_promo": "برای تخفیف ‎/promo CODE را بفرستید.",
 },
}
def t(lang: str, key: str, **fmt) -> str:
    table = STRINGS.get(lang, STRINGS["en"])
    return table.get(key, STRINGS["en"].get(key, key)).format(**fmt)
