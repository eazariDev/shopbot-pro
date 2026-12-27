"""Pure conversation FSM -- the testable core.

``Engine.handle(session, text) -> Reply`` contains every conversation rule.
Telegram handlers (polling or webhook) are thin adapters that translate
updates into ``text`` and render ``Reply`` (text + inline keyboard rows).
No token or network needed to test the full shopping flow.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from .i18n import t
from .models import OrderStatus
from .payments import CryptoInvoiceMock, ManualPayment
from .services import Shop, ShopError

class State(str, Enum):
    IDLE = "idle"; BROWSING = "browsing"; CART = "cart"
    NAME = "checkout_name"; PHONE = "checkout_phone"; ADDRESS = "checkout_address"
    PAYMENT = "payment"; DONE = "done"

@dataclass
class Session:
    user_id: int
    state: State = State.IDLE
    lang: str = "en"
    cart: dict[str, int] = field(default_factory=dict)
    name: str = ""; phone: str = ""; address: str = ""
    order_id: str = ""; invoice_id: str = ""; promo_code: str = ""

@dataclass
class Reply:
    text: str
    keyboard: list[list[tuple[str, str]]] = field(default_factory=list)  # (label, callback)

class Engine:
    def __init__(self, shop: Shop, shop_name: str = "Demo Shop",
                 crypto: CryptoInvoiceMock | None = None):
        self.shop, self.shop_name = shop, shop_name
        self.crypto = crypto or CryptoInvoiceMock()
        self.manual = ManualPayment()

    # -- helpers -------------------------------------------------------
    def _catalog_reply(self, s: Session) -> Reply:
        lines, kb = [t(s.lang, "catalog") + ":"], []
        for p in self.shop.catalog():
            lines.append(f"• {p.name} — {p.price} (stock {p.stock})\n  {p.description}")
            kb.append([(f"➕ {p.name} {p.price}", f"add:{p.id}")])
        kb.append([(t(s.lang, "cart"), "/cart")])
        return Reply("\n".join(lines), kb)

    def _cart_reply(self, s: Session) -> Reply:
        items = self.shop.cart_items(s.cart)
        if not items: return Reply(t(s.lang, "empty_cart"), [[(t(s.lang, "catalog"), "/catalog")]])
        lines = [t(s.lang, "cart") + ":"]
        for p, i in items:
            lines.append(f"• {p.name} x{i.qty} — ${i.total_cents/100:.2f}")
        subtotal = self.shop.cart_total_cents(s.cart)
        if s.promo_code:
            try:
                d, cents = self.shop.quote_discount(s.cart, s.promo_code)
                lines.append(t(s.lang, "discount_line", code=d.code,
                               amount=f"${cents/100:.2f}"))
                subtotal -= cents
            except ShopError:
                s.promo_code = ""
        lines.append(t(s.lang, "total", total=f"${subtotal/100:.2f}"))
        return Reply("\n".join(lines),
                     [[(t(s.lang, "checkout"), "/checkout")], [(t(s.lang, "catalog"), "/catalog")]])

    # -- main transition function --------------------------------------
    def handle(self, s: Session, text: str) -> Reply:
        text = (text or "").strip()
        low = text.lower()

        if low in ("/cancel", "cancel"):
            s.state, s.cart, s.promo_code = State.IDLE, {}, ""
            self.shop.clear_cart(s.user_id)
            return Reply(t(s.lang, "cancelled"))
        if low.startswith("lang:"):
            s.lang = "fa" if low == "lang:fa" else "en"
            return Reply(t(s.lang, "language_set"))
        if low in ("/start", "start", "/help"):
            s.state = State.BROWSING
            return Reply(t(s.lang, "welcome", shop=self.shop_name),
                         [[(t(s.lang, "catalog"), "/catalog")],
                          [("English", "lang:en"), ("فارسی", "lang:fa")]])
        if low in ("/catalog", "catalog"):
            s.state = State.BROWSING
            return self._catalog_reply(s)
        if low.startswith("add:"):
            pid = text[4:].strip()
            try:
                s.cart = self.shop.add_to_cart(s.cart, pid)
            except ShopError:
                p = self.shop.repo.get_product(pid)
                return Reply(t(s.lang, "out_of_stock", name=p.name if p else pid))
            p = self.shop.repo.get_product(pid)
            self.shop.track_cart(s.user_id, s.cart)
            r = self._cart_reply(s)
            r.text = t(s.lang, "added", name=p.name, qty=s.cart[pid]) + "\n" + r.text
            s.state = State.CART
            return r
        if low in ("/cart", "cart"):
            s.state = State.CART
            return self._cart_reply(s)
        if low in ("/checkout", "checkout"):
            if not s.cart: return Reply(t(s.lang, "empty_cart"))
            s.state = State.NAME
            return Reply(t(s.lang, "ask_name"))
        if low.startswith("/promo") or low.startswith("promo:"):
            code = text.split(":", 1)[-1].split()[-1] if text.split() else ""
            if not s.cart:
                return Reply(t(s.lang, "empty_cart"))
            try:
                d, cents = self.shop.quote_discount(s.cart, code)
            except ShopError:
                return Reply(t(s.lang, "promo_invalid"))
            s.promo_code = d.code
            r = self._cart_reply(s)
            r.text = t(s.lang, "promo_applied", code=d.code,
                       amount=f"${cents/100:.2f}") + "\n" + r.text
            return r
        if low.startswith("pay:") and s.state == State.PAYMENT:
            return self._pay(s, low[4:])
        if low.startswith("paid "):
            return self._confirm_paid(s, text)

        # free-text answers inside checkout states
        if s.state == State.NAME and text:
            s.name, s.state = text, State.PHONE
            return Reply(t(s.lang, "ask_phone"))
        if s.state == State.PHONE and text:
            s.phone, s.state = text, State.ADDRESS
            return Reply(t(s.lang, "ask_address"))
        if s.state == State.ADDRESS and text:
            s.address = text
            try:
                order = self.shop.checkout(s.user_id, s.cart, s.name, s.phone, s.address,
                                       discount_code=s.promo_code)
            except ShopError:
                return Reply(t(s.lang, "empty_cart"))
            s.order_id, s.cart, s.promo_code, s.state = order.id, {}, "", State.PAYMENT
            return Reply(
                t(s.lang, "order_created", order_id=order.id, total=order.total)
                + "\n" + t(s.lang, "choose_payment"),
                [[("USDT (crypto)", "pay:usdt")], [("Manual transfer", "pay:manual")]])
        return Reply(t(s.lang, "unknown"))

    def _pay(self, s: Session, method: str) -> Reply:
        order = self.shop.repo.get_order(s.order_id)
        if not order: return Reply(t(s.lang, "unknown"))
        if method == "usdt":
            inv = self.crypto.create_invoice(order)
            s.invoice_id = inv.id
            return Reply(t(s.lang, "pay_usdt", amount=inv.amount,
                           address=inv.address, invoice_id=inv.id))
        inv = self.manual.create_invoice(order)
        s.invoice_id = inv.id
        return Reply(t(s.lang, "pay_manual", total=order.total, order_id=order.id))

    def _confirm_paid(self, s: Session, text: str) -> Reply:
        parts = text.split()
        if len(parts) < 3: return Reply(t(s.lang, "unknown"))
        invoice_id, proof = parts[1], parts[2]
        inv = self.crypto.get(invoice_id)
        if inv and self.crypto.verify(inv, proof):
            self.shop.mark_paid(inv.order_id, "usdt")
            s.state = State.DONE
            return Reply(t(s.lang, "paid_ok", order_id=inv.order_id))
        return Reply(t(s.lang, "unknown"))
