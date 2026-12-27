"""ShopBot Pro web admin dashboard (stdlib HTTP, zero dependencies).

    python -m app.main dashboard          # http://localhost:8090
    DASHBOARD_TOKEN=secret python -m app.main dashboard   # token-gated

Routes: ``/`` overview + analytics, ``/orders``, ``/products``,
``/api/analytics`` JSON, ``/export.csv``, POST ``/broadcast`` and
POST ``/discounts``. With a token set, every route requires
``?token=...`` or an ``X-Dashboard-Token`` header. Put it behind HTTPS /
a reverse proxy in production; the token is a seatbelt, not a vault.
"""
from __future__ import annotations
import html, json, os, time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse
from .models import OrderStatus, money
from .services import Shop, ShopError

CSS = """
:root{--bg:#0f1420;--card:#171e2e;--ink:#e8edf7;--mut:#93a1b8;--acc:#2ea6ff;
--ok:#2ecc71;--warn:#f5a623;--bad:#e74c3c;--line:#26314a}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,Segoe UI,Roboto,sans-serif;
background:var(--bg);color:var(--ink)}
header{display:flex;justify-content:space-between;align-items:center;
padding:16px 28px;border-bottom:1px solid var(--line);background:#121929}
.logo{font-size:20px;font-weight:700}.logo span{color:var(--acc)}
nav a{color:var(--mut);text-decoration:none;margin-left:18px}nav a:hover{color:var(--ink)}
main{max-width:1100px;margin:0 auto;padding:28px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px}
.card h3{margin:0 0 6px;font-size:13px;text-transform:uppercase;letter-spacing:.08em;color:var(--mut)}
.big{font-size:30px;font-weight:700}.sub{color:var(--mut);font-size:13px}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:9px 10px;
border-bottom:1px solid var(--line)}th{color:var(--mut);font-size:12px;
text-transform:uppercase;letter-spacing:.06em}
.pill{display:inline-block;padding:2px 10px;border-radius:999px;font-size:12px;
background:#22304d}.paid,.shipped,.delivered{color:var(--ok)}
.pending_payment{color:var(--warn)}.cancelled{color:var(--bad)}
.bar{height:10px;background:#22304d;border-radius:6px;overflow:hidden}
.bar i{display:block;height:100%;background:var(--acc)}
input,textarea,select{background:#0d1322;border:1px solid var(--line);color:var(--ink);
border-radius:8px;padding:9px 11px;width:100%;margin:4px 0 12px}
button{background:var(--acc);border:0;color:#04121f;font-weight:700;
padding:10px 18px;border-radius:8px;cursor:pointer}
a{color:var(--acc)}h2{margin:30px 0 12px}.note{color:var(--mut);font-size:13px}
"""

def _page(shop: Shop, title: str, body: str, token: str = "") -> bytes:
    q = f"?token={html.escape(token)}" if token else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} · ShopBot Pro</title><style>{CSS}</style></head><body>
<header><div class="logo">ShopBot <span>Pro</span> · {html.escape(shop.name)}</div>
<nav><a href="/{q}">Overview</a><a href="/orders{q}">Orders</a>
<a href="/products{q}">Products</a><a href="/export.csv{q}">Export CSV</a></nav></header>
<main>{body}</main></body></html>""".encode()

def overview_html(shop: Shop, token: str = "") -> bytes:
    a = shop.analytics()
    q = f"?token={html.escape(token)}" if token else ""
    cards = "".join(
        f'<div class="card"><h3>{label}</h3><div class="big">{value}</div>'
        f'<div class="sub">{sub}</div></div>'
        for label, value, sub in [
            ("Revenue · 30d", a["revenue"], f'{a["paid_orders"]} paid orders'),
            ("Orders · 30d", a["orders"], f'avg {money(a["avg_order_cents"])}'),
            ("Customers", a["customers"], f'{a["broadcast_audience"]} broadcast audience'),
            ("Abandoned carts", a["abandoned_carts"], "due for a reminder"),
            ("Discounts given", money(a["discount_cents"]), "last 30 days"),
            ("Products", a["products"], f'{len(a["low_stock"])} low on stock'),
        ])
    top_rows = "".join(
        f'<tr><td>{html.escape(t["name"])}</td><td>{t["units"]}</td>'
        f'<td>{money(t["revenue_cents"])}</td></tr>' for t in a["top_products"]
    ) or '<tr><td colspan="3" class="note">No paid orders yet.</td></tr>'
    max_rev = max((d["revenue_cents"] for d in a["daily"]), default=0) or 1
    daily = "".join(
        f'<tr><td>{d["date"]}</td><td>{d["orders"]}</td>'
        f'<td><div class="bar"><i style="width:{d["revenue_cents"]*100//max_rev}%"></i></div></td>'
        f'<td>{money(d["revenue_cents"])}</td></tr>' for d in a["daily"][-14:]
    ) or '<tr><td colspan="4" class="note">No orders yet.</td></tr>'
    discounts = "".join(
        f'<tr><td><b>{html.escape(d.code)}</b></td><td>{d.label}</td>'
        f'<td>{d.used_count} used</td></tr>' for d in shop.repo.list_discounts(shop.shop_id)
    ) or '<tr><td colspan="3" class="note">None yet.</td></tr>'
    body = f"""
