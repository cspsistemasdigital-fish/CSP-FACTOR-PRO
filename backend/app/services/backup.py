"""Daily safety backups of the database and uploaded files.

Backups are stored as ZIP files inside BACKUP_FOLDER (under instance/ by
default, therefore never versioned). The database snapshot is taken with
sqlite3's online backup API for SQLite, or a consistent SQLAlchemy snapshot for PostgreSQL. Uploaded
attachments are included by default so a restore does not lose documents.

Nothing here calculates business values: this is a copy of stored data only.
"""
from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import base64
import tempfile
import threading
import zipfile
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from pathlib import Path, PurePosixPath

from flask import current_app
from openpyxl import Workbook, load_workbook
from sqlalchemy import Date, DateTime, Integer, JSON, LargeBinary, Numeric, inspect, text

from ..extensions import db
from ..models import Setting
from .email import send_backup_email

logger = logging.getLogger(__name__)
_BACKUP_LOCK = threading.Lock()
_BACKUP_NAME_RE = re.compile(r"^backup-\d{8}-\d{6}\.zip$")

BACKUP_KEYS = (
    "backup_enabled",
    "backup_time",
    "backup_retention_days",
    "backup_include_uploads",
    "backup_email",
    "backup_last_at",
    "backup_last_error",
)

BACKUP_DEFAULTS = {
    "backup_enabled": "true",
    "backup_time": "03:00",
    "backup_retention_days": "7",
    "backup_include_uploads": "true",
    "backup_email": "",
    "backup_last_at": "",
    "backup_last_error": "",
}


def get_backup_config() -> dict:
    """Read backup preferences straight from the settings table."""
    stored = {row.key: row.value for row in Setting.query.filter(Setting.key.in_(BACKUP_KEYS)).all()}
    return {**BACKUP_DEFAULTS, **stored}


def _write_setting(key: str, value) -> None:
    """Internal writer used by the scheduler (no request/current user)."""
    row = db.session.get(Setting, key)
    if not row:
        row = Setting(key=key)
        db.session.add(row)
    row.value = str(value or "")
    db.session.commit()


def backup_folder() -> Path:
    folder = Path(current_app.config["BACKUP_FOLDER"])
    if not folder.is_absolute():
        folder = (Path(current_app.root_path).parent / folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _json_value(value):
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, bytes):
        return {"__factorpro_type__": "bytes", "base64": base64.b64encode(value).decode("ascii")}
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json_value(item) for item in value]
    return value


def _database_payload() -> dict:
    tables = {}
    columns = {}
    revision = None
    with db.engine.connect() as connection:
        if db.engine.dialect.name == "postgresql":
            connection.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        for table in db.metadata.sorted_tables:
            columns[table.name] = [column.name for column in table.columns]
            rows = connection.execute(table.select()).mappings().all()
            tables[table.name] = [
                {column.name: _json_value(row[column.name]) for column in table.columns}
                for row in rows
            ]
        if inspect(connection).has_table("alembic_version"):
            revision = connection.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).scalar()
    return {
        "format": "factorpro-backup",
        "version": 1,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "schema_revision": revision,
        "columns": columns,
        "tables": tables,
    }


def _xlsx_value(value, column):
    if value is None:
        return None
    if isinstance(column.type, Numeric):
        return float(value)
    if isinstance(column.type, DateTime):
        parsed = datetime.fromisoformat(value) if isinstance(value, str) else value
        return parsed.replace(tzinfo=None) if parsed.tzinfo else parsed
    if isinstance(column.type, Date):
        return date.fromisoformat(value) if isinstance(value, str) else value
    if isinstance(column.type, JSON):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    if isinstance(column.type, LargeBinary) and isinstance(value, dict):
        return value.get("base64", "")
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return value


