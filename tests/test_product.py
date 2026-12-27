"""ShopBot Pro product features: discounts, tenancy, broadcasts,
abandoned carts, analytics, CSV export, dashboard."""
import json, time
import pytest
from app.bot import BotAdapter
from app.dashboard import make_handler, overview_html, seed_dashboard_demo
from app.fsm import Engine
from app.models import OrderStatus, Product, ShopTenant
from app.repository import SQLiteRepository
from app.services import Shop, ShopError

@pytest.fixture()
def shop():
    s = Shop(SQLiteRepository()); s.seed_demo_catalog(); return s

# discounts ---------------------------------------------------------------
def test_percent_discount_checkout(shop):
    order = shop.checkout(42, {"p_coffee": 1, "p_honey": 1}, "Sara", "+98",
                          "Tehran", discount_code="welcome10")
    assert order.subtotal_cents == 3000
    assert order.discount_cents == 300 and order.total_cents == 2700
    assert shop.repo.get_discount("WELCOME10").used_count == 1

def test_fixed_discount_min_subtotal_and_expiry(shop):
    shop.create_discount("SAVE5", amount_off_cents=500, min_subtotal_cents=2000)
    with pytest.raises(ShopError):
        shop.quote_discount({"p_tea": 1}, "SAVE5")          # below minimum
    d, cents = shop.quote_discount({"p_honey": 2}, "SAVE5")
    assert cents == 500
    shop.create_discount("OLD", percent_off=50, expires_at=time.time() - 1)
    with pytest.raises(ShopError):
        shop.quote_discount({"p_tea": 1}, "OLD")            # expired

def test_discount_max_uses(shop):
    shop.create_discount("ONCE", percent_off=20, max_uses=1)
    shop.checkout(1, {"p_tea": 1}, "A", "1", "X", discount_code="ONCE")
    with pytest.raises(ShopError):
        shop.checkout(2, {"p_tea": 1}, "B", "2", "Y", discount_code="ONCE")

def test_promo_via_bot_conversation(shop):
    bot = BotAdapter(Engine(shop), admin_ids={999})
    bot.handle_text(42, "add:p_coffee"); bot.handle_text(42, "add:p_honey")
    reply = bot.handle_text(42, "/promo WELCOME10")
    assert "applied" in reply.text and "$27.00" in reply.text
    assert "not valid" in bot.handle_text(42, "/promo NOPE").text
    bot.handle_text(42, "/checkout"); bot.handle_text(42, "Sara")
    bot.handle_text(42, "+98"); reply = bot.handle_text(42, "Tehran")
    assert "$27.00" in reply.text

# multi-shop tenancy ---------------------------------------------------------
def test_tenants_are_isolated():
    repo = SQLiteRepository()
    a = Shop(repo, "shop_a", "A Store"); a.seed_demo_catalog()
    b = Shop(repo, "shop_b", "B Store")
    repo.upsert_shop(ShopTenant("shop_b", "B Store"))
    repo.upsert_product(Product("p_b_only", "B Widget", "", 500, 5, shop_id="shop_b"))
    assert [p.id for p in b.catalog()] == ["p_b_only"]
    with pytest.raises(ShopError):
        b.add_to_cart({}, "p_coffee")                       # A's product
    order = a.checkout(42, {"p_tea": 1}, "Sara", "+98", "Tehran")
    assert len(a.orders()) == 1 and b.orders() == []
    with pytest.raises(ShopError):
        b.mark_paid(order.id, "usdt")                       # A's order
    a.create_discount("AONLY", percent_off=10)
    assert repo.get_discount("AONLY", "shop_b") is None

# broadcasts -------------------------------------------------------------------
def test_broadcast_audience_and_opt_out(shop):
    shop.checkout(42, {"p_tea": 1}, "Sara", "+98", "Tehran")
    shop.repo.touch_customer(43, shop.shop_id)
    shop.repo.touch_customer(44, shop.shop_id)
    shop.repo.set_opt_in(44, False, shop.shop_id)
    campaign = shop.create_broadcast("🎉 Sale starts Friday")
    assert campaign.audience_size == 2
    assert set(shop.broadcast_audience()) == {42, 43}
    sent = shop.mark_broadcast_sent(campaign.id)
    assert sent.status == "sent" and sent.sent_at > 0
    with pytest.raises(ShopError):
        shop.create_broadcast("   ")

