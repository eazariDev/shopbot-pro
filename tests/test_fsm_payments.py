from app.bot import BotAdapter
from app.fsm import Engine, State
from app.payments import CryptoInvoiceMock, ManualPayment
from app.repository import SQLiteRepository
from app.services import Shop

def make_bot():
    shop = Shop(SQLiteRepository()); shop.seed_demo_catalog()
    return BotAdapter(Engine(shop), admin_ids={999}), shop

def test_full_usdt_checkout_flow():
    bot, shop = make_bot()
    assert "Welcome" in bot.handle_text(42, "/start").text
    assert "Coffee" in bot.handle_text(42, "/catalog").text
    bot.handle_text(42, "add:p_coffee"); bot.handle_text(42, "add:p_honey")
    assert "$30.00" in bot.handle_text(42, "/cart").text
    bot.handle_text(42, "/checkout")
    bot.handle_text(42, "Sara Ahmadi"); bot.handle_text(42, "+98 912")
    reply = bot.handle_text(42, "Tehran")
    assert "created" in reply.text and bot.session(42).state == State.PAYMENT
    reply = bot.handle_text(42, "pay:usdt")
    invoice_id = reply.text.split("Invoice:")[1].strip().split()[0]
    reply = bot.handle_text(42, f"paid {invoice_id} abcdef0123456789abcdef01")
    assert "confirmed" in reply.text
    orders = shop.repo.list_orders(42)
    assert orders[0].status.value == "paid" and orders[0].payment_method == "usdt"

def test_manual_payment_and_cancel():
    bot, _ = make_bot()
    bot.handle_text(42, "add:p_tea"); bot.handle_text(42, "/checkout")
    bot.handle_text(42, "Sara"); bot.handle_text(42, "+98")
    bot.handle_text(42, "Tehran")
    assert "Manual payment" in bot.handle_text(42, "pay:manual").text
    assert "Cancelled" in bot.handle_text(42, "/cancel").text
    assert bot.session(42).cart == {}

def test_bad_tx_hash_not_confirmed():
    bot, shop = make_bot()
    bot.handle_text(42, "add:p_tea"); bot.handle_text(42, "/checkout")
    bot.handle_text(42, "Sara"); bot.handle_text(42, "+98"); bot.handle_text(42, "Tehran")
    reply = bot.handle_text(42, "pay:usdt")
    invoice_id = reply.text.split("Invoice:")[1].strip().split()[0]
    bot.handle_text(42, f"paid {invoice_id} not-a-hash")
    assert shop.repo.list_orders(42)[0].status.value == "pending_payment"

def test_crypto_mock_verify_rules():
    shop = Shop(SQLiteRepository()); shop.seed_demo_catalog()
    order = shop.checkout(1, {"p_tea": 1}, "A", "1", "X")
    provider = CryptoInvoiceMock()
    inv = provider.create_invoice(order)
    assert inv.currency == "USDT" and inv.amount == "9.00"
    assert not provider.verify(inv, "xyz")
    assert provider.verify(inv, "0123456789abcdef0123") and inv.status == "paid"

def test_manual_provider_requires_admin_proof():
    shop = Shop(SQLiteRepository()); shop.seed_demo_catalog()
    order = shop.checkout(1, {"p_tea": 1}, "A", "1", "X")
    inv = ManualPayment().create_invoice(order)
    assert not ManualPayment().verify(inv, "receipt-photo")
    assert ManualPayment().verify(inv, "admin-confirmed")
