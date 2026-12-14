"""Cash entry (Receita/Despesa) model.

Regra soberana: valores são INFORMADOS pelo usuário e gravados exatamente como
digitados. O sistema não calcula juros, descontos, taxas ou encargos.
"""
from __future__ import annotations

from ..extensions import db
from .base import SoftDeleteMixin, TimestampMixin, iso, money


class CashEntryKind:
    INCOME = "RECEITA"
    EXPENSE = "DESPESA"

    ALL = (INCOME, EXPENSE)
    LABELS = {INCOME: "Receita", EXPENSE: "Despesa"}


class CashEntryStatus:
    PENDING = "PENDENTE"
    PAID = "PAGO"
    CANCELLED = "CANCELADO"

    ALL = (PENDING, PAID, CANCELLED)
    LABELS = {PENDING: "Pendente", PAID: "Pago", CANCELLED: "Cancelado"}


class CashEntry(TimestampMixin, SoftDeleteMixin, db.Model):
    __tablename__ = "cash_entries"
    __table_args__ = (
        db.Index("ix_cash_entries_kind_date", "kind", "entry_date"),
        db.Index("ix_cash_entries_status_date", "status", "entry_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), nullable=False, unique=True, index=True)
    kind = db.Column(db.String(10), nullable=False, index=True)
    description = db.Column(db.String(180), nullable=False, index=True)
    category = db.Column(db.String(80), nullable=True, index=True)
    amount = db.Column(db.Numeric(15, 2), nullable=False)
    entry_date = db.Column(db.Date, nullable=False, index=True)
    due_date = db.Column(db.Date, nullable=True)
    payment_method = db.Column(db.String(40), nullable=True)
    status = db.Column(db.String(12), nullable=False, default=CashEntryStatus.PAID, index=True)
    notes = db.Column(db.Text, nullable=True)

    client_id = db.Column(db.Integer, db.ForeignKey("clients.id"), nullable=True, index=True)
    client = db.relationship("Client", backref=db.backref("cash_entries", lazy="dynamic"))

    @property
    def kind_label(self) -> str:
        return CashEntryKind.LABELS.get(self.kind, self.kind)

    @property
    def status_label(self) -> str:
        return CashEntryStatus.LABELS.get(self.status, self.status)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "kind": self.kind,
            "kind_label": self.kind_label,
            "description": self.description,
            "category": self.category,
            "amount": money(self.amount),
            "entry_date": iso(self.entry_date),
            "due_date": iso(self.due_date),
            "payment_method": self.payment_method,
            "status": self.status,
            "status_label": self.status_label,
            "notes": self.notes,
            "client_id": self.client_id,
            "client": (
                {
                    "id": self.client.id,
                    "code": self.client.code,
                    "name": self.client.name,
                }
                if self.client
                else None
            ),
            "created_at": iso(self.created_at),
            "updated_at": iso(self.updated_at),
            "created_by": self.created_by.name if self.created_by else None,
            "updated_by": self.updated_by.name if self.updated_by else None,
        }

    def __repr__(self) -> str:  # pragma: no cover
        return f"<CashEntry {self.code} {self.kind} {self.amount}>"
