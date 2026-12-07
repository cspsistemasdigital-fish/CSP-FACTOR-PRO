"""Company settings, application branding and their public read-only view."""
from __future__ import annotations

import json
import hmac
import mimetypes
import zipfile
from datetime import datetime
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from xml.sax.saxutils import escape as xml_escape

from flask import Blueprint, Response, current_app, g, jsonify, request, send_file

from ..extensions import db
from ..models import AuditAction, Setting, User
from ..services.audit import log_action
from ..services.backup import (
    BACKUP_DEFAULTS,
    build_backup_export,
    create_backup,
    delete_backup,
    get_backup_config,
    list_backups,
    restore_backup,
    run_backup_from_vercel_cron,
)
from ..services.settings import get_brand as get_legacy_brand
from ..utils.files import delete_attachment, save_attachment
from ..utils.responses import error, json_body
from ..utils.security import auth_required
from ..utils.validators import (
    ValidationError,
    clean_text,
    parse_email,
    parse_phone,
    parse_state,
    validate_document,
)
from ..models import Role

bp = Blueprint("settings", __name__, url_prefix="/api/settings")

# A single image is reused as the app icon (favicon, menu) and as the company
# logo in PDF/XLSX exports, receipts and duplicatas — user decision (Etapa 7).
IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

COMPANY_KEYS = (
    "company_name",
    "company_document",
    "company_phone",
    "company_email",
    "company_address",
    "company_city",
    "company_state",
    "company_signature",
    "app_name",
    "brand_logo_path",
    "brand_logo_name",
)

DEFAULTS = {
    "company_name": "FACTOR PRO",
    "company_document": "",
    "company_phone": "",
    "company_email": "",
    "company_address": "",
    "company_city": "",
    "company_state": "",
    "company_signature": "Atenciosamente,\nFACTOR PRO - Gestão Financeira Inteligente",
    "app_name": "FACTOR PRO",
    "brand_logo_path": "",
    "brand_logo_name": "",
    **BACKUP_DEFAULTS,
}


def get_company_settings() -> dict:
    stored = {setting.key: setting.value for setting in Setting.query.all()}
    return {**DEFAULTS, **{key: stored[key] for key in COMPANY_KEYS if key in stored}}


def _set_setting(key: str, value) -> None:
    setting = db.session.get(Setting, key)
    if not setting:
        setting = Setting(key=key)
        db.session.add(setting)
    setting.value = value or ""
    setting.updated_by_id = g.current_user.id


@bp.get("/company")
@auth_required()
def company():
    return jsonify({"settings": get_company_settings()})


@bp.put("/company")
@auth_required(Role.ADMIN)
def update_company():
    payload = json_body()
    errors: dict[str, str] = {}

    name = clean_text(payload.get("company_name"), 120)
    if not name or len(name) < 2:
        errors["company_name"] = "Informe o nome da empresa."

    app_name = clean_text(payload.get("app_name"), 60)
    if not app_name or len(app_name) < 2:
        errors["app_name"] = "Informe o nome do aplicativo."

    document = None
    raw_document = (payload.get("company_document") or "").strip()
    if raw_document:
        try:
            document, _ = validate_document(raw_document, "company_document")
        except ValidationError as exc:
            errors.update(exc.errors)

    try:
        email = parse_email(payload.get("company_email"), "company_email")
    except ValidationError as exc:
        errors.update(exc.errors)
        email = None

    try:
        phone = parse_phone(payload.get("company_phone"), "company_phone")
    except ValidationError as exc:
        errors.update(exc.errors)
        phone = None

    try:
        state = parse_state(payload.get("company_state"), "company_state")
    except ValidationError as exc:
        errors.update(exc.errors)
        state = None

    if errors:
        raise ValidationError(errors)

    values = {
        "company_name": name,
        "company_document": document or "",
        "company_phone": phone or "",
        "company_email": email or "",
        "company_address": clean_text(payload.get("company_address"), 220) or "",
        "company_city": clean_text(payload.get("company_city"), 120) or "",
        "company_state": state or "",
        "company_signature": clean_text(payload.get("company_signature"), 500) or "",
        "app_name": app_name,
    }

    before = get_company_settings()
    for key, value in values.items():
        _set_setting(key, value)

    changes = {key: [before.get(key), value] for key, value in values.items() if before.get(key) != value}
    if changes:
        log_action(AuditAction.UPDATE, "settings", None, "Dados da empresa atualizados", changes)
    db.session.commit()
    return jsonify({"settings": get_company_settings(), "message": "Configurações salvas com sucesso."})


