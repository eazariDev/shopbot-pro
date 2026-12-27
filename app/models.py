"""ShopBot Pro domain models. Money is integer cents to avoid float errors.

Multi-shop tenancy: every sellable record carries ``shop_id``. One deployment
can serve many seller storefronts, and repository queries are scoped by it,
so tenants never see each other's catalog, orders, or customers.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
import time, uuid

DEFAULT_SHOP_ID = "shop_demo"

def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"

def money(cents: int) -> str:
    return f"${cents / 100:.2f}"

@dataclass
class ShopTenant:
    """One seller storefront on the platform."""
    id: str
    name: str
    owner_user_id: int = 0
    currency: str = "USD"
    lang: str = "en"
    active: bool = True
    created_at: float = field(default_factory=time.time)

@dataclass
class Product:
    id: str
    name: str
    description: str
    price_cents: int
    stock: int = 0
    category: str = "general"
    active: bool = True
    shop_id: str = DEFAULT_SHOP_ID
    @property
    def price(self) -> str: return money(self.price_cents)

@dataclass
class CartItem:
    product_id: str
    qty: int
    unit_price_cents: int
    @property
    def total_cents(self) -> int: return self.qty * self.unit_price_cents

class OrderStatus(str, Enum):
    PENDING_PAYMENT = "pending_payment"
    PAID = "paid"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"

REVENUE_STATUSES = (OrderStatus.PAID, OrderStatus.SHIPPED, OrderStatus.DELIVERED)

@dataclass
class Order:
    id: str
    user_id: int
    items: list[CartItem]
    customer_name: str = ""
    phone: str = ""
    address: str = ""
    status: OrderStatus = OrderStatus.PENDING_PAYMENT
    payment_method: str = ""
    created_at: float = field(default_factory=time.time)
    shop_id: str = DEFAULT_SHOP_ID
    discount_code: str = ""
    discount_cents: int = 0
    @property
    def subtotal_cents(self) -> int: return sum(i.total_cents for i in self.items)
    @property
    def total_cents(self) -> int:
        return max(0, self.subtotal_cents - self.discount_cents)
    @property
    def total(self) -> str: return money(self.total_cents)

@dataclass
class DiscountCode:
    """Percentage or fixed-amount promo code, scoped to one shop."""
    code: str
    shop_id: str = DEFAULT_SHOP_ID
    percent_off: int = 0
    amount_off_cents: int = 0
    min_subtotal_cents: int = 0
    max_uses: int = 0               # 0 = unlimited
    used_count: int = 0
    expires_at: float = 0.0         # 0 = never
    active: bool = True

    def discount_for(self, subtotal_cents: int, now: float | None = None) -> int:
        now = time.time() if now is None else now
        if not self.active or subtotal_cents < self.min_subtotal_cents:
            return 0
        if self.expires_at and now > self.expires_at:
            return 0
        if self.max_uses and self.used_count >= self.max_uses:
            return 0
        if self.percent_off:
            return min(subtotal_cents, subtotal_cents * self.percent_off // 100)
        return min(subtotal_cents, self.amount_off_cents)

    @property
    def label(self) -> str:
        return f"{self.percent_off}% off" if self.percent_off else f"{money(self.amount_off_cents)} off"

@dataclass
class Customer:
    """Telegram user who interacted with a shop (broadcast audience)."""
    user_id: int
    shop_id: str = DEFAULT_SHOP_ID
    name: str = ""
    lang: str = "en"
    opted_in: bool = True
    first_seen: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)

@dataclass
class BroadcastCampaign:
    id: str
    shop_id: str
    text: str
    audience_size: int = 0
    status: str = "queued"          # queued | sent
    created_at: float = field(default_factory=time.time)
    sent_at: float = 0.0

@dataclass
class CartSnapshot:
    """Persisted cart, used for abandoned-cart reminders."""
    user_id: int
    shop_id: str
    items: dict[str, int]
    updated_at: float = field(default_factory=time.time)
    reminded_at: float = 0.0
    @property
    def item_count(self) -> int: return sum(self.items.values())
