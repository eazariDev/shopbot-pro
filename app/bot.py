"""Telegram adapter: translates updates <-> core Engine.

Works with plain dict updates (webhook JSON) so it is fully testable
without a token. If ``python-telegram-bot`` is installed, ``build_ptb_app``
wires the same Engine into PTB handlers; aiogram users can do the same in
~20 lines because all logic lives in ``app.fsm``.
"""
from __future__ import annotations
from .admin import handle_admin
from .fsm import Engine, Session, Reply

class BotAdapter:
    def __init__(self, engine: Engine, admin_ids: set[int] | None = None):
        self.engine, self.admin_ids = engine, admin_ids or set()
        self.sessions: dict[int, Session] = {}

    def session(self, user_id: int) -> Session:
        return self.sessions.setdefault(user_id, Session(user_id))

    def handle_text(self, user_id: int, text: str) -> Reply:
        admin_reply = handle_admin(self.engine.shop, user_id, self.admin_ids, text.strip())
        if admin_reply is not None:
            return Reply(admin_reply)
        return self.engine.handle(self.session(user_id), text)

    def handle_update(self, update: dict) -> dict | None:
        """Telegram webhook update dict -> sendMessage payload dict."""
        msg = update.get("message") or {}
        cb = update.get("callback_query") or {}
        if cb:
            user_id = cb["from"]["id"]; chat_id = cb["message"]["chat"]["id"]
            text = cb.get("data", "")
        elif msg:
            user_id = msg["from"]["id"]; chat_id = msg["chat"]["id"]
            text = msg.get("text", "")
        else:
            return None
        reply = self.handle_text(user_id, text)
        payload = {"method": "sendMessage", "chat_id": chat_id, "text": reply.text}
        if reply.keyboard:
            payload["reply_markup"] = {"inline_keyboard": [
                [{"text": label, "callback_data": data} for label, data in row]
                for row in reply.keyboard]}
        return payload

def build_ptb_app(token: str, adapter: BotAdapter):
    """Optional python-telegram-bot wiring (pip install python-telegram-bot)."""
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
    from telegram.ext import (Application, CallbackQueryHandler,
                              CommandHandler, ContextTypes, MessageHandler, filters)
    async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        text = update.message.text or ""
        reply = adapter.handle_text(update.effective_user.id, text)
        kb = InlineKeyboardMarkup([[InlineKeyboardButton(l, callback_data=d)
                                     for l, d in row] for row in reply.keyboard]) or None
        await update.message.reply_text(reply.text, reply_markup=kb)
    async def on_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        q = update.callback_query; await q.answer()
        reply = adapter.handle_text(q.from_user.id, q.data)
        kb = InlineKeyboardMarkup([[InlineKeyboardButton(l, callback_data=d)
                                     for l, d in row] for row in reply.keyboard]) or None
        await q.message.reply_text(reply.text, reply_markup=kb)
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler(["start", "catalog", "cart", "checkout", "cancel"], on_text))
    app.add_handler(CallbackQueryHandler(on_cb))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    return app
