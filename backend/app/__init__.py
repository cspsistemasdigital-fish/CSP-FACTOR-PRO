"""FACTOR PRO - application factory."""
from __future__ import annotations

import json
import logging
import mimetypes
import os
from pathlib import Path

from flask import Flask, Response, abort, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import BASE_DIR, get_config, ProductionConfig
from .extensions import cors, db, jwt, migrate
from .utils.validators import ValidationError


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ValidationError)
    def handle_validation_error(error: ValidationError):
        return jsonify({"message": error.message, "errors": error.errors}), 422

    @app.errorhandler(PermissionError)
    def handle_permission_error(error: PermissionError):
        app.logger.warning("Operação não permitida: %s", error)
        return jsonify({"message": "Operação não permitida."}), 403

    @app.errorhandler(HTTPException)
    def handle_http_exception(error: HTTPException):
        return (
            jsonify({"message": error.description or "Erro na requisição.", "errors": {}}),
            error.code or 500,
        )

    @app.errorhandler(413)
    def handle_payload_too_large(error):  # pragma: no cover - covered by manual test
        limit_mb = app.config["MAX_CONTENT_LENGTH"] // (1024 * 1024)
        return (
            jsonify({"message": f"Arquivo muito grande. Limite de {limit_mb} MB por anexo."}),
            413,
        )

    @app.errorhandler(Exception)
    def handle_unexpected(error: Exception):  # pragma: no cover - safety net
        app.logger.exception("Erro não tratado: %s", error)
        if isinstance(error, HTTPException):
            return handle_http_exception(error)
        if app.config.get("TESTING"):
            raise error
        return jsonify({"message": "Erro interno no servidor. Tente novamente."}), 500


def _register_jwt_handlers() -> None:
    @jwt.unauthorized_loader
    def missing_token(reason):
        return jsonify({"message": "Autenticação necessária."}), 401

    @jwt.invalid_token_loader
    def invalid_token(reason):
        return jsonify({"message": "Sessão inválida. Entre novamente."}), 401

    @jwt.expired_token_loader
    def expired_token(header, payload):
        return jsonify({"message": "Sessão expirada. Entre novamente."}), 401

    @jwt.revoked_token_loader
    def revoked_token(header, payload):
        return jsonify({"message": "Sessão encerrada."}), 401

    @jwt.token_verification_failed_loader
    def verification_failed(header, payload):
        return jsonify({"message": "Sessão inválida."}), 401


def _register_security_headers(app: Flask) -> None:
    @app.after_request
    def set_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")
        response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        # microphone=(self) is required by the virtual assistant's speech
        # recognition; third-party frames remain blocked.
        response.headers.setdefault(
            "Permissions-Policy",
            "geolocation=(), microphone=(self), camera=(), payment=(), usb=()",
        )
        # CSP protects the SPA served by Flask. Inline styles are allowed because
        # chart/UI libraries inject runtime styles; scripts remain same-origin only.
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; base-uri 'self'; object-src 'none'; "
            "frame-ancestors 'none'; form-action 'self'; "
            "img-src 'self' data: blob: https:; "
            "style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; "
            "connect-src 'self' https:; "
            "font-src 'self' data:; "
            "worker-src 'self' blob:; "
            "manifest-src 'self'; "
            "media-src 'self' blob:",
        )
        if request.is_secure or app.config.get("JWT_COOKIE_SECURE"):
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        if request.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
            response.headers.setdefault("Pragma", "no-cache")
        return response


