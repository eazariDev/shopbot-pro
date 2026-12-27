"""Repository layer (SQLite; Postgres-ready, see schema_postgres.sql).

All tenant data is scoped by ``shop_id``. Schema upgrades are additive:
opening a v1 database adds the new tables/columns in place, so existing
deployments keep their catalog and orders.
"""
from __future__ import annotations
import json, sqlite3, threading, time
from .models import (DEFAULT_SHOP_ID, BroadcastCampaign, CartItem, CartSnapshot,
                     Customer, DiscountCode, Order, OrderStatus, Product,
                     ShopTenant)

SCHEMA = """
CREATE TABLE IF NOT EXISTS shops(
  id TEXT PRIMARY KEY, name TEXT, owner_user_id INTEGER, currency TEXT,
  lang TEXT, active INTEGER, created_at REAL);
CREATE TABLE IF NOT EXISTS products(
  id TEXT PRIMARY KEY, name TEXT, description TEXT, price_cents INTEGER,
  stock INTEGER, category TEXT, active INTEGER,
  shop_id TEXT DEFAULT 'shop_demo');
CREATE TABLE IF NOT EXISTS orders(
  id TEXT PRIMARY KEY, user_id INTEGER, items_json TEXT, customer_name TEXT,
  phone TEXT, address TEXT, status TEXT, payment_method TEXT, created_at REAL,
  shop_id TEXT DEFAULT 'shop_demo', discount_code TEXT DEFAULT '',
  discount_cents INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS discounts(
  code TEXT, shop_id TEXT, percent_off INTEGER, amount_off_cents INTEGER,
  min_subtotal_cents INTEGER, max_uses INTEGER, used_count INTEGER,
  expires_at REAL, active INTEGER, PRIMARY KEY(shop_id, code));
CREATE TABLE IF NOT EXISTS customers(
  user_id INTEGER, shop_id TEXT, name TEXT, lang TEXT, opted_in INTEGER,
  first_seen REAL, last_seen REAL, PRIMARY KEY(shop_id, user_id));
CREATE TABLE IF NOT EXISTS broadcasts(
  id TEXT PRIMARY KEY, shop_id TEXT, text TEXT, audience_size INTEGER,
  status TEXT, created_at REAL, sent_at REAL);
CREATE TABLE IF NOT EXISTS carts(
  user_id INTEGER, shop_id TEXT, items_json TEXT, updated_at REAL,
  reminded_at REAL, PRIMARY KEY(shop_id, user_id));
"""
# Columns added after v1; applied to pre-existing databases on open.
_MIGRATIONS = {
    "products": {"shop_id": "TEXT DEFAULT 'shop_demo'"},
    "orders": {"shop_id": "TEXT DEFAULT 'shop_demo'",
               "discount_code": "TEXT DEFAULT ''",
               "discount_cents": "INTEGER DEFAULT 0"},
}

