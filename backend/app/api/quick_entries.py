"""Create and manage incomplete entries started from the mobile workflow."""
from __future__ import annotations

from uuid import uuid4

from flask import Blueprint, g, jsonify

from ..extensions import db
from ..models import AuditAction, Boleto, Cheque, Client, Loan, QuickEntry, QuickEntryKind, Role
from ..services.audit import log_action
from ..utils.responses import error, json_body
from ..utils.security import auth_required
from ..utils.validators import ValidationError, clean_text, parse_date, parse_money

bp = Blueprint("quick_entries", __name__, url_prefix="/api/quick-entries")


def _entry_or_none(entry_id: int) -> QuickEntry | None:
    entry = db.session.get(QuickEntry, entry_id)
    return entry if entry and not entry.is_deleted and not entry.completed else None


@bp.get("")
@auth_required()
def list_quick_entries():
    entries = (
        QuickEntry.query.filter_by(is_deleted=False, completed=False)
        .order_by(QuickEntry.created_at.desc(), QuickEntry.id.desc())
        .all()
    )
    return jsonify({"items": [item.to_dict() for item in entries]})


@bp.post("")
@auth_required(Role.ADMIN, Role.OPERATOR)
def create_quick_entry():
    payload = json_body()
    kind = payload.get("kind")
    if kind not in QuickEntryKind.KINDS:
        raise ValidationError({"kind": "Escolha Cheque, Boleto ou Empréstimo."})
    client_name = clean_text(payload.get("client_name"), 180)
    errors = {}
    if not client_name:
        errors["client_name"] = "Informe o nome do cliente."
    client_id = payload.get("client_id")
    if client_id not in (None, ""):
        try:
            client_id = int(client_id)
        except (TypeError, ValueError):
            errors["client_id"] = "Cliente inválido."
            client_id = None
        if client_id is not None:
            client = Client.query.filter_by(id=client_id, is_deleted=False).first()
            if not client:
                errors["client_id"] = "O cliente selecionado não está disponível."
            else:
                client_name = client.name
    else:
        client_id = None
    try:
        amount = parse_money(payload.get("amount"), "amount", required=True, allow_zero=False, label="o valor")
    except ValidationError as exc:
        errors.update(exc.errors)
        amount = None
    received_field = "received_amount" if kind == QuickEntryKind.LOAN else "net_amount"
    try:
        received_amount = parse_money(
            payload.get(received_field),
            received_field,
            required=True,
            allow_zero=True,
            label=("o valor recebido pelo cliente" if kind == QuickEntryKind.LOAN else "o valor líquido pago ao cliente"),
        )
    except ValidationError as exc:
        errors.update(exc.errors)
        received_amount = None
    try:
        entry_date = parse_date(payload.get("entry_date"), "entry_date", label="a data")
    except ValidationError as exc:
        errors.update(exc.errors)
        entry_date = None
    if errors:
        raise ValidationError(errors)

    item = QuickEntry(
        code=f"TMP-{uuid4().hex[:12]}",
        kind=kind,
        client_id=client_id,
        client_name=client_name,
        amount=amount,
        received_amount=received_amount,
        entry_date=entry_date,
        created_by_id=g.current_user.id,
        updated_by_id=g.current_user.id,
    )
    db.session.add(item)
    db.session.flush()
    item.code = f"QCK-{item.id:06d}"
    log_action(AuditAction.CREATE, "quick_entry", item.id, f"Rascunho {kind.lower()} criado", user=g.current_user)
    db.session.commit()
    return jsonify({"item": item.to_dict(), "message": "Lançamento provisório salvo."}), 201


@bp.patch("/<int:entry_id>/complete")
@auth_required(Role.ADMIN, Role.OPERATOR)
def complete_quick_entry(entry_id: int):
    item = _entry_or_none(entry_id)
    if not item:
        return error("Lançamento provisório não encontrado.", 404)
    payload = json_body()
    entity_id = payload.get("entity_id")
    try:
        entity_id = int(entity_id)
    except (TypeError, ValueError):
        raise ValidationError({"entity_id": "Registro final inválido."})
    target_model = {QuickEntryKind.CHEQUE: Cheque, QuickEntryKind.BOLETO: Boleto, QuickEntryKind.LOAN: Loan}[item.kind]
    target = db.session.get(target_model, entity_id)
    if not target or target.is_deleted:
        raise ValidationError({"entity_id": "O cadastro final correspondente não foi encontrado."})
    item.completed = True
    item.completed_entity_id = entity_id
    item.updated_by_id = g.current_user.id
    log_action(AuditAction.UPDATE, "quick_entry", item.id, "Rascunho finalizado no cadastro completo", changes={"completed_entity_id": entity_id}, user=g.current_user)
    db.session.commit()
    return jsonify({"item": item.to_dict(), "message": "Rascunho marcado como concluído."})


@bp.delete("/<int:entry_id>")
@auth_required(Role.ADMIN, Role.OPERATOR)
def remove_quick_entry(entry_id: int):
    item = _entry_or_none(entry_id)
    if not item:
        return error("Lançamento provisório não encontrado.", 404)
    item.soft_delete(g.current_user.id)
    log_action(AuditAction.DELETE, "quick_entry", item.id, "Rascunho provisório removido", user=g.current_user)
    db.session.commit()
    return jsonify({"message": "Lançamento provisório removido."})