<h2>Sales overview</h2><div class="grid">{cards}</div>
<h2>Top products</h2><div class="card"><table>
<tr><th>Product</th><th>Units</th><th>Revenue</th></tr>{top_rows}</table></div>
<h2>Daily sales</h2><div class="card"><table>
<tr><th>Date (UTC)</th><th>Orders</th><th></th><th>Revenue</th></tr>{daily}</table></div>
<h2>Discount codes</h2><div class="card"><table>{discounts}</table>
<form method="post" action="/discounts{q}">
<label>New code<input name="code" placeholder="SAVE15" required></label>
<label>Percent off<input name="percent" type="number" min="1" max="100" placeholder="15"></label>
<button>Create discount</button></form></div>
<h2>Broadcast to customers</h2><div class="card">
<p class="note">Queued for {a['broadcast_audience']} opted-in customer(s);
the bot delivers it respecting Telegram rate limits.</p>
<form method="post" action="/broadcast{q}">
<textarea name="text" rows="3" placeholder="🎉 New arrivals are live — send /catalog" required></textarea>
<button>Queue broadcast</button></form></div>"""
    return _page(shop, "Overview", body, token)

def orders_html(shop: Shop, token: str = "") -> bytes:
    rows = "".join(
        f'<tr><td>{o.id}</td><td>{html.escape(o.customer_name)}</td>'
        f'<td>{sum(i.qty for i in o.items)}</td><td>{o.total}</td>'
        f'<td>{html.escape(o.discount_code or "—")}</td>'
        f'<td><span class="pill {o.status.value}">{o.status.value}</span></td>'
        f'<td>{html.escape(o.payment_method or "—")}</td></tr>'
        for o in shop.orders()[:100]
    ) or '<tr><td colspan="7" class="note">No orders yet.</td></tr>'
    body = f"""<h2>Orders</h2><div class="card"><table>
<tr><th>Order</th><th>Customer</th><th>Items</th><th>Total</th><th>Promo</th>
<th>Status</th><th>Payment</th></tr>{rows}</table></div>"""
    return _page(shop, "Orders", body, token)

def products_html(shop: Shop, token: str = "") -> bytes:
    rows = "".join(
        f'<tr><td>{html.escape(p.name)}</td><td>{html.escape(p.category)}</td>'
        f'<td>{p.price}</td><td>{p.stock}</td>'
        f'<td>{html.escape(p.description)}</td></tr>' for p in shop.catalog()
    ) or '<tr><td colspan="5" class="note">No products yet.</td></tr>'
    body = f"""<h2>Products</h2><div class="card"><table>