def _register_brand_routes(app: Flask) -> None:
    """Dynamic PWA manifest and public logo URL (both reflect admin settings)."""
    from .services.settings import get_brand, get_settings

    @app.get("/manifest.webmanifest")
    def manifest():
        brand = get_brand()
        icon_url = brand["logo_url"]
        icon_type = "image/png"
        if icon_url:
            path = get_settings()["logo_path"]
            icon_type = mimetypes.guess_type(path)[0] or "image/png"
        # Static icons always stay in the manifest so installability (192px,
        # 512px and maskable) is guaranteed even when a custom logo is uploaded.
        static_icons = [
            {"src": "/icons/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": "/icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": "/icons/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ]
        if icon_url:
            # The admin-uploaded logo takes precedence for branding.
            icons = [
                {"src": icon_url, "sizes": "any", "type": icon_type, "purpose": "any"},
                {"src": icon_url, "sizes": "any", "type": icon_type, "purpose": "maskable"},
                *static_icons,
            ]
            shortcut_icon, shortcut_sizes = icon_url, "any"
        else:
            icons = static_icons
            shortcut_icon, shortcut_sizes = "/icons/icon-192.png", "192x192"
        payload = {
            "id": "/",
            "name": f"{brand['app_name']} — Gestão Financeira Inteligente",
            "short_name": brand["short_name"],
            "description": "Gestão financeira inteligente para factoring.",
            "lang": "pt-BR",
            "start_url": "/",
            "scope": "/",
            "display": "standalone",
            "display_override": ["window-controls-overlay", "standalone", "minimal-ui"],
            "orientation": "any",
            "background_color": brand["background_color"],
            "theme_color": brand["theme_color"],
            "icons": icons,
            "shortcuts": [
                {"name": label, "short_name": label, "url": url, "icons": [{"src": shortcut_icon, "sizes": shortcut_sizes}]}
                for label, url in (
                    ("Clientes", "/clientes"),
                    ("Cheques", "/cheques"),
                    ("Boletos", "/boletos"),
                    ("Relatórios", "/relatorios"),
                )
            ],
        }
        response = Response(
            json.dumps(payload, ensure_ascii=False),
            content_type="application/manifest+json; charset=utf-8",
        )
        response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/brand/logo")
    def brand_logo():
        path = get_settings()["logo_path"]
        folder = Path(app.config["UPLOAD_FOLDER"]).resolve()
        if not path:
            abort(404)
        candidate = (folder / path).resolve()
        if folder not in candidate.parents or not candidate.is_file():
            abort(404)
        response = send_from_directory(folder, path, max_age=3600)
        response.headers["Cache-Control"] = "public, max-age=3600"
        return response


def _register_spa(app: Flask) -> None:
    """Serve the compiled React app when frontend/dist exists (single deployment)."""
    dist = (BASE_DIR.parent / "frontend" / "dist").resolve()
    if not dist.exists():
        return

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def serve_spa(path: str):
        if path.startswith("api/"):
            return jsonify({"message": "Rota não encontrada."}), 404
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and dist in candidate.parents:
            return send_from_directory(dist, path)
        return send_from_directory(dist, "index.html")


def create_app(config_name: str | None = None) -> Flask:
    flask_options = {"instance_relative_config": True, "static_folder": None}
    instance_path = os.getenv("FLASK_INSTANCE_PATH")
    if instance_path:
        flask_options["instance_path"] = str(Path(instance_path).resolve())
    app = Flask(__name__, **flask_options)
    config_class = get_config(config_name)
    app.config.from_object(config_class)

    if config_class is ProductionConfig:
        if "sqlite" in app.config["SQLALCHEMY_DATABASE_URI"]:
            raise RuntimeError(
                "Produção exige PostgreSQL. Configure DATABASE_URL ou conecte "
                "as variáveis POSTGRES_URL_* do Supabase/Vercel."
            )
        secret_key = str(app.config.get("SECRET_KEY") or "")
        jwt_secret = str(app.config.get("JWT_SECRET_KEY") or "")
        if secret_key.startswith("dev-") or len(secret_key) < 32:
            raise RuntimeError("Produção exige SECRET_KEY forte (mínimo 32 caracteres, valor próprio).")
        if jwt_secret.startswith("dev-") or len(jwt_secret) < 32:
            raise RuntimeError("Produção exige JWT_SECRET_KEY forte (mínimo 32 caracteres, valor próprio).")
        if secret_key == jwt_secret:
            raise RuntimeError("Produção exige SECRET_KEY e JWT_SECRET_KEY diferentes.")
        frontend_base_url = str(app.config.get("FRONTEND_BASE_URL") or "").strip().lower()
        if frontend_base_url and not frontend_base_url.startswith("https://"):
            raise RuntimeError("Produção exige FRONTEND_BASE_URL com HTTPS.")
        if not app.config.get("MAIL_SERVER"):
            raise RuntimeError(
                "Produção exige MAIL_SERVER configurado para envio das instruções "
                "de recuperação de senha."
            )

    # Folders
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    upload_folder = Path(app.config["UPLOAD_FOLDER"])
    if not upload_folder.is_absolute():
        upload_folder = (BASE_DIR / upload_folder).resolve()
    upload_folder.mkdir(parents=True, exist_ok=True)
    app.config["UPLOAD_FOLDER"] = str(upload_folder)
    backup_folder = Path(app.config["BACKUP_FOLDER"])
    if not backup_folder.is_absolute():
        backup_folder = (BASE_DIR / backup_folder).resolve()
    backup_folder.mkdir(parents=True, exist_ok=True)
    app.config["BACKUP_FOLDER"] = str(backup_folder)

    # Extensions
    db.init_app(app)
    migrate.init_app(app, db, compare_type=True)
    jwt.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
        allow_headers=["Content-Type", "Authorization"],
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    )

    _register_error_handlers(app)
    _register_jwt_handlers()
    _register_security_headers(app)

    # Blueprints
    from .api import register_blueprints
    from .cli import register_cli

    register_blueprints(app)
    register_cli(app)
    _register_brand_routes(app)
    _register_spa(app)

    @app.get("/api/health")
    def health():
        from .services.settings import get_brand

        return jsonify(
            {
                "status": "ok",
                "app": get_brand()["app_name"],
                "version": app.config.get("APP_VERSION", "1.0.0"),
            }
        )

    if not app.config.get("TESTING"):
        logging.getLogger("werkzeug").setLevel(logging.INFO)

    from .services.backup import start_backup_scheduler
    start_backup_scheduler(app)

    # Trust only the explicitly configured proxy headers. In particular, do not
    # trust X-Forwarded-Host or client IP headers by default: incorrect hop counts
    # can let clients forge request metadata. Render's HTTPS forwarding header is
    # enabled in render.yaml; other deployments must configure their own counts.
    if config_class is ProductionConfig:
        trusted_for = app.config["PROXY_FIX_X_FOR"]
        trusted_proto = app.config["PROXY_FIX_X_PROTO"]
        if trusted_for < 0 or trusted_proto < 0:
            raise RuntimeError("PROXY_FIX_X_FOR/PROXY_FIX_X_PROTO não podem ser negativos.")
        if trusted_for or trusted_proto:
            app.wsgi_app = ProxyFix(
                app.wsgi_app,
                x_for=trusted_for,
                x_proto=trusted_proto,
                x_host=0,
                x_port=0,
                x_prefix=0,
            )

    return app