@bp.post("/company/logo")
@bp.post("/logo")
@auth_required(Role.ADMIN)
def upload_logo():
    """Store the single branding image used by the UI and every export."""
    try:
        saved = save_attachment(
            request.files.get("file") or request.files.get("logo"),
            current_app.config["UPLOAD_FOLDER"],
            IMAGE_EXTENSIONS,
        )
    except ValidationError as exc:
        raise ValidationError({"logo": exc.errors.get("attachment", "Arquivo de logo inválido.")})

    before = get_company_settings()
    previous = before.get("brand_logo_path")
    _set_setting("brand_logo_path", saved["path"])
    _set_setting("brand_logo_name", saved["name"])
    _set_setting("logo_path", saved["path"])
    _set_setting("logo_name", saved["name"])
    _set_setting("logo_version", uuid4().hex[:10])
    if previous and previous != saved["path"]:
        delete_attachment(current_app.config["UPLOAD_FOLDER"], previous)
    log_action(
        AuditAction.UPDATE,
        "settings",
        None,
        "Logotipo do aplicativo atualizado",
        {"brand_logo_name": [before.get("brand_logo_name"), saved["name"]]},
    )
    db.session.commit()
    status = 200 if request.path.endswith("/logo") and not request.path.endswith("/company/logo") else 201
    return jsonify(
        {
            "settings": get_company_settings(),
            "brand": get_legacy_brand(),
            "message": "Logotipo atualizado.",
        }
    ), status


@bp.delete("/company/logo")
@bp.delete("/logo")
@auth_required(Role.ADMIN)
def remove_logo():
    before = get_company_settings()
    previous = before.get("brand_logo_path")
    if previous:
        delete_attachment(current_app.config["UPLOAD_FOLDER"], previous)
    _set_setting("brand_logo_path", "")
    _set_setting("brand_logo_name", "")
    _set_setting("logo_path", "")
    _set_setting("logo_name", "")
    _set_setting("logo_version", "")
    log_action(
        AuditAction.UPDATE,
        "settings",
        None,
        "Logotipo do aplicativo removido",
        {"brand_logo_name": [before.get("brand_logo_name"), ""]},
    )
    db.session.commit()
    return jsonify(
        {
            "settings": get_company_settings(),
            "brand": get_legacy_brand(),
            "message": "Logotipo removido.",
        }
    )


@bp.get("/brand")
def public_brand():
    """Minimal, non-secret branding for the login screen, favicon and PWA.

    The full company payload (document, address, e-mail) remains authenticated.
    """
    settings = get_company_settings()
    has_logo = bool(settings.get("brand_logo_path"))
    return jsonify(
        {
            "app_name": settings.get("app_name") or DEFAULTS["app_name"],
            "company_name": settings.get("company_name") or DEFAULTS["company_name"],
            "has_logo": has_logo,
            "logo_url": "/api/settings/brand/logo" if has_logo else None,
            "brand": get_legacy_brand(),
        }
    )


@bp.get("/brand/logo")
def brand_logo():
    stored = get_company_settings().get("brand_logo_path")
    if not stored:
        return error("Logotipo não configurado.", 404, {"logo": "Logotipo não configurado."})
    path = Path(current_app.config["UPLOAD_FOLDER"]) / stored
    if not path.is_file():
        return error("Logotipo não encontrado.", 404, {"logo": "Logotipo não encontrado."})
    mimetype = mimetypes.guess_type(stored)[0] or "image/png"
    return send_file(path, mimetype=mimetype, max_age=0)