<tr><th>Name</th><th>Category</th><th>Price</th><th>Stock</th><th>Description</th></tr>
{rows}</table></div>
<p class="note">Manage stock from Telegram: /admin_add, /admin_stock, /admin_discount.</p>"""
    return _page(shop, "Products", body, token)

def make_handler(shop: Shop, token: str = ""):
    class Handler(BaseHTTPRequestHandler):
        def _authorized(self, query: dict) -> bool:
            if not token:
                return True
            return (query.get("token", [""])[0] == token
                    or self.headers.get("X-Dashboard-Token") == token)

        def _send(self, code: int, body: bytes, ctype: str = "text/html; charset=utf-8"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers(); self.wfile.write(body)

        def do_GET(self):
            url = urlparse(self.path); query = parse_qs(url.query)
            if not self._authorized(query):
                return self._send(401, b"Unauthorized: dashboard token required.")
            if url.path == "/":
                self._send(200, overview_html(shop, token))
            elif url.path == "/orders":
                self._send(200, orders_html(shop, token))
            elif url.path == "/products":
                self._send(200, products_html(shop, token))
            elif url.path == "/api/analytics":
                self._send(200, json.dumps(shop.analytics()).encode(), "application/json")
            elif url.path == "/export.csv":
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition",
                                 'attachment; filename="shopbot-orders.csv"')
                body = shop.export_orders_csv().encode()
                self.send_header("Content-Length", str(len(body)))
                self.end_headers(); self.wfile.write(body)
            elif url.path == "/health":
                self._send(200, b'{"status":"ok"}', "application/json")
            else:
                self._send(404, b"Not found.")

        def do_POST(self):
            url = urlparse(self.path); query = parse_qs(url.query)
            if not self._authorized(query):
                return self._send(401, b"Unauthorized: dashboard token required.")
            length = int(self.headers.get("Content-Length", 0))
            form = parse_qs(self.rfile.read(length).decode())
            try:
                if url.path == "/broadcast":
                    b = shop.create_broadcast(form.get("text", [""])[0])
                    msg = f"Broadcast {b.id} queued for {b.audience_size} customer(s)."
                elif url.path == "/discounts":
                    d = shop.create_discount(
                        form.get("code", [""])[0],
                        percent_off=int(form.get("percent", ["0"])[0] or 0))
                    msg = f"Discount {d.code} created: {d.label}."
                else:
                    return self._send(404, b"Not found.")
            except (ShopError, ValueError) as e:
                msg = f"Error: {e}"
            q = f"?token={token}" if token else ""
            self._send(200, _page(shop, "Done",
                                  f'<div class="card"><p>{html.escape(msg)}</p>'
                                  f'<p><a href="/{q}">← Back to overview</a></p></div>',
                                  token))

        def log_message(self, *a): pass
    return Handler

def run_dashboard(shop: Shop, port: int = 8090, token: str | None = None) -> None:
    token = os.getenv("DASHBOARD_TOKEN", "") if token is None else token
    print(f"ShopBot Pro dashboard: http://localhost:{port}"
          + (" (token required)" if token else " (no token set — local use only)"))
    HTTPServer(("0.0.0.0", port), make_handler(shop, token)).serve_forever()

def seed_dashboard_demo(shop: Shop) -> None:
    """Deterministic sample sales so the dashboard demo shows real charts.

    Demo data only -- clearly labelled, never presented as client results.
    """
    if shop.orders():
        return
    shop.seed_demo_catalog()
    now = time.time()
    plan = [  # (days_ago, user, cart, promo, final_status)
        (6, 101, {"p_coffee": 2}, "", OrderStatus.DELIVERED),
        (5, 102, {"p_honey": 1, "p_tea": 1}, "WELCOME10", OrderStatus.DELIVERED),
        (4, 103, {"p_mug": 2}, "", OrderStatus.SHIPPED),
        (3, 101, {"p_coffee": 1, "p_honey": 1}, "", OrderStatus.PAID),
        (2, 104, {"p_tea": 3}, "WELCOME10", OrderStatus.PAID),
        (1, 105, {"p_coffee": 1}, "", OrderStatus.PAID),
        (0, 106, {"p_honey": 2}, "", OrderStatus.PENDING_PAYMENT),
    ]
    for days, user, cart, promo, status in plan:
        o = shop.checkout(user, cart, f"Demo Customer {user}", "+98 900 000 0000",
                          "Demo address", discount_code=promo)
        o.created_at = now - days * 86400
        o.status = status
        o.payment_method = "usdt" if status != OrderStatus.PENDING_PAYMENT else ""
        shop.repo.save_order(o)
    # one abandoned cart, idle 2h, to demo reminders
    shop.track_cart(107, {"p_mug": 1, "p_tea": 1})
    snap = shop.repo.list_carts(shop.shop_id)[0]
    snap.updated_at = now - 7200
    shop.repo.save_cart(snap)