class SQLiteRepository:
    def __init__(self, path: str = ":memory:"):
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._conn.executescript(SCHEMA)
            for table, cols in _MIGRATIONS.items():
                existing = {r[1] for r in self._conn.execute(f"PRAGMA table_info({table})")}
                for col, decl in cols.items():
                    if col not in existing:
                        self._conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_orders_shop ON orders(shop_id, created_at)")
            self._conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_products_shop ON products(shop_id, active)")
            self._conn.commit()

    # shops ------------------------------------------------------------
    def upsert_shop(self, s: ShopTenant) -> ShopTenant:
        with self._lock:
            self._conn.execute(
                "INSERT INTO shops VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                "name=excluded.name,owner_user_id=excluded.owner_user_id,"
                "currency=excluded.currency,lang=excluded.lang,active=excluded.active",
                (s.id, s.name, s.owner_user_id, s.currency, s.lang, int(s.active), s.created_at))
            self._conn.commit()
        return s

    def get_shop(self, shop_id: str) -> ShopTenant | None:
        r = self._conn.execute("SELECT * FROM shops WHERE id=?", (shop_id,)).fetchone()
        return ShopTenant(r["id"], r["name"], r["owner_user_id"], r["currency"],
                          r["lang"], bool(r["active"]), r["created_at"]) if r else None

    def list_shops(self) -> list[ShopTenant]:
        return [ShopTenant(r["id"], r["name"], r["owner_user_id"], r["currency"],
                           r["lang"], bool(r["active"]), r["created_at"])
                for r in self._conn.execute("SELECT * FROM shops ORDER BY name")]

    # products ---------------------------------------------------------
    def upsert_product(self, p: Product) -> Product:
        with self._lock:
            self._conn.execute(
                "INSERT INTO products(id,name,description,price_cents,stock,category,active,shop_id) "
                "VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,"
                "description=excluded.description,price_cents=excluded.price_cents,"
                "stock=excluded.stock,category=excluded.category,active=excluded.active,"
                "shop_id=excluded.shop_id",
                (p.id, p.name, p.description, p.price_cents, p.stock, p.category,
                 int(p.active), p.shop_id))
            self._conn.commit()
        return p

    def get_product(self, pid: str) -> Product | None:
        row = self._conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
        return self._to_product(row) if row else None

    def list_products(self, category: str | None = None,
                      shop_id: str = DEFAULT_SHOP_ID) -> list[Product]:
        q = "SELECT * FROM products WHERE active=1 AND shop_id=?"
        args: list = [shop_id]
        if category:
            q += " AND category=?"; args.append(category)
        rows = self._conn.execute(q + " ORDER BY name", args)
        return [self._to_product(r) for r in rows]

    def decrement_stock(self, pid: str, qty: int) -> bool:
        with self._lock:
            cur = self._conn.execute(
                "UPDATE products SET stock=stock-? WHERE id=? AND stock>=?", (qty, pid, qty))
            self._conn.commit()
            return cur.rowcount == 1

    @staticmethod
    def _to_product(r) -> Product:
        return Product(r["id"], r["name"], r["description"], r["price_cents"],
                       r["stock"], r["category"], bool(r["active"]),
                       r["shop_id"] or DEFAULT_SHOP_ID)

    # orders -----------------------------------------------------------
    def save_order(self, o: Order) -> Order:
        items = json.dumps([vars(i) for i in o.items])
        with self._lock:
            self._conn.execute(
                "INSERT INTO orders(id,user_id,items_json,customer_name,phone,address,"
                "status,payment_method,created_at,shop_id,discount_code,discount_cents) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                "status=excluded.status,payment_method=excluded.payment_method",
                (o.id, o.user_id, items, o.customer_name, o.phone, o.address,
                 o.status.value, o.payment_method, o.created_at, o.shop_id,
                 o.discount_code, o.discount_cents))
            self._conn.commit()
        return o

    def get_order(self, oid: str) -> Order | None:
        row = self._conn.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
        return self._to_order(row) if row else None

    def list_orders(self, user_id: int | None = None,
                    shop_id: str | None = None) -> list[Order]:
        q, args = "SELECT * FROM orders WHERE 1=1", []
        if user_id is not None:
            q += " AND user_id=?"; args.append(user_id)
        if shop_id is not None:
            q += " AND shop_id=?"; args.append(shop_id)
        rows = self._conn.execute(q + " ORDER BY created_at DESC", args)
        return [self._to_order(r) for r in rows]

    @staticmethod
    def _to_order(r) -> Order:
        items = [CartItem(**d) for d in json.loads(r["items_json"])]
        return Order(r["id"], r["user_id"], items, r["customer_name"], r["phone"],
                     r["address"], OrderStatus(r["status"]), r["payment_method"],
                     r["created_at"], r["shop_id"] or DEFAULT_SHOP_ID,
                     r["discount_code"] or "", r["discount_cents"] or 0)

    # discounts ----------------------------------------------------------
    def upsert_discount(self, d: DiscountCode) -> DiscountCode:
        d.code = d.code.strip().upper()
        with self._lock:
            self._conn.execute(
                "INSERT INTO discounts VALUES(?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT(shop_id,code) DO UPDATE SET percent_off=excluded.percent_off,"
                "amount_off_cents=excluded.amount_off_cents,"
                "min_subtotal_cents=excluded.min_subtotal_cents,max_uses=excluded.max_uses,"
                "expires_at=excluded.expires_at,active=excluded.active",
                (d.code, d.shop_id, d.percent_off, d.amount_off_cents,
                 d.min_subtotal_cents, d.max_uses, d.used_count, d.expires_at,
                 int(d.active)))
            self._conn.commit()
        return d

    def get_discount(self, code: str, shop_id: str = DEFAULT_SHOP_ID) -> DiscountCode | None:
        r = self._conn.execute("SELECT * FROM discounts WHERE shop_id=? AND code=?",
                               (shop_id, code.strip().upper())).fetchone()
        return self._to_discount(r) if r else None

    def list_discounts(self, shop_id: str = DEFAULT_SHOP_ID) -> list[DiscountCode]:
        return [self._to_discount(r) for r in self._conn.execute(
            "SELECT * FROM discounts WHERE shop_id=? ORDER BY code", (shop_id,))]

    def consume_discount(self, code: str, shop_id: str = DEFAULT_SHOP_ID) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE discounts SET used_count=used_count+1 WHERE shop_id=? AND code=?",
                (shop_id, code.strip().upper()))
            self._conn.commit()

    @staticmethod
    def _to_discount(r) -> DiscountCode:
        return DiscountCode(r["code"], r["shop_id"], r["percent_off"],
                            r["amount_off_cents"], r["min_subtotal_cents"],
                            r["max_uses"], r["used_count"], r["expires_at"],
                            bool(r["active"]))

    # customers / broadcasts ---------------------------------------------
    def touch_customer(self, user_id: int, shop_id: str = DEFAULT_SHOP_ID,
                       name: str = "", lang: str = "en") -> Customer:
        now = time.time()
        with self._lock:
            self._conn.execute(
                "INSERT INTO customers VALUES(?,?,?,?,?,?,?) "
                "ON CONFLICT(shop_id,user_id) DO UPDATE SET last_seen=excluded.last_seen,"
                "name=CASE WHEN excluded.name='' THEN customers.name ELSE excluded.name END",
                (user_id, shop_id, name, lang, 1, now, now))
            self._conn.commit()
        return self.get_customer(user_id, shop_id)

    def get_customer(self, user_id: int, shop_id: str = DEFAULT_SHOP_ID) -> Customer | None:
        r = self._conn.execute("SELECT * FROM customers WHERE shop_id=? AND user_id=?",
                               (shop_id, user_id)).fetchone()
        return self._to_customer(r) if r else None

    def list_customers(self, shop_id: str = DEFAULT_SHOP_ID,
                       opted_in_only: bool = False) -> list[Customer]:
        q = "SELECT * FROM customers WHERE shop_id=?"
        if opted_in_only:
            q += " AND opted_in=1"
        return [self._to_customer(r) for r in
                self._conn.execute(q + " ORDER BY last_seen DESC", (shop_id,))]

    def set_opt_in(self, user_id: int, opted_in: bool,
                   shop_id: str = DEFAULT_SHOP_ID) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE customers SET opted_in=? WHERE shop_id=? AND user_id=?",
                (int(opted_in), shop_id, user_id))
            self._conn.commit()

    @staticmethod
    def _to_customer(r) -> Customer:
        return Customer(r["user_id"], r["shop_id"], r["name"], r["lang"],
                        bool(r["opted_in"]), r["first_seen"], r["last_seen"])

    def save_broadcast(self, b: BroadcastCampaign) -> BroadcastCampaign:
        with self._lock:
            self._conn.execute(
                "INSERT INTO broadcasts VALUES(?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
                "audience_size=excluded.audience_size,status=excluded.status,"
                "sent_at=excluded.sent_at",
                (b.id, b.shop_id, b.text, b.audience_size, b.status,
                 b.created_at, b.sent_at))
            self._conn.commit()
        return b

    def list_broadcasts(self, shop_id: str = DEFAULT_SHOP_ID) -> list[BroadcastCampaign]:
        return [BroadcastCampaign(r["id"], r["shop_id"], r["text"], r["audience_size"],
                                  r["status"], r["created_at"], r["sent_at"])
                for r in self._conn.execute(
                    "SELECT * FROM broadcasts WHERE shop_id=? ORDER BY created_at DESC",
                    (shop_id,))]

    # abandoned carts ------------------------------------------------------
    def save_cart(self, snap: CartSnapshot) -> CartSnapshot:
        with self._lock:
            if snap.items:
                self._conn.execute(
                    "INSERT INTO carts VALUES(?,?,?,?,?) ON CONFLICT(shop_id,user_id) "
                    "DO UPDATE SET items_json=excluded.items_json,"
                    "updated_at=excluded.updated_at",
                    (snap.user_id, snap.shop_id, json.dumps(snap.items),
                     snap.updated_at, snap.reminded_at))
            else:
                self._conn.execute("DELETE FROM carts WHERE shop_id=? AND user_id=?",
                                   (snap.shop_id, snap.user_id))
            self._conn.commit()
        return snap

    def list_carts(self, shop_id: str = DEFAULT_SHOP_ID) -> list[CartSnapshot]:
        return [CartSnapshot(r["user_id"], r["shop_id"], json.loads(r["items_json"]),
                             r["updated_at"], r["reminded_at"])
                for r in self._conn.execute(
                    "SELECT * FROM carts WHERE shop_id=? ORDER BY updated_at", (shop_id,))]

    def mark_cart_reminded(self, user_id: int, shop_id: str = DEFAULT_SHOP_ID,
                           when: float | None = None) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE carts SET reminded_at=? WHERE shop_id=? AND user_id=?",
                (when or time.time(), shop_id, user_id))
            self._conn.commit()
