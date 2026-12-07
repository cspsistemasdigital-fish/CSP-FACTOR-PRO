"""Minimal provisional entries created from the mobile quick-entry form."""
from __future__ import annotations

from ..extensions import db
from .base import SoftDeleteMixin, TimestampMixin, iso, money


class QuickEntryKind:
    CHEQUE = "CHEQUE"
    BOLETO = "BOLETO"
    LOAN = "EMPRESTIMO"
    KINDS = (CHEQUE, BOLETO, LOAN)


class QuickEntry(TimestampMixin, SoftDeleteMixin, db.Model):
    __tablename__ = "quick_entries"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), nullable=False, unique=True, index=True)
    kind = db.Column(db.String(12), nullable=False, index=True)
    client_id = db.Column(db.Integer, db.ForeignKey("clients.id"), nullable=True, index=True)
    client_name = db.Column(db.String(180), nullable=False, index=True)
    amount = db.Column(db.Numeric(15, 2), nullable=False)
    # Value delivered to the client: net for cheques/boletos, received for loans.
    received_amount = db.Column(db.Numeric(15, 2), nullable=True)
    entry_date = db.Column(db.Date, nullable=False, index=True)
    completed = db.Column(db.Boolean, nullable=False, default=False, index=True)
    completed_entity_id = db.Column(db.Integer, nullable=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "code": self.code,
            "kind": self.kind,
            "client_id": self.client_id,
            "client_name": self.client_name,
            "amount": money(self.amount),
            "received_amount": money(self.received_amount),
            "entry_date": iso(self.entry_date),
            "completed": bool(self.completed),
            "completed_entity_id": self.completed_entity_id,
            "created_at": iso(self.created_at),
            "created_by": self.created_by.name if self.created_by else None,
        }