@bp.get("/brand/favicon")
def brand_favicon():
    """Public favicon: the uploaded logo, or an SVG generated from the app name."""
    stored = get_company_settings().get("brand_logo_path")
    if stored:
        path = Path(current_app.config["UPLOAD_FOLDER"]) / stored
        if path.is_file():
            mimetype = mimetypes.guess_type(stored)[0] or "image/png"
            return send_file(path, mimetype=mimetype, max_age=0)
    name = get_company_settings().get("app_name") or DEFAULTS["app_name"]
    initial = xml_escape((name.strip()[:1] or "F").upper())
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        '<rect width="64" height="64" rx="14" fill="#123D32"/>'
        '<text x="32" y="43" font-family="Arial,sans-serif" font-size="34" '
        f'font-weight="bold" fill="#FFFFFF" text-anchor="middle">{initial}</text>'
        "</svg>"
    )
    return Response(svg, mimetype="image/svg+xml", headers={"Cache-Control": "no-cache"})


@bp.get("/brand/manifest.webmanifest")
def brand_manifest():
    """Public PWA manifest generated from the current branding settings."""
    settings = get_company_settings()
    name = settings.get("app_name") or DEFAULTS["app_name"]
    has_logo = bool(settings.get("brand_logo_path"))
    icons = [
        {
            "src": "/api/settings/brand/favicon" if has_logo else "/favicon.svg",
            "sizes": "any" if has_logo else "192x192",
            "type": "image/png" if has_logo else "image/svg+xml",
            "purpose": "any",
        },
        {"src": "/icons/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": "/icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
        {
            "src": "/icons/icon-maskable-512.png",
            "sizes": "512x512",
            "type": "image/png",
            "purpose": "maskable",
        },
    ]
    manifest = {
        "name": f"{name} — Gestão Financeira Inteligente",
        "short_name": name[:30],
        "description": (
            f"Gestão financeira inteligente de cheques, boletos e operações de factoring — {name}."
        ),
        "lang": "pt-BR",
        "dir": "ltr",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "display_override": ["window-controls-overlay", "standalone", "minimal-ui"],
        "background_color": "#F5F1E8",
        "theme_color": "#F5F1E8",
        "orientation": "any",
        "categories": ["finance", "business", "productivity"],
        "icons": icons,
        "shortcuts": [
            {"name": "Dashboard", "short_name": "Dashboard", "url": "/"},
            {"name": "Clientes", "short_name": "Clientes", "url": "/clientes"},
            {"name": "Relatórios", "short_name": "Relatórios", "url": "/relatorios"},
        ],
    }
    return Response(
        json.dumps(manifest, ensure_ascii=False),
        mimetype="application/manifest+json",
        headers={"Cache-Control": "no-cache"},
    )


# ---------------------------------------------------------------------------
# Daily safety backup (Etapa 8)
# ---------------------------------------------------------------------------

def _backup_bool(value, field: str, errors: dict, default: bool = True) -> bool:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    normalized = str(value).strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    errors[field] = "Informe um valor válido (sim ou não)."
    return default


@bp.get("/backup")
@auth_required()
def backup_status():
    """Current backup preferences plus the stored backup files."""
    return jsonify(
        {
            "settings": get_backup_config(),
            "backups": list_backups(),
            "scheduler_enabled": bool(
                current_app.config.get("BACKUP_SCHEDULER_ENABLED", True)
                or (current_app.config.get("VERCEL_DEPLOYMENT") and current_app.config.get("CRON_SECRET"))
            ),
            "scheduler_mode": "vercel_cron" if current_app.config.get("VERCEL_DEPLOYMENT") else "thread",
            "storage_persistent": not current_app.config.get("VERCEL_DEPLOYMENT"),
        }
    )


@bp.put("/backup")
@auth_required(Role.ADMIN)
def update_backup():
    payload = json_body()
    errors: dict[str, str] = {}

    enabled = _backup_bool(payload.get("backup_enabled"), "backup_enabled", errors)
    include_uploads = _backup_bool(
        payload.get("backup_include_uploads"), "backup_include_uploads", errors
    )

    time_value = clean_text(payload.get("backup_time"), 5) or "03:00"
    try:
        hour, minute = (part.strip() for part in time_value.split(":", 1))
        parsed_time = f"{int(hour):02d}:{int(minute):02d}"
        if not (0 <= int(hour) <= 23 and 0 <= int(minute) <= 59):
            raise ValueError("fora da faixa")
    except (TypeError, ValueError):
        errors["backup_time"] = "Informe um horário válido (HH:MM)."
        parsed_time = "03:00"
    if current_app.config.get("VERCEL_DEPLOYMENT"):
        parsed_time = "03:00"

    try:
        retention = int(payload.get("backup_retention_days", "7"))
        if not 1 <= retention <= 365:
            raise ValueError("fora da faixa")
    except (TypeError, ValueError):
        errors["backup_retention_days"] = "Informe de 1 a 365 dias."
        retention = 7

    try:
        backup_email = parse_email(payload.get("backup_email"), "backup_email") or ""
    except ValidationError as exc:
        errors.update(exc.errors)
        backup_email = ""

    if errors:
        raise ValidationError(errors)

    values = {
        "backup_enabled": "true" if enabled else "false",
        "backup_time": parsed_time,
        "backup_retention_days": str(retention),
        "backup_include_uploads": "true" if include_uploads else "false",
        "backup_email": backup_email,
    }
    before = get_backup_config()
    for key, value in values.items():
        _set_setting(key, value)

    changes = {key: [before.get(key), value] for key, value in values.items() if before.get(key) != value}
    if changes:
        log_action(AuditAction.UPDATE, "settings", None, "Backup diário configurado", changes)
    db.session.commit()
    return jsonify(
        {
            "settings": get_backup_config(),
            "backups": list_backups(),
            "message": "Configuração do backup salva com sucesso.",
        }
    )


@bp.post("/backup/run")
@auth_required(Role.ADMIN)
def run_backup_now():
    """Create a backup immediately, independent of the daily schedule."""
    try:
        result = create_backup()
    except Exception as exc:  # pragma: no cover - depends on the database engine
        current_app.logger.exception("Falha no backup manual")
        return error(f"Não foi possível criar o backup: {exc}", 500)

    _set_setting("backup_last_at", datetime.now().isoformat(timespec="seconds"))
    _set_setting("backup_last_error", result.get("email_error", ""))
    log_action(AuditAction.CREATE, "backup", None, f"Backup manual criado: {result['name']}")
    db.session.commit()
    if request.args.get("download") == "1":
        archive_path = Path(current_app.config["BACKUP_FOLDER"]) / result["name"]
        if current_app.config.get("VERCEL_DEPLOYMENT") and archive_path.stat().st_size > 4 * 1024 * 1024:
            return jsonify(
                {
                    "item": result,
                    "warning": result.get("email_error") or (
                        "O ZIP ultrapassa o limite de resposta da Vercel. Configure o e-mail de backup para receber o pacote."
                    ),
                    "message": "Backup criado; o arquivo é grande demais para download direto pela Vercel.",
                }
            )
        response = send_file(archive_path, as_attachment=True, download_name=result["name"], max_age=0)
        response.headers["X-Backup-Name"] = result["name"]
        response.headers["X-Backup-Email-Sent"] = "true" if result.get("email_sent") else "false"
        from urllib.parse import quote
        response.headers["X-Backup-Email-Error"] = quote(result.get("email_error", ""), safe="")
        return response
    return jsonify(
        {
            "item": result,
            "backups": list_backups(),
            "message": "Backup criado com sucesso." if not result.get("email_error") else "Backup criado, mas o envio por e-mail precisa de atenção.",
            "warning": result.get("email_error", ""),
        }
    )


@bp.get("/backup/cron")
def scheduled_backup_cron():
    """Authenticated Vercel Cron entry point (CRON_SECRET is required)."""
    secret = current_app.config.get("CRON_SECRET", "")
    if not secret:
        return error("Backup automático da Vercel não está configurado.", 503)
    if not hmac.compare_digest(request.headers.get("Authorization", ""), f"Bearer {secret}"):
        return error("Não autorizado.", 401)
    try:
        result = run_backup_from_vercel_cron()
    except Exception:
        current_app.logger.exception("Falha ao executar backup agendado da Vercel")
        return error("Não foi possível criar o backup automático.", 500)
    if result is None:
        return jsonify({"status": "skipped", "message": "Backup desativado ou já executado hoje."})
    return jsonify({"status": "ok", "item": result})


@bp.get("/backup/<name>/download")
@auth_required(Role.ADMIN)
def download_backup(name: str):
    folder = Path(current_app.config["BACKUP_FOLDER"]).resolve()
    candidate = (folder / name).resolve()
    if candidate.parent != folder or not candidate.is_file() or candidate.suffix != ".zip":
        return error("Backup não encontrado.", 404)
    output_format = request.args.get("format", "zip").lower()
    if output_format in {"json", "xlsx"}:
        member = "backup.json" if output_format == "json" else "backup.xlsx"
        try:
            with zipfile.ZipFile(candidate) as archive:
                payload = archive.read(member)
        except (KeyError, zipfile.BadZipFile):
            return error("Este backup não contém o formato solicitado.", 404)
        mimetype = "application/json" if output_format == "json" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        return send_file(
            BytesIO(payload),
            mimetype=mimetype,
            as_attachment=True,
            download_name=f"{candidate.stem}.{output_format}",
            max_age=0,
        )
    return send_file(candidate, as_attachment=True, download_name=name, max_age=0)


@bp.get("/backup/export/<output_format>")
@auth_required(Role.ADMIN)
def export_backup_data(output_format: str):
    """Export every database table as a standalone JSON file or workbook."""
    if output_format not in {"json", "xlsx"}:
        return error("Escolha o formato JSON ou XLSX.", 422)
    try:
        payload, mimetype, filename = build_backup_export(output_format)
    except Exception:
        current_app.logger.exception("Falha ao exportar os dados do backup")
        return error("Não foi possível exportar os dados do aplicativo.", 500)
    if current_app.config.get("VERCEL_DEPLOYMENT") and len(payload) > 4 * 1024 * 1024:
        return error(
            "O arquivo de dados ultrapassa o limite de resposta direta da Vercel. Para volumes maiores, é necessário habilitar armazenamento externo para exportações.",
            413,
        )
    response = send_file(BytesIO(payload), mimetype=mimetype, as_attachment=True, download_name=filename, max_age=0)
    response.headers["X-Backup-Export-Format"] = output_format
    return response


@bp.post("/backup/import")
@auth_required(Role.ADMIN)
def import_backup_file():
    uploaded = request.files.get("file")
    if not uploaded or not uploaded.filename:
        return error("Selecione um arquivo ZIP, JSON ou XLSX.", 422)
    max_bytes = int(current_app.config.get("BACKUP_IMPORT_MAX_MB", 10)) * 1024 * 1024
    if current_app.config.get("VERCEL_DEPLOYMENT"):
        max_bytes = min(max_bytes, 4 * 1024 * 1024)
    raw = uploaded.stream.read(max_bytes + 1)
    try:
        result = restore_backup(raw, uploaded.filename)
    except ValueError as exc:
        db.session.rollback()
        return error(str(exc), 422)
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Falha ao importar backup")
        return error("Não foi possível importar o backup; os dados atuais foram preservados.", 500)

    current_user = db.session.get(User, g.current_user.id)
    if current_user:
        log_action(
            AuditAction.UPDATE,
            "backup",
            None,
            f"Backup importado: {uploaded.filename[:120]}",
            user=current_user,
        )
        db.session.commit()
    return jsonify({"item": result, "message": "Backup importado. Entre novamente para continuar."})


@bp.delete("/backup/<name>")
@auth_required(Role.ADMIN)
def remove_backup(name: str):
    if not delete_backup(name):
        return error("Backup não encontrado.", 404)
    log_action(AuditAction.DELETE, "backup", None, f"Backup removido: {name}")
    db.session.commit()
    return jsonify({"backups": list_backups(), "message": "Backup removido."})
