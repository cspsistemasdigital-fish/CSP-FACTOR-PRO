"""Receitas/Despesas: CRUD e relatório (filtros, exportações e compartilhamento)."""
from __future__ import annotations

from io import BytesIO

from flask import Blueprint, current_app, g, jsonify, request, send_file

from ..extensions import db
from ..models import AuditAction, CashEntry, CashEntryKind, CashEntryStatus, Role
from ..services.cash_entries import (
    _apply_filters,
    cash_entry_history,
    change_cash_entry_status,
    create_cash_entry,
    delete_cash_entry,
    list_totals,
    update_cash_entry,
)
from ..services.cash_entries_report import (
    audit_export,
    build_email,
    build_report,
    build_whatsapp,
    export_filename,
    filters_as_dict,
    parse_filters,
    render_pdf,
    render_xlsx,
)
from ..services.email import mail_is_configured, send_text_email
from ..services.audit import log_action
from ..api.settings import get_company_settings
from ..utils.responses import error, json_body, paginated, pagination_args
from ..utils.security import auth_required
from ..utils.validators import ValidationError, clean_text, parse_email

bp = Blueprint("cash_entries", __name__, url_prefix="/api/cash-entries")


def _get_or_none(entry_id: int) -> CashEntry | None:
    entry = db.session.get(CashEntry, entry_id)
    if not entry or entry.is_deleted:
        return None
    return entry


def _report_filters():
    try:
        return parse_filters(request.args), None
    except ValidationError as exc:
        return None, (jsonify({"message": exc.message, "errors": exc.errors}), 422)


@bp.get("")
@auth_required()
def list_entries():
    page, per_page = pagination_args()
    query = CashEntry.query.filter(CashEntry.is_deleted.is_(False))
    query = _apply_filters(query, request.args)
    total = query.count()
    totals = list_totals(query)
    items = query.offset((page - 1) * per_page).limit(per_page).all()
    return paginated([item.to_dict() for item in items], page, per_page, total, totals)


@bp.get("/options")
@auth_required()
def options():
    return jsonify({
        "items": [
            {"value": value, "label": CashEntryKind.LABELS[value]} for value in CashEntryKind.ALL
        ],
        "statuses": [
            {"value": value, "label": CashEntryStatus.LABELS[value]} for value in CashEntryStatus.ALL
        ],
    })


@bp.get("/report/summary")
@auth_required()
def report_summary():
    filters, failure = _report_filters()
    if failure:
        return failure
    return jsonify(build_report(filters))


@bp.get("/report/whatsapp")
@auth_required()
def report_whatsapp():
    filters, failure = _report_filters()
    if failure:
        return failure
    return jsonify({"item": build_whatsapp(filters)})


@bp.post("/report/email")
@auth_required()
def report_email():
    payload = json_body()
    try:
        to_email = parse_email(payload.get("to"), "to", required=True)
    except ValidationError as exc:
        return jsonify({"message": exc.message, "errors": exc.errors}), 422
    filters, failure = _report_filters()
    if failure:
        return failure
    prepared = build_email(filters)
    message = clean_text(payload.get("message"), 8000) or prepared["body"]
    email_sent = False
    if mail_is_configured():
        try:
            email_sent = send_text_email(to_email, prepared["subject"], message)
        except Exception:
            current_app.logger.exception("Falha ao enviar relatório de receitas/despesas por e-mail")
    log_action(
        AuditAction.EXPORT,
        "cash_entry_report_email",
        None,
        f"Relatório de receitas/despesas enviado por e-mail para {to_email}",
        changes={"to": to_email, "sent": email_sent, "filters": filters_as_dict(filters)},
        commit=True,
    )
    return jsonify({
        "message": (
            "Relatório enviado por e-mail."
            if email_sent
            else "E-mail não configurado ou não enviado. O texto está disponível para conferência."
        ),
        "email_sent": email_sent,
        "subject": prepared["subject"],
        "preview": message,
    })


@bp.get("/report/export/pdf")
@auth_required()
def report_pdf():
    filters, failure = _report_filters()
    if failure:
        return failure
    try:
        company = get_company_settings()
        payload = render_pdf(build_report(filters), company, g.current_user)
        audit_export(g.current_user, "pdf", filters)
        return send_file(
            BytesIO(payload),
            mimetype="application/pdf",
            as_attachment=True,
            download_name=export_filename("pdf", company),
            max_age=0,
        )
    except Exception:
        current_app.logger.exception("Falha ao gerar PDF de receitas/despesas")
        return error("Não foi possível gerar o PDF do relatório.", 500)


@bp.get("/report/export/xlsx")
@auth_required()
def report_xlsx():
    filters, failure = _report_filters()
    if failure:
        return failure
    try:
        company = get_company_settings()
        payload = render_xlsx(build_report(filters), company)
        audit_export(g.current_user, "xlsx", filters)
        return send_file(
            BytesIO(payload),
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name=export_filename("xlsx", company),
            max_age=0,
        )
    except Exception:
        current_app.logger.exception("Falha ao gerar planilha de receitas/despesas")
        return error("Não foi possível gerar a planilha do relatório.", 500)


@bp.get("/<int:entry_id>")
@auth_required()
def get_entry(entry_id: int):
    entry = _get_or_none(entry_id)
    if not entry:
        return error("Lançamento não encontrado.", 404)
    return jsonify({"item": entry.to_dict(), "history": cash_entry_history(entry)})


@bp.post("")
@auth_required(Role.ADMIN, Role.OPERATOR)
def new_entry():
    entry = create_cash_entry(json_body(), g.current_user)
    return (
        jsonify({
            "item": entry.to_dict(),
            "message": "Lançamento registrado com sucesso.",
        }),
        201,
    )


@bp.put("/<int:entry_id>")
@auth_required(Role.ADMIN, Role.OPERATOR)
def edit_entry(entry_id: int):
    entry = _get_or_none(entry_id)
    if not entry:
        return error("Lançamento não encontrado.", 404)
    entry = update_cash_entry(entry, json_body(), g.current_user)
    return jsonify({"item": entry.to_dict(), "message": "Lançamento atualizado com sucesso."})


@bp.patch("/<int:entry_id>/status")
@auth_required(Role.ADMIN, Role.OPERATOR)
def set_status(entry_id: int):
    entry = _get_or_none(entry_id)
    if not entry:
        return error("Lançamento não encontrado.", 404)
    status = (json_body().get("status") or "").strip().upper()
    if status not in CashEntryStatus.ALL:
        return error("Situação inválida.", 422)
    entry = change_cash_entry_status(entry, status, g.current_user)
    return jsonify({"item": entry.to_dict(), "message": "Situação atualizada com sucesso."})


@bp.delete("/<int:entry_id>")
@auth_required(Role.ADMIN)
def remove_entry(entry_id: int):
    entry = _get_or_none(entry_id)
    if not entry:
        return error("Lançamento não encontrado.", 404)
    delete_cash_entry(entry, g.current_user)
    return jsonify({"message": "Lançamento excluído com sucesso."})
