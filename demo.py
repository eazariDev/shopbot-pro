"""Offline demo: full shopping flow without a Telegram token.

  python demo.py
"""
from app.bot import BotAdapter
from app.fsm import Engine
from app.repository import SQLiteRepository
from app.services import Shop

def main() -> None:
    shop = Shop(SQLiteRepository()); shop.seed_demo_catalog()
    bot = BotAdapter(Engine(shop, "Erfan's Demo Shop"), admin_ids={999})
    script = [
        (42, "/start"), (42, "/catalog"), (42, "add:p_coffee"), (42, "add:p_honey"),
        (42, "/cart"), (42, "/checkout"), (42, "Sara Ahmadi"),
        (42, "+98 912 000 0000"), (42, "Tehran, Valiasr St. No. 1"),
        (42, "pay:usdt"),
    ]
    invoice_id = ""
    for user, text in script:
        reply = bot.handle_text(user, text)
        print(f"\n👤 {text}\n🤖 {reply.text}")
        if "Invoice:" in reply.text:
            invoice_id = reply.text.split("Invoice:")[1].strip().split()[0]
    reply = bot.handle_text(42, f"paid {invoice_id} abcdef0123456789abcdef01")
    print(f"\n👤 paid {invoice_id} <tx_hash>\n🤖 {reply.text}")
    print("\n--- Promo code ---")
    bot.handle_text(43, "add:p_coffee"); bot.handle_text(43, "add:p_honey")
    print(f"\n👤 /promo WELCOME10\n🤖 {bot.handle_text(43, '/promo WELCOME10').text}")

    print("\n--- Admin ---")
    for cmd in ["/admin_stats", "/admin_orders",
                "/admin_add Saffron 1g | 25.00 | 20 | Premium grade",
                "/admin_discount SAVE15 15% 20",
                "/admin_broadcast 🎉 Weekend sale: 15% off with SAVE15",
                "/admin_export"]:
        print(f"\n👤 {cmd}\n🤖 {bot.handle_text(999, cmd).text}")
    print("\n--- Analytics (JSON summary) ---")
    a = shop.analytics()
    print(f"Revenue {a['revenue']} · orders {a['orders']} · "
          f"customers {a['customers']} · top: "
          f"{a['top_products'][0]['name'] if a['top_products'] else '-'}")
    print("Web dashboard:  SEED_DEMO=1 python -m app.main dashboard"
          "  ->  http://localhost:8090")

    print("\n--- Persian (FA) ---")
    for text in ["lang:fa", "/start", "/catalog"]:
        print(f"\n👤 {text}\n🤖 {bot.handle_text(7, text).text}")

if __name__ == "__main__":
    main()