def _xlsx_backup(payload: dict) -> bytes:
    workbook = Workbook(write_only=True)
    metadata = workbook.create_sheet("__metadata__")
    metadata.sheet_state = "hidden"
    metadata.append(["format", "factorpro-backup-xlsx"])
    metadata.append(["version", 1])
    metadata.append(["schema_revision", payload.get("schema_revision") or ""])
    metadata.append(["created_at", payload.get("created_at") or ""])

    for table_name, rows in payload["tables"].items():
        table = db.metadata.tables[table_name]
        columns = list(table.columns)
        sheet = workbook.create_sheet(table_name[:31])
        sheet.append([column.name for column in columns])
        for row in rows:
            sheet.append([_xlsx_value(row.get(column.name), column) for column in columns])

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def build_backup_export(output_format: str) -> tuple[bytes, str, str]:
    """Build a complete database export without attachments for direct download."""
    payload = _database_payload()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    if output_format == "json":
        content = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        return content, "application/json; charset=utf-8", f"factorpro-dados-{stamp}.json"
    if output_format == "xlsx":
        content = _xlsx_backup(payload)
        return (
            content,
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"factorpro-dados-{stamp}.xlsx",
        )
    raise ValueError("Formato de exportaÃ§Ã£o invÃ¡lido.")


def _write_database_snapshot(destination: Path) -> str:
    """Dump the database to *destination* and return the archive entry name."""
    uri = current_app.config["SQLALCHEMY_DATABASE_URI"]
    if uri in {"sqlite://", "sqlite:///:memory:"}:
        # In-memory databases (tests) cannot be copied from disk: dump via DBAPI.
        connection = db.engine.raw_connection()
        try:
            raw = getattr(connection, "driver_connection", None)
            if raw is None:  # pragma: no cover - SQLAlchemy < 2.0
                raw = connection.connection
            destination.write_text("\n".join(raw.iterdump()), encoding="utf-8")
        finally:
            connection.close()
        return "database.sql"

    if uri.startswith("sqlite:///"):
        source = Path(uri.replace("sqlite:///", "", 1))
        if not source.is_file():
            raise RuntimeError("Banco de dados SQLite nÃ£o encontrado para o backup.")
        target = sqlite3.connect(destination)
        try:
            origin = sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True)
            try:
                origin.backup(target)
            finally:
                origin.close()
        finally:
            target.close()
        return "database.sqlite"

    # PostgreSQL has no guaranteed pg_dump binary in serverless/container hosts.
    # Use the active SQLAlchemy connection to create a portable logical snapshot.
    payload = _database_payload()
    destination.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return "backup.json"


def _send_backup_copy(path: Path, config: dict) -> tuple[bool, str]:
    recipient = (config.get("backup_email") or "").strip()
    if not recipient:
        if current_app.config.get("VERCEL_DEPLOYMENT"):
            return False, "Configure o e-mail de backup: o armazenamento /tmp da Vercel nÃ£o Ã© persistente."
        return False, ""
    max_mb = max(1, int(current_app.config.get("BACKUP_EMAIL_MAX_MB", 15)))
    if path.stat().st_size > max_mb * 1024 * 1024:
        return False, f"O backup excede o limite de {max_mb} MB para envio por e-mail."
    try:
        if not send_backup_email(recipient, path.name, path.read_bytes()):
            return False, "E-mail nÃ£o enviado: configure o SMTP do aplicativo."
    except Exception as exc:
        logger.warning("Falha ao enviar cÃ³pia de backup por e-mail: %s", exc)
        return False, f"Backup criado, mas o e-mail falhou: {str(exc)[:180]}"
    return True, ""


