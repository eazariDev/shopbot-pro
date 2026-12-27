"""Seller admin commands (pure functions; authorization by caller ids)."""
from __future__ import annotations
from .models import Product, OrderStatus, money, new_id
from .services import Shop, ShopError

def is_admin(user_id: int, admin_ids: set[int]) -> bool:
    return user_id in admin_ids

HELP = ("Admin: /admin_add Name | price | stock | desc · /admin_orders · "
        "/admin_status <id> <status> · /admin_paid <id> · /admin_stock <id> <n> · "
        "/admin_stats · /admin_discount CODE 10% [min_total] · "
        "/admin_discount CODE 5.00 [min_total] · /admin_broadcast <message> · "
        "/admin_reminders · /admin_export")

def handle_admin(shop: Shop, user_id: int, admin_ids: set[int], text: str) -> str | None:
    """Return a reply string, or None if `text` is not an admin command."""
    if not text.startswith("/admin"):
        return None
    if not is_admin(user_id, admin_ids):
        return "Admins only."
    parts = text.split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1] if len(parts) > 1 else ""
    try:
        if cmd == "/admin_add":
            name, price, stock, *rest = [x.strip() for x in arg.split("|")]
            p = Product(new_id("p"), name, rest[0] if rest else "",
                        round(float(price) * 100), int(stock), shop_id=shop.shop_id)
            shop.repo.upsert_product(p)
            return f"Added {p.name} ({p.id}) at {p.price}, stock {p.stock}."
        if cmd == "/admin_orders":
            orders = shop.orders()[:20]
            if not orders: return "No orders yet."
            return "\n".join(f"{o.id} user={o.user_id} {o.total} {o.status.value}"
                             for o in orders)
        if cmd == "/admin_status":
            oid, status = arg.split()
            o = shop.set_status(oid, OrderStatus(status))
            return f"Order {o.id} -> {o.status.value}"
        if cmd == "/admin_paid":
            o = shop.mark_paid(arg.strip(), "manual")
            return f"Order {o.id} marked paid."
        if cmd == "/admin_stock":
            pid, stock = arg.split()
            p = shop.repo.get_product(pid)
            if not p or p.shop_id != shop.shop_id: return "Product not found."
            p.stock = int(stock); shop.repo.upsert_product(p)
            return f"{p.name} stock = {p.stock}"
        if cmd == "/admin_stats":
            a = shop.analytics()
            top = ", ".join(f"{t['name']} x{t['units']}" for t in a["top_products"]) or "-"
            return (f"Products: {a['products']}\nOrders (30d): {a['orders']}\n"
                    f"Paid orders: {a['paid_orders']}\nRevenue: {a['revenue']}\n"
                    f"Avg order: {money(a['avg_order_cents'])}\n"
                    f"Customers: {a['customers']} (broadcast audience "
                    f"{a['broadcast_audience']})\nTop products: {top}")
        if cmd == "/admin_discount":
            # /admin_discount WELCOME10 10% [min_total] | /admin_discount SAVE5 5.00 [min]
            bits = arg.split()
            code, value = bits[0], bits[1]
            min_cents = round(float(bits[2]) * 100) if len(bits) > 2 else 0
            if value.endswith("%"):
                d = shop.create_discount(code, percent_off=int(value[:-1]),
                                         min_subtotal_cents=min_cents)
            else:
                d = shop.create_discount(code, amount_off_cents=round(float(value) * 100),
                                         min_subtotal_cents=min_cents)
            return f"Discount {d.code} created: {d.label}."
        if cmd == "/admin_broadcast":
            b = shop.create_broadcast(arg)
            return (f"Broadcast {b.id} queued for {b.audience_size} opted-in "
                    f"customer(s). Delivery runs from the bot/dashboard.")
        if cmd == "/admin_reminders":
            msgs = shop.reminder_messages()
            if not msgs: return "No abandoned carts due for a reminder."
            return "\n".join(f"-> user {uid}: {text}" for uid, text in msgs)
        if cmd == "/admin_export":
            csv_text = shop.export_orders_csv()
            lines = csv_text.strip().splitlines()
            return (f"Orders CSV ({len(lines) - 1} orders). Full export: "
                    f"dashboard /export.csv\n" + "\n".join(lines[:6]))
    except (ValueError, IndexError, ShopError) as e:
        return f"Error: {e}. {HELP}"
    return HELP
