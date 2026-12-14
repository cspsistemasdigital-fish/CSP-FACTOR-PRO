"""Cash entry (Receitas/Despesas) business rules.

Valores são informados pelo usuário e gravados exatamente como digitados.
Nenhum juro, desconto, taxa ou encargo é calculado pelo sistema.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import or_

from ..extensions import db
from ..models import AuditAction, AuditLog, CashEntry, CashEntryKind, CashEntryStatus, Client, Role
from ..utils.validators import ValidationError, clean_text, parse_choice, parse_date, parse_int, parse_money
from .audit import diff_changes, log_action


def _resolve_client(payload: dict, errors: dict) -> Client | None:
    raw = payload.get("client_id")
    if raw in (None, "", 0, "0"):
        return None
    try:
        client_id = parse_int(raw, "client_id", required=False, minimum=1)
    except ValidationError as exc:
        errors.update(exc.errors)
        return None
    if not client_id:
        return None
    client = db.session.get(Client, client_id)
    if not client or client.is_deleted:
        errors["client_id"] = "Cliente não encontrado."
        return None
    return client


def build_payload(payload: dict) -> dict:
    errors: dict[str, str] = {}
    kind = parse_choice(payload.get("kind"), CashEntryKind.ALL, "kind", required=True)
    description = clean_text(payload.get("description"), 180)
    if not description:
        errors["description"] = "Informe o nome/descrição do lançamento."

    category = clean_text(payload.get("category"), 80)
    payment_method = clean_text(payload.get("payment_method"), 40)
    notes = clean_text(payload.get("notes"), 2000)

    try:
        amount = parse_money(payload.get("amount"), "amount", required=True, allow_zero=False, label="o valor")
    except ValidationError as exc:
        errors.update(exc.errors)
        amount = Decimal("0.00")

    try:
        entry_date = parse_date(payload.get("entry_date") or date.today(), "entry_date", label="a data do lançamento")
    except ValidationError as exc:
        errors.update(exc.errors)
        entry_date = None

    due_date = None
    if payload.get("due_date") not in (None, ""):
        try:
            due_date = parse_date(payload.get("due_date"), "due_date", label="a data de vencimento")
        except ValidationError as exc:
            errors.update(exc.errors)

    status = parse_choice(
        payload.get("status") or CashEntryStatus.PAID,
        CashEntryStatus.ALL,
        "status",
        required=False,
        default=CashEntryStatus.PAID,
    )

    client = _resolve_client(payload, errors)

    if errors:
        raise ValidationError(errors)

    return {
        "kind": kind,
        "description": description,
        "category": category,
        "amount": amount,
        "entry_date": entry_date,
        "due_date": due_date,
        "payment_method": payment_method,
        "status": status or CashEntryStatus.PAID,
        "notes": notes,
        "client_id": client.id if client else None,
    }


def create_cash_entry(payload: dict, user) -> CashEntry:
    data = build_payload(payload)
    entry = CashEntry(code=f"TMP-{uuid4().hex[:10]}", created_by_id=user.id, **data)
    db.session.add(entry)
    db.session.flush()
    entry.code = f"RD-{entry.id:05d}"
    log_action(
        AuditAction.CREATE,
        "cash_entry",
        entry.id,
        f"Lançamento {entry.code} ({entry.kind_label}) registrado",
        changes={"kind": entry.kind, "amount": entry.amount, "description": entry.description},
    )
    db.session.commit()
    return entry


def update_cash_entry(entry: CashEntry, payload: dict, user) -> CashEntry:
    data = build_payload(payload)
    before = entry.to_dict()
    for field, value in data.items():
        setattr(entry, field, value)
    entry.updated_by_id = user.id
    changes = diff_changes(before, entry.to_dict())
    if changes:
        log_action(
            AuditAction.UPDATE,
            "cash_entry",
            entry.id,
            f"Lançamento {entry.code} atualizado",
            changes=changes,
        )
    db.session.commit()
    return entry


def change_cash_entry_status(entry: CashEntry, new_status: str, user) -> CashEntry:
    status = parse_choice(new_status, CashEntryStatus.ALL, "status")
    if entry.status != status:
        before = entry.status
        entry.status = status
        entry.updated_by_id = user.id
        log_action(
            AuditAction.STATUS_CHANGE,
            "cash_entry",
            entry.id,
            f"Lançamento {entry.code}: situação alterada de "
            f"{CashEntryStatus.LABELS.get(before, before)} para {CashEntryStatus.LABELS.get(status, status)}",
            changes={"status": [before, status]},
        )
        db.session.commit()
    return entry


def delete_cash_entry(entry: CashEntry, user) -> None:
    if user.role != Role.ADMIN:
        raise PermissionError("Apenas administradores podem excluir lançamentos.")
    entry.soft_delete(user.id)
    log_action(
        AuditAction.DELETE,
        "cash_entry",
        entry.id,
        f"Lançamento {entry.code} excluído logicamente",
        changes={"code": entry.code, "kind": entry.kind, "amount": entry.amount},
    )
    db.session.commit()


def cash_entry_history(entry: CashEntry) -> list[dict]:
    logs = (
        AuditLog.query.filter_by(entity="cash_entry", entity_id=entry.id)
        .order_by(AuditLog.created_at.desc())
        .limit(40)
        .all()
    )
    return [item.to_dict() for item in logs]


def _apply_filters(query, args):
    if args.get("kind") in CashEntryKind.ALL:
        query = query.filter(CashEntry.kind == args["kind"])
    if args.get("status") in CashEntryStatus.ALL:
        query = query.filter(CashEntry.status == args["status"])
    if args.get("client_id"):
        try:
            query = query.filter(CashEntry.client_id == int(args["client_id"]))
        except (TypeError, ValueError):
            pass

    for arg, operator in (("date_from", "ge"), ("date_to", "le")):
        if args.get(arg):
            try:
                value = date.fromisoformat(args[arg])
            except ValueError:
                continue
            col = CashEntry.entry_date
            query = query.filter(col >= value if operator == "ge" else col <= value)

    search = (args.get("search") or "").strip()
    if search:
        like = f"%{search}%"
        query = query.outerjoin(Client, CashEntry.client_id == Client.id).filter(
            or_(
                CashEntry.code.ilike(like),
                CashEntry.description.ilike(like),
                CashEntry.category.ilike(like),
                CashEntry.notes.ilike(like),
                Client.name.ilike(like),
                Client.code.ilike(like),
            )
        )

    category = (args.get("category") or "").strip()
    if category:
        query = query.filter(CashEntry.category.ilike(f"%{category}%"))

    payment_method = (args.get("payment_method") or "").strip()
    if payment_method:
        query = query.filter(CashEntry.payment_method.ilike(f"%{payment_method}%"))

    sorts = {
        "entry_date": CashEntry.entry_date,
        "created_at": CashEntry.created_at,
        "amount": CashEntry.amount,
        "description": CashEntry.description,
        "kind": CashEntry.kind,
        "status": CashEntry.status,
        "code": CashEntry.code,
    }
    column = sorts.get(args.get("sort") or "entry_date", CashEntry.entry_date)
    if (args.get("order") or "desc").lower() == "asc":
        return query.order_by(column.asc(), CashEntry.id.asc())
    return query.order_by(column.desc(), CashEntry.id.desc())


def list_totals(query) -> dict:
    items = query.order_by(None).all()
    income = sum((Decimal(i.amount or 0) for i in items if i.kind == CashEntryKind.INCOME), Decimal("0.00"))
    expense = sum((Decimal(i.amount or 0) for i in items if i.kind == CashEntryKind.EXPENSE), Decimal("0.00"))
    pending = sum((Decimal(i.amount or 0) for i in items if i.status == CashEntryStatus.PENDING), Decimal("0.00"))
    return {
        "count": len(items),
        "income_amount": round(float(income), 2),
        "expense_amount": round(float(expense), 2),
        "balance_amount": round(float(income - expense), 2),
        "pending_amount": round(float(pending), 2),
    }