def create_backup(include_uploads: bool | None = None) -> dict:
    """Create ZIP, JSON and XLSX copies of every application table."""
    config = get_backup_config()
    if include_uploads is None:
        include_uploads = config.get("backup_include_uploads", "true") in {"1", "true", "yes", "on"}

    folder = backup_folder()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    name = f"backup-{stamp}.zip"
    target = folder / name
    temporary = folder / f".{name}.tmp"
    snapshot = folder / f".database-{stamp}.tmp"
    payload = _database_payload()
    json_bytes = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    database_entry = "backup.json"

    try:
        if current_app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite:"):
            database_entry = _write_database_snapshot(snapshot)
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("backup.json", json_bytes)
            archive.writestr("backup.xlsx", _xlsx_backup(payload))
            if database_entry != "backup.json":
                archive.write(snapshot, database_entry)

            if include_uploads:
                uploads = Path(current_app.config["UPLOAD_FOLDER"])
                if uploads.is_dir():
                    for item in sorted(uploads.rglob("*")):
                        if item.is_file():
                            archive.write(item, f"uploads/{item.relative_to(uploads).as_posix()}")

            archive.writestr(
                "manifest.json",
                __import__("json").dumps(
                    {
                        "created_at": datetime.now().isoformat(timespec="seconds"),
                        "application": current_app.config.get("APP_NAME", "FACTOR PRO"),
                        "database": database_entry,
                        "spreadsheet": "backup.xlsx",
                        "json": "backup.json",
                        "uploads": include_uploads,
                        "version": current_app.config.get("APP_VERSION", "1.0.0"),
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
            )
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
        snapshot.unlink(missing_ok=True)

    prune_backups()
    logger.info("Backup criado: %s", name)
    email_sent, email_error = _send_backup_copy(target, config)
    return {
        "name": name,
        "size": target.stat().st_size,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "email_sent": email_sent,
        "email_error": email_error,
    }


def list_backups() -> list[dict]:
    """Metadata for every stored backup, newest first."""
    folder = backup_folder()
    items = []
    for path in sorted(folder.glob("backup-*.zip"), reverse=True):
        if not _BACKUP_NAME_RE.match(path.name) or not path.is_file():
            continue
        stat = path.stat()
        items.append(
            {
                "name": path.name,
                "size": stat.st_size,
                "created_at": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
            }
        )
    return items


def _payload_from_xlsx(raw: bytes) -> dict:
    try:
        workbook = load_workbook(BytesIO(raw), read_only=True, data_only=True)
        metadata = workbook["__metadata__"] if "__metadata__" in workbook.sheetnames else None
        marker = dict(metadata.iter_rows(min_row=1, max_col=2, values_only=True)) if metadata else {}
        if marker.get("format") != "factorpro-backup-xlsx":
            raise ValueError("A planilha nÃ£o Ã© um backup do FACTOR PRO.")
        tables, columns = {}, {}
        for sheet in workbook.worksheets:
            if sheet.title == "__metadata__":
                continue
            rows = sheet.iter_rows(values_only=True)
            header = next(rows, None)
            if not header or any(not isinstance(name, str) or not name for name in header):
                raise ValueError(f"A aba {sheet.title} nÃ£o possui cabeÃ§alhos vÃ¡lidos.")
            columns[sheet.title] = list(header)
            tables[sheet.title] = [
                {name: _json_value(value) for name, value in zip(header, row)}
                for row in rows
                if any(value is not None for value in row)
            ]
        return {
            "format": "factorpro-backup",
            "version": marker.get("version"),
            "schema_revision": marker.get("schema_revision"),
            "columns": columns,
            "tables": tables,
        }
    except (KeyError, StopIteration) as exc:
        raise ValueError("O arquivo XLSX nÃ£o contÃ©m as abas do backup.") from exc


def _read_backup(raw: bytes, filename: str) -> tuple[dict, list[tuple[str, bytes]]]:
    suffix = Path(filename or "").suffix.lower()
    upload_files: list[tuple[str, bytes]] = []
    try:
        if suffix == ".zip":
            with zipfile.ZipFile(BytesIO(raw)) as archive:
                if "backup.json" not in archive.namelist():
                    raise ValueError("O ZIP nÃ£o contÃ©m backup.json; use um backup criado pelo aplicativo.")
                expanded_size = sum(item.file_size for item in archive.infolist())
                max_mb = int(current_app.config.get("BACKUP_IMPORT_MAX_EXPANDED_MB", 200))
                if expanded_size > max_mb * 1024 * 1024:
                    raise ValueError(f"O conteÃºdo descompactado ultrapassa {max_mb} MB.")
                payload = json.loads(archive.read("backup.json").decode("utf-8"))
                for item in archive.infolist():
                    if not item.filename.startswith("uploads/") or item.is_dir():
                        continue
                    relative = PurePosixPath(item.filename).relative_to("uploads")
                    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
                        raise ValueError("O ZIP contÃ©m um caminho de arquivo invÃ¡lido.")
                    mode = (item.external_attr >> 16) & 0o170000
                    if mode == 0o120000:
                        raise ValueError("O ZIP contÃ©m um link simbÃ³lico nÃ£o permitido.")
                    upload_files.append((relative.as_posix(), archive.read(item)))
        elif suffix == ".json":
            payload = json.loads(raw.decode("utf-8-sig"))
        elif suffix == ".xlsx":
            payload = _payload_from_xlsx(raw)
        else:
            raise ValueError("Formato nÃ£o reconhecido. Selecione um ZIP, JSON ou XLSX do backup.")
    except (json.JSONDecodeError, UnicodeDecodeError, zipfile.BadZipFile) as exc:
        raise ValueError("O arquivo de backup estÃ¡ corrompido ou nÃ£o pode ser lido.") from exc
    return payload, upload_files


def _deserialize_column(value, column):
    if isinstance(value, dict) and value.get("__factorpro_type__") == "bytes":
        return base64.b64decode(value.get("base64", ""), validate=True)
    if value is None:
        return None
    if isinstance(column.type, DateTime):
        return value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
    if isinstance(column.type, Date):
        return value if isinstance(value, date) and not isinstance(value, datetime) else date.fromisoformat(str(value))
    if isinstance(column.type, Numeric):
        return Decimal(str(value))
    if isinstance(column.type, LargeBinary):
        return base64.b64decode(str(value), validate=True)
    if isinstance(column.type, JSON) and isinstance(value, str):
        return json.loads(value)
    return value


def _validate_import_payload(payload: dict) -> list[tuple[object, list[dict]]]:
    if not isinstance(payload, dict) or payload.get("format") != "factorpro-backup" or payload.get("version") != 1:
        raise ValueError("A versÃ£o deste backup nÃ£o Ã© compatÃ­vel com o aplicativo.")
    tables_data = payload.get("tables")
    columns_data = payload.get("columns")
    expected = db.metadata.tables
    if (
        not isinstance(tables_data, dict)
        or not isinstance(columns_data, dict)
        or set(tables_data) != set(expected)
    ):
        raise ValueError("O backup nÃ£o contÃ©m todas as tabelas desta versÃ£o do aplicativo.")

    prepared = []
    for table in db.metadata.sorted_tables:
        names = [column.name for column in table.columns]
        if columns_data.get(table.name) != names:
            raise ValueError(f"A estrutura da tabela {table.name} nÃ£o corresponde a esta versÃ£o.")
        rows = tables_data.get(table.name)
        if not isinstance(rows, list):
            raise ValueError(f"Os dados da tabela {table.name} estÃ£o invÃ¡lidos.")
        converted = []
        for row in rows:
            if not isinstance(row, dict) or set(row) != set(names):
                raise ValueError(f"Uma linha da tabela {table.name} estÃ¡ incompleta.")
            converted.append({column.name: _deserialize_column(row[column.name], column) for column in table.columns})
        prepared.append((table, converted))

    users = dict((table.name, rows) for table, rows in prepared).get("users", [])
    if not any(row.get("role") == "ADMIN" and row.get("is_active") for row in users):
        raise ValueError("O backup precisa conter ao menos um administrador ativo para evitar bloqueio do acesso.")
    return prepared


def _reset_postgres_sequences(connection, tables) -> None:
    if db.engine.dialect.name != "postgresql":
        return
    preparer = db.engine.dialect.identifier_preparer
    for table, _ in tables:
        for column in table.primary_key.columns:
            if not isinstance(column.type, Integer):
                continue
            table_name = preparer.quote(table.name)
            column_name = preparer.quote(column.name)
            connection.execute(
                text(
                    f"SELECT setval(pg_get_serial_sequence(:table_name, :column_name), "
                    f"COALESCE(MAX({column_name}), 1), MAX({column_name}) IS NOT NULL) "
                    f"FROM {table_name}"
                ),
                {"table_name": table.name, "column_name": column.name},
            )


def restore_backup(raw: bytes, filename: str) -> dict:
    """Validate a complete backup, replace app data transactionally, and restore included uploads."""
    max_mb = int(current_app.config.get("BACKUP_IMPORT_MAX_MB", 10))
    if not raw or len(raw) > max_mb * 1024 * 1024:
        raise ValueError(f"O arquivo precisa ter entre 1 byte e {max_mb} MB.")
    payload, upload_files = _read_backup(raw, filename)
    prepared = _validate_import_payload(payload)

    upload_folder = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    staging_root = None
    old_uploads = None
    swapped_uploads = False
    if upload_files:
        upload_folder.parent.mkdir(parents=True, exist_ok=True)
        staging_root = Path(tempfile.mkdtemp(prefix="factorpro-restore-", dir=upload_folder.parent))
        staged_uploads = staging_root / "uploads"
        staged_uploads.mkdir()
        for relative_name, content in upload_files:
            destination = (staged_uploads / relative_name).resolve()
            if staged_uploads.resolve() not in destination.parents:
                raise ValueError("O backup contÃ©m um caminho de anexo invÃ¡lido.")
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
        old_uploads = upload_folder.parent / f".{upload_folder.name}.before-restore-{os.getpid()}"

    db.session.rollback()
    try:
        if upload_files:
            if old_uploads.exists():
                raise RuntimeError("JÃ¡ existe uma restauraÃ§Ã£o de anexos em andamento.")
            if upload_folder.exists():
                upload_folder.replace(old_uploads)
                swapped_uploads = True
            staged_uploads.replace(upload_folder)
            swapped_uploads = True

        for table in reversed(db.metadata.sorted_tables):
            db.session.execute(table.delete())
        deferred_foreign_keys = []
        for table, rows in prepared:
            if rows:
                insert_rows = []
                primary_keys = list(table.primary_key.columns)
                if not primary_keys:
                    raise ValueError(f"A tabela {table.name} nÃ£o tem chave primÃ¡ria para restauraÃ§Ã£o segura.")
                for row in rows:
                    insert_row = dict(row)
                    key = {column.name: row[column.name] for column in primary_keys}
                    for column in table.columns:
                        if column.nullable and column.foreign_keys and row.get(column.name) is not None:
                            deferred_foreign_keys.append((table, key, column.name, row[column.name]))
                            insert_row[column.name] = None
                    insert_rows.append(insert_row)
                db.session.execute(table.insert(), insert_rows)
        for table, key, field, value in deferred_foreign_keys:
            conditions = [table.c[name] == key[name] for name in key]
            db.session.execute(table.update().where(*conditions).values({field: value}))
        _reset_postgres_sequences(db.session.connection(), prepared)
        db.session.commit()
    except Exception:
        db.session.rollback()
        if swapped_uploads:
            if upload_folder.exists():
                import shutil
                shutil.rmtree(upload_folder, ignore_errors=True)
            if old_uploads and old_uploads.exists():
                old_uploads.replace(upload_folder)
        raise
    finally:
        if staging_root:
            import shutil
            shutil.rmtree(staging_root, ignore_errors=True)

    if old_uploads and old_uploads.exists():
        import shutil
        shutil.rmtree(old_uploads, ignore_errors=True)
    return {"tables": len(prepared), "rows": sum(len(rows) for _, rows in prepared), "uploads": len(upload_files)}


def delete_backup(name: str) -> bool:
    """Remove one stored backup. Invalid names never touch the filesystem."""
    if not _BACKUP_NAME_RE.match(name or ""):
        return False
    folder = backup_folder()
    candidate = (folder / name).resolve()
    if candidate.parent != folder.resolve() or not candidate.is_file():
        return False
    candidate.unlink()
    return True


def prune_backups() -> int:
    """Delete backups older than the configured retention window."""
    config = get_backup_config()
    try:
        days = max(1, min(365, int(config.get("backup_retention_days", "7"))))
    except (TypeError, ValueError):
        days = 7
    limit = datetime.now().timestamp() - days * 24 * 60 * 60
    removed = 0
    for item in list_backups():
        path = backup_folder() / item["name"]
        if path.stat().st_mtime < limit and delete_backup(item["name"]):
            removed += 1
    return removed


def run_scheduled_backup_if_due() -> dict | None:
    """Run at most one backup per scheduled day and record the outcome."""
    with _BACKUP_LOCK:
        config = get_backup_config()
        if config.get("backup_enabled", "true") not in {"1", "true", "yes", "on"}:
            return None

        try:
            hour, minute = (part.strip() for part in config.get("backup_time", "03:00").split(":", 1))
            scheduled = datetime.now().replace(hour=int(hour), minute=int(minute), second=0, microsecond=0)
        except (TypeError, ValueError):
            scheduled = datetime.now().replace(hour=3, minute=0, second=0, microsecond=0)

        last_raw = config.get("backup_last_at", "")
        last = None
        if last_raw:
            try:
                last = datetime.fromisoformat(last_raw)
            except ValueError:
                last = None
        if last and last >= scheduled:
            return None

        try:
            result = create_backup()
        except Exception as exc:  # keep the app alive; surface the error in Settings
            logger.exception("Falha no backup diÃ¡rio automÃ¡tico")
            _write_setting("backup_last_error", str(exc)[:255])
            return None

        _write_setting("backup_last_at", datetime.now().isoformat(timespec="seconds"))
        _write_setting("backup_last_error", result.get("email_error", ""))
        return result


def run_backup_from_vercel_cron() -> dict | None:
    """Vercel Cron runs once daily at 06:00 UTC (03:00 in SÃ£o Paulo)."""
    with _BACKUP_LOCK:
        config = get_backup_config()
        if config.get("backup_enabled", "true") not in {"1", "true", "yes", "on"}:
            return None
        last_raw = config.get("backup_last_at", "")
        if last_raw:
            try:
                if datetime.fromisoformat(last_raw).date() == date.today():
                    return None
            except ValueError:
                pass
        try:
            result = create_backup()
        except Exception as exc:
            logger.exception("Falha no backup automÃƒÂ¡tico da Vercel")
            _write_setting("backup_last_error", str(exc)[:255])
            raise
        _write_setting("backup_last_at", datetime.now().isoformat(timespec="seconds"))
        _write_setting("backup_last_error", result.get("email_error", ""))
        return result


def start_backup_scheduler(app) -> None:
    """Start a tiny stdlib thread; no external scheduler dependency."""
    if app.config.get("TESTING") or not app.config.get("BACKUP_SCHEDULER_ENABLED", True):
        return
    if "backup_scheduler" in app.extensions:
        return
    # Flask's debug reloader would otherwise start the thread twice.
    if app.debug and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        return

    stop = threading.Event()

    def loop() -> None:
        interval = max(30, int(app.config.get("BACKUP_CHECK_INTERVAL_SECONDS", 60)))
        while not stop.wait(interval):
            try:
                with app.app_context():
                    run_scheduled_backup_if_due()
            except Exception:
                logger.exception("Erro no agendador de backup")

    thread = threading.Thread(target=loop, name="factorpro-backup", daemon=True)
    thread.start()
    app.extensions["backup_scheduler"] = (thread, stop)
