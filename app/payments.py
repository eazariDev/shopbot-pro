"""Payment abstraction.

Providers implement ``create_invoice`` / ``verify``. The crypto provider here
is a deterministic mock (no keys, no chain calls) shaped like a real USDT
invoice flow: address + amount + invoice id, then tx-hash verification.
Swap ``verify`` for a Tron/EVM explorer or processor (NOWPayments, CryptoBot)
call in production -- the bot/FSM code does not change.
"""
from __future__ import annotations
import hashlib, time
from dataclasses import dataclass, field
from typing import Protocol
from .models import Order, new_id

@dataclass
class Invoice:
    id: str
    order_id: str
    amount_cents: int
    currency: str            # "USDT" | "USD"
    address: str = ""        # crypto deposit address (mock)
    network: str = ""        # e.g. "TRC20"
    instructions: str = ""
    status: str = "pending"  # pending | paid | expired
    expires_at: float = field(default_factory=lambda: time.time() + 1800)
    @property
    def amount(self) -> str: return f"{self.amount_cents/100:.2f}"

class PaymentProvider(Protocol):
    name: str
    def create_invoice(self, order: Order) -> Invoice: ...
    def verify(self, invoice: Invoice, proof: str) -> bool: ...

class CryptoInvoiceMock:
    """USDT invoice mock. Deterministic pseudo-address per invoice."""
    name = "usdt"
    def __init__(self, wallet: str = "TMockWalletAddressForDemoOnly000000", network: str = "TRC20"):
        self.wallet, self.network = wallet, network
        self._invoices: dict[str, Invoice] = {}
    def create_invoice(self, order: Order) -> Invoice:
        inv = Invoice(new_id("inv"), order.id, order.total_cents, "USDT",
                      address=self.wallet, network=self.network)
        self._invoices[inv.id] = inv
        return inv
    def get(self, invoice_id: str) -> Invoice | None:
        return self._invoices.get(invoice_id)
    def verify(self, invoice: Invoice, proof: str) -> bool:
        # Mock rule: a plausible tx hash. Production: query explorer for a
        # confirmed transfer of >= amount to invoice.address after creation.
        if time.time() > invoice.expires_at:
            invoice.status = "expired"; return False
        ok = len(proof.strip()) >= 16 and all(c in "0123456789abcdefABCDEF" for c in proof.strip())
        if ok: invoice.status = "paid"
        return ok

class ManualPayment:
    """Bank transfer / cash: admin confirms receipt out of band."""
    name = "manual"
    def create_invoice(self, order: Order) -> Invoice:
        return Invoice(new_id("inv"), order.id, order.total_cents, "USD",
                       instructions="Transfer and send the receipt to the admin.")
    def verify(self, invoice: Invoice, proof: str) -> bool:
        # Only an admin marking the order paid settles manual payments.
        return proof.strip().lower() == "admin-confirmed"