# abandoned carts ----------------------------------------------------------------
def test_abandoned_cart_reminder_fires_once(shop):
    now = time.time()
    shop.track_cart(42, {"p_mug": 1})
    snap = shop.repo.list_carts(shop.shop_id)[0]
    snap.updated_at = now - 7200
    shop.repo.save_cart(snap)
    msgs = shop.reminder_messages(idle_seconds=3600, now=now)
    assert len(msgs) == 1 and msgs[0][0] == 42 and "$15.00" in msgs[0][1]
    assert shop.reminder_messages(idle_seconds=3600, now=now) == []  # once only
    shop.clear_cart(42)
    assert shop.repo.list_carts(shop.shop_id) == []

def test_checkout_clears_tracked_cart(shop):
    shop.track_cart(42, {"p_tea": 1})
    shop.checkout(42, {"p_tea": 1}, "Sara", "+98", "Tehran")
    assert shop.repo.list_carts(shop.shop_id) == []

# analytics + export ---------------------------------------------------------------
def test_analytics_and_csv(shop):
    o1 = shop.checkout(42, {"p_coffee": 2}, "Sara", "+98", "Tehran",
                       discount_code="WELCOME10")
    shop.mark_paid(o1.id, "usdt")
    o2 = shop.checkout(43, {"p_coffee": 1, "p_tea": 1}, "Reza", "+98", "Shiraz")
    shop.set_status(o2.id, OrderStatus.SHIPPED)
    shop.checkout(44, {"p_mug": 1}, "Mina", "+98", "Tabriz")  # unpaid
    a = shop.analytics()
    assert a["orders"] == 3 and a["paid_orders"] == 2
    assert a["revenue_cents"] == (2400 - 240) + 2100
    assert a["top_products"][0]["name"] == "Coffee Beans 250g"
    assert a["top_products"][0]["units"] == 3
    assert a["customers"] == 3 and a["daily"]
    csv_text = shop.export_orders_csv()
    lines = csv_text.strip().splitlines()
    assert lines[0].startswith("order_id,created_at_utc,customer")
    assert len(lines) == 4 and "WELCOME10" in csv_text and "Sara" in csv_text

# admin product commands --------------------------------------------------------------
def test_admin_discount_broadcast_export(shop):
    bot = BotAdapter(Engine(shop), admin_ids={999})
    assert "SAVE15 created: 15% off" in bot.handle_text(
        999, "/admin_discount SAVE15 15% 20").text
    assert "queued for 0" in bot.handle_text(999, "/admin_broadcast Hello!").text
    shop.checkout(42, {"p_tea": 1}, "Sara", "+98", "Tehran")
    assert "Orders CSV (1 orders)" in bot.handle_text(999, "/admin_export").text
    assert "Revenue" in bot.handle_text(999, "/admin_stats").text

# dashboard ------------------------------------------------------------------------------
def test_dashboard_pages_and_seed(shop):
    seed_dashboard_demo(shop)
    page = overview_html(shop).decode()
    assert "ShopBot" in page and "Revenue" in page and "Top products" in page
    a = shop.analytics()
    assert a["paid_orders"] == 6 and a["revenue_cents"] > 0
    assert a["abandoned_carts"] == 1
    seed_dashboard_demo(shop)  # idempotent
    assert shop.analytics()["orders"] == 7

def test_dashboard_http_routes(shop):
    from http.server import HTTPServer
    import threading, urllib.request, urllib.error
    seed_dashboard_demo(shop)
    server = HTTPServer(("127.0.0.1", 0), make_handler(shop, token="s3cret"))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(base + "/")
        assert e.value.code == 401
        body = urllib.request.urlopen(base + "/?token=s3cret").read().decode()
        assert "Sales overview" in body
        data = json.loads(urllib.request.urlopen(
            base + "/api/analytics?token=s3cret").read())
        assert data["paid_orders"] == 6
        csv_body = urllib.request.urlopen(base + "/export.csv?token=s3cret").read().decode()
        assert csv_body.startswith("order_id,")
        req = urllib.request.Request(base + "/broadcast?token=s3cret",
                                     data=b"text=Weekend+sale")
        assert "queued" in urllib.request.urlopen(req).read().decode()
    finally:
        server.shutdown()
