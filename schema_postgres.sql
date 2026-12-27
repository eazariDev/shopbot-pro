-- ShopBot Pro Postgres schema (same tables/columns as SQLite repository).
CREATE TABLE IF NOT EXISTS shops(
  id TEXT PRIMARY KEY, name TEXT, owner_user_id BIGINT, currency TEXT,
  lang TEXT, active BOOLEAN DEFAULT TRUE, created_at DOUBLE PRECISION);
CREATE TABLE IF NOT EXISTS products(
  id TEXT PRIMARY KEY, name TEXT, description TEXT, price_cents INTEGER,
  stock INTEGER, category TEXT, active BOOLEAN DEFAULT TRUE,
  shop_id TEXT DEFAULT 'shop_demo');
CREATE TABLE IF NOT EXISTS orders(
  id TEXT PRIMARY KEY, user_id BIGINT, items_json JSONB, customer_name TEXT,
  phone TEXT, address TEXT, status TEXT, payment_method TEXT,
  created_at DOUBLE PRECISION, shop_id TEXT DEFAULT 'shop_demo',
  discount_code TEXT DEFAULT '', discount_cents INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS discounts(
  code TEXT, shop_id TEXT, percent_off INTEGER, amount_off_cents INTEGER,
  min_subtotal_cents INTEGER, max_uses INTEGER, used_count INTEGER,
  expires_at DOUBLE PRECISION, active BOOLEAN DEFAULT TRUE,
  PRIMARY KEY(shop_id, code));
CREATE TABLE IF NOT EXISTS customers(
  user_id BIGINT, shop_id TEXT, name TEXT, lang TEXT,
  opted_in BOOLEAN DEFAULT TRUE, first_seen DOUBLE PRECISION,
  last_seen DOUBLE PRECISION, PRIMARY KEY(shop_id, user_id));
CREATE TABLE IF NOT EXISTS broadcasts(
  id TEXT PRIMARY KEY, shop_id TEXT, text TEXT, audience_size INTEGER,
  status TEXT, created_at DOUBLE PRECISION, sent_at DOUBLE PRECISION);
CREATE TABLE IF NOT EXISTS carts(
  user_id BIGINT, shop_id TEXT, items_json JSONB, updated_at DOUBLE PRECISION,
  reminded_at DOUBLE PRECISION, PRIMARY KEY(shop_id, user_id));
CREATE INDEX IF NOT EXISTS idx_orders_shop ON orders(shop_id, created_at);
CREATE INDEX IF NOT EXISTS idx_products_shop ON products(shop_id, active);
