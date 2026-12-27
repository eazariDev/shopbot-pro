import pytest
from app.repository import SQLiteRepository
from app.services import Shop, ShopError
from app.models import OrderStatus

@pytest.fixture()
def shop():
    s = Shop(SQLiteRepository()); s.seed_demo_catalog(); return s

def test_catalog_seeded(shop):
    assert len(shop.catalog()) == 4
    assert shop.catalog("grocery") and all(p.category == "grocery" for p in shop.catalog("grocery"))

def test_add_to_cart_and_total(shop):
    cart = shop.add_to_cart({}, "p_coffee", 2)
    cart = shop.add_to_cart(cart, "p_tea")
    assert shop.cart_total_cents(cart) == 2 * 1200 + 900

def test_add_beyond_stock_rejected(shop):
    with pytest.raises(ShopError):
        shop.add_to_cart({}, "p_mug", 99)

def test_checkout_decrements_stock_and_persists(shop):
    order = shop.checkout(42, {"p_coffee": 2}, "Sara", "+98", "Tehran")
    assert order.total_cents == 2400 and order.status == OrderStatus.PENDING_PAYMENT
    assert shop.repo.get_product("p_coffee").stock == 38
    assert shop.repo.get_order(order.id).customer_name == "Sara"

def test_empty_checkout_rejected(shop):
    with pytest.raises(ShopError):
        shop.checkout(42, {}, "Sara", "+98", "Tehran")

def test_mark_paid(shop):
    order = shop.checkout(42, {"p_tea": 1}, "Sara", "+98", "Tehran")
    paid = shop.mark_paid(order.id, "usdt")
    assert paid.status == OrderStatus.PAID and paid.payment_method == "usdt"
