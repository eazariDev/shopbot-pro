"""Entrypoints: polling (default) or webhook (stdlib HTTP server).

  BOT_TOKEN=... python -m app.main polling
  BOT_TOKEN=... WEBHOOK_URL=https://host/hook python -m app.main webhook
Without BOT_TOKEN, runs the offline demo instead of crashing.
"""
from __future__ import annotations
import json, os, sys, urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from .bot import BotAdapter
from .fsm import Engine
from .repository import SQLiteRepository
from .services import Shop

def make_adapter() -> BotAdapter:
    repo = SQLiteRepository(os.getenv("DATABASE_PATH", "shop.db"))
    shop = Shop(repo)
    if not shop.catalog():
        shop.seed_demo_catalog()
    admins = {int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip()}
    return BotAdapter(Engine(shop, os.getenv("SHOP_NAME", "Demo Shop")), admins)

def _api(token: str, method: str, payload: dict) -> dict:
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=35) as r:
        return json.loads(r.read())

def run_polling(token: str, adapter: BotAdapter) -> None:
    offset = 0
    print("Polling… Ctrl-C to stop")
    while True:
        updates = _api(token, "getUpdates", {"offset": offset, "timeout": 30})["result"]
        for u in updates:
            offset = u["update_id"] + 1
            payload = adapter.handle_update(u)
            if payload:
                _api(token, payload.pop("method"), payload)

def run_webhook(token: str, adapter: BotAdapter, port: int = 8080) -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            payload = adapter.handle_update(json.loads(body or b"{}"))
            data = json.dumps(payload or {}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers(); self.wfile.write(data)
        def log_message(self, *a): pass
    if os.getenv("WEBHOOK_URL"):
        _api(token, "setWebhook", {"url": os.getenv("WEBHOOK_URL")})
    print(f"Webhook listening on :{port}")
    HTTPServer(("0.0.0.0", port), Handler).serve_forever()

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "polling"
    if mode == "dashboard":
        from .dashboard import run_dashboard, seed_dashboard_demo
        adapter = make_adapter()
        if os.getenv("SEED_DEMO") == "1":
            seed_dashboard_demo(adapter.engine.shop)
        run_dashboard(adapter.engine.shop,
                      int(os.getenv("DASHBOARD_PORT", "8090")))
        sys.exit(0)
    token = os.getenv("BOT_TOKEN", "")
    if not token:
        print("BOT_TOKEN not set -> running offline demo (demo.py)\n")
        import demo; demo.main(); sys.exit(0)
    adapter = make_adapter()
    (run_webhook if mode == "webhook" else run_polling)(token, adapter)
