"""ShopBot Pro services: catalog, cart, checkout, discounts, broadcasts,
abandoned-cart reminders, analytics, and CSV export. Pure logic, no
Telegram types -- the bot and the web dashboard are both thin front ends.
"""
from __future__ import annotations
import csv, io, time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from .models import (DEFAULT_SHOP_ID, REVENUE_STATUSES, BroadcastCampaign,
                     CartItem, CartSnapshot, DiscountCode, Order, OrderStatus,
                     Product, ShopTenant, money, new_id)
from .repository import SQLiteRepository

class ShopError(Exception): pass

class Shop:
    """One tenant storefront. ``Shop(repo)`` = the default demo shop."""
    def __init__(self, repo: SQLiteRepository, shop_id: str = DEFAULT_SHOP_ID,
                 name: str = "Demo Shop"):
        self.repo, self.shop_id, self.name = repo, shop_id, name

    # catalog ----------------------------------------------------------
    def seed_demo_catalog(self) -> None:
        self.repo.upsert_shop(ShopTenant(self.shop_id, self.name))
        for p in [
            Product("p_coffee", "Coffee Beans 250g", "Single-origin, medium roast", 1200, 40, "grocery", True, self.shop_id),
            Product("p_tea", "Persian Tea 500g", "Black tea, loose leaf", 900, 25, "grocery", True, self.shop_id),
            Product("p_honey", "Wild Honey 350g", "Raw, unfiltered", 1800, 12, "grocery", True, self.shop_id),
            Product("p_mug", "Ceramic Mug", "Handmade, 300ml", 1500, 8, "home", True, self.shop_id),
        ]:
            self.repo.upsert_product(p)
        self.repo.upsert_discount(DiscountCode("WELCOME10", self.shop_id, percent_off=10))

    def catalog(self, category: str | None = None) -> list[Product]:
        return self.repo.list_products(category, self.shop_id)

    def _own_product(self, product_id: str) -> Product:
        p = self.repo.get_product(product_id)
        if not p or not p.active or p.shop_id != self.shop_id:
            raise ShopError("product_not_found")
        return p

    # cart ---------------------------------------------------------------
    def add_to_cart(self, cart: dict[str, int], product_id: str, qty: int = 1) -> dict[str, int]:
        p = self._own_product(product_id)
        if qty < 1: raise ShopError("bad_qty")
        if cart.get(product_id, 0) + qty > p.stock: raise ShopError("out_of_stock")
        cart = dict(cart); cart[product_id] = cart.get(product_id, 0) + qty
        return cart

    def cart_items(self, cart: dict[str, int]) -> list[tuple[Product, CartItem]]:
        out = []
        for pid, qty in cart.items():
            p = self.repo.get_product(pid)
            if p and p.shop_id == self.shop_id:
                out.append((p, CartItem(pid, qty, p.price_cents)))
        return out

    def cart_total_cents(self, cart: dict[str, int]) -> int:
        return sum(i.total_cents for _, i in self.cart_items(cart))

    def track_cart(self, user_id: int, cart: dict[str, int]) -> None:
        """Persist cart activity for abandoned-cart reminders."""
        self.repo.touch_customer(user_id, self.shop_id)
        self.repo.save_cart(CartSnapshot(user_id, self.shop_id, dict(cart)))

    def clear_cart(self, user_id: int) -> None:
        self.repo.save_cart(CartSnapshot(user_id, self.shop_id, {}))

    # discounts ------------------------------------------------------------
    def create_discount(self, code: str, percent_off: int = 0,
                        amount_off_cents: int = 0, min_subtotal_cents: int = 0,
                        max_uses: int = 0, expires_at: float = 0.0) -> DiscountCode:
        if bool(percent_off) == bool(amount_off_cents):
            raise ShopError("discount_needs_percent_xor_amount")
        if not 0 <= percent_off <= 100:
            raise ShopError("bad_percent")
        return self.repo.upsert_discount(DiscountCode(
            code, self.shop_id, percent_off, amount_off_cents,
            min_subtotal_cents, max_uses, 0, expires_at))

    def quote_discount(self, cart: dict[str, int], code: str) -> tuple[DiscountCode, int]:
        """Validate a code against a cart. Returns (code, discount_cents)."""
        d = self.repo.get_discount(code, self.shop_id)
        if not d:
            raise ShopError("discount_not_found")
        cents = d.discount_for(self.cart_total_cents(cart))
        if cents <= 0:
            raise ShopError("discount_not_applicable")
        return d, cents

    # checkout / orders ------------------------------------------------------
    def checkout(self, user_id: int, cart: dict[str, int], name: str,
                 phone: str, address: str, discount_code: str = "") -> Order:
        if not cart: raise ShopError("empty_cart")
        discount_cents, applied = 0, ""
        if discount_code:
            d, discount_cents = self.quote_discount(cart, discount_code)
            applied = d.code
        items = []
        for pid, qty in cart.items():
            p = self._own_product(pid)
            if not self.repo.decrement_stock(pid, qty): raise ShopError("out_of_stock")
            items.append(CartItem(pid, qty, p.price_cents))
        order = Order(new_id("ord"), user_id, items, name, phone, address,
                      shop_id=self.shop_id, discount_code=applied,
                      discount_cents=discount_cents)
        saved = self.repo.save_order(order)
        if applied:
            self.repo.consume_discount(applied, self.shop_id)
        self.repo.touch_customer(user_id, self.shop_id, name=name)
        self.clear_cart(user_id)
        return saved

    def orders(self) -> list[Order]:
        return self.repo.list_orders(shop_id=self.shop_id)

    def mark_paid(self, order_id: str, method: str) -> Order:
        order = self._own_order(order_id)
        order.status, order.payment_method = OrderStatus.PAID, method
        return self.repo.save_order(order)

    def set_status(self, order_id: str, status: OrderStatus) -> Order:
        order = self._own_order(order_id)
        order.status = status
        return self.repo.save_order(order)

    def _own_order(self, order_id: str) -> Order:
        order = self.repo.get_order(order_id)
        if not order or order.shop_id != self.shop_id:
            raise ShopError("order_not_found")
        return order

    def export_orders_csv(self) -> str:
        """Orders as CSV (spreadsheet/accounting friendly)."""
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["order_id", "created_at_utc", "customer", "phone", "address",
                    "items", "subtotal", "discount_code", "discount", "total",
                    "status", "payment_method"])
        names = {p.id: p.name for p in self.repo.list_products(shop_id=self.shop_id)}
        for o in reversed(self.orders()):
            items = "; ".join(f"{names.get(i.product_id, i.product_id)} x{i.qty}"
                              for i in o.items)
            w.writerow([o.id,
                        datetime.fromtimestamp(o.created_at, timezone.utc).isoformat(),
                        o.customer_name, o.phone, o.address, items,
                        f"{o.subtotal_cents/100:.2f}", o.discount_code,
                        f"{o.discount_cents/100:.2f}", f"{o.total_cents/100:.2f}",
                        o.status.value, o.payment_method])
        return buf.getvalue()

    # broadcasts -------------------------------------------------------------
    def create_broadcast(self, text: str) -> BroadcastCampaign:
        """Queue an announcement for opted-in customers.

        Delivery is the caller's job (bot adapter sends one message per
        customer, respecting Telegram rate limits); the campaign records
        the intended audience so sellers can audit what was sent.
        """
        if not text.strip():
            raise ShopError("empty_broadcast")
        audience = self.repo.list_customers(self.shop_id, opted_in_only=True)
        return self.repo.save_broadcast(BroadcastCampaign(
            new_id("bc"), self.shop_id, text.strip(), len(audience)))

    def broadcast_audience(self) -> list[int]:
        return [c.user_id for c in
                self.repo.list_customers(self.shop_id, opted_in_only=True)]

    def mark_broadcast_sent(self, campaign_id: str) -> BroadcastCampaign:
        for b in self.repo.list_broadcasts(self.shop_id):
            if b.id == campaign_id:
                b.status, b.sent_at = "sent", time.time()
                return self.repo.save_broadcast(b)
        raise ShopError("broadcast_not_found")

    # abandoned carts ----------------------------------------------------------
    def abandoned_carts(self, idle_seconds: float = 3600,
                        now: float | None = None) -> list[CartSnapshot]:
        """Carts idle past the threshold and not yet reminded since update."""
        now = time.time() if now is None else now
        return [c for c in self.repo.list_carts(self.shop_id)
                if c.items and now - c.updated_at >= idle_seconds
                and c.reminded_at < c.updated_at]

    def reminder_messages(self, idle_seconds: float = 3600,
                          now: float | None = None) -> list[tuple[int, str]]:
        """(user_id, text) reminders; marks carts reminded so each fires once."""
        out = []
        for c in self.abandoned_carts(idle_seconds, now):
            total = money(self.cart_total_cents(c.items))
            out.append((c.user_id,
                        f"🛒 You left {c.item_count} item(s) ({total}) in your "
                        f"{self.name} cart. Send /cart to finish checkout — "
                        f"code WELCOME10 takes 10% off."))
            self.repo.mark_cart_reminded(c.user_id, self.shop_id, now)
        return out

    # analytics ------------------------------------------------------------------
    def analytics(self, days: int = 30, now: float | None = None) -> dict:
        """Revenue / orders / top products / daily series for the dashboard."""
        now = time.time() if now is None else now
        since = now - days * 86400
        orders = [o for o in self.orders() if o.created_at >= since]
        revenue_orders = [o for o in orders if o.status in REVENUE_STATUSES]
        revenue = sum(o.total_cents for o in revenue_orders)
        by_status = Counter(o.status.value for o in orders)
        units: Counter = Counter()
        product_revenue: Counter = Counter()
        for o in revenue_orders:
            for i in o.items:
                units[i.product_id] += i.qty
                product_revenue[i.product_id] += i.total_cents
        names = {p.id: p.name for p in self.repo.list_products(shop_id=self.shop_id)}
        top = [{"product_id": pid, "name": names.get(pid, pid), "units": n,
                "revenue_cents": product_revenue[pid]}
               for pid, n in units.most_common(5)]
        daily: dict[str, dict] = defaultdict(lambda: {"orders": 0, "revenue_cents": 0})
        for o in orders:
            day = datetime.fromtimestamp(o.created_at, timezone.utc).strftime("%Y-%m-%d")
            daily[day]["orders"] += 1
            if o.status in REVENUE_STATUSES:
                daily[day]["revenue_cents"] += o.total_cents
        customers = self.repo.list_customers(self.shop_id)
        return {
            "shop_id": self.shop_id, "days": days,
            "revenue_cents": revenue, "revenue": money(revenue),
            "orders": len(orders), "paid_orders": len(revenue_orders),
            "avg_order_cents": revenue // len(revenue_orders) if revenue_orders else 0,
            "discount_cents": sum(o.discount_cents for o in orders),
            "orders_by_status": dict(by_status),
            "top_products": top,
            "daily": [{"date": d, **daily[d]} for d in sorted(daily)],
            "customers": len(customers),
            "broadcast_audience": sum(1 for c in customers if c.opted_in),
            "abandoned_carts": len(self.abandoned_carts(now=now)),
            "products": len(self.catalog()),
            "low_stock": [{"id": p.id, "name": p.name, "stock": p.stock}
                          for p in self.catalog() if p.stock <= 5],
        }
