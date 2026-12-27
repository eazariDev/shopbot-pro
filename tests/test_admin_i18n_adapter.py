from app.bot import BotAdapter
from app.fsm import Engine
from app.i18n import t
from app.repository import SQLiteRepository
from app.services import Shop

def make_bot():
    shop = Shop(SQLiteRepository()); shop.seed_demo_catalog()
    return BotAdapter(Engine(shop), admin_ids={999}), shop

def test_admin_only():
    bot, _ = make_bot()
    assert bot.handle_text(42, "/admin_stats").text == "Admins only."
    assert "Products: 4" in bot.handle_text(999, "/admin_stats").text

def test_admin_add_and_stock():
    bot, shop = make_bot()
    reply = bot.handle_text(999, "/admin_add Saffron 1g | 25.00 | 20 | Premium")
    assert "Added Saffron" in reply.text
    assert any(p.name == "Saffron 1g" for p in shop.catalog())
    assert "stock = 5" in bot.handle_text(999, "/admin_stock p_mug 5").text

def test_admin_orders_and_status():
    bot, shop = make_bot()
    order = shop.checkout(42, {"p_tea": 1}, "Sara", "+98", "Tehran")
    assert order.id in bot.handle_text(999, "/admin_orders").text
    assert "shipped" in bot.handle_text(999, f"/admin_status {order.id} shipped").text
    assert "paid" in bot.handle_text(999, f"/admin_paid {order.id}").text

def test_i18n_en_fa_and_fallback():
    assert "Welcome" in t("en", "welcome", shop="X")
    assert "خوش آمدید" in t("fa", "welcome", shop="X")
    assert t("de", "catalog") == "Catalog"  # unknown lang -> EN

def test_persian_conversation():
    bot, _ = make_bot()
    bot.handle_text(7, "lang:fa")
    assert "خوش آمدید" in bot.handle_text(7, "/start").text
    assert "کاتالوگ" in bot.handle_text(7, "/catalog").text

def test_webhook_update_adapter():
    bot, _ = make_bot()
    payload = bot.handle_update({"message": {
        "from": {"id": 42}, "chat": {"id": 100}, "text": "/catalog"}})
    assert payload["method"] == "sendMessage" and payload["chat_id"] == 100
    assert payload["reply_markup"]["inline_keyboard"]
    cb = bot.handle_update({"callback_query": {
        "from": {"id": 42}, "data": "add:p_coffee",
        "message": {"chat": {"id": 100}}}})
    assert "Added" in cb["text"]
    assert bot.handle_update({}) is None
