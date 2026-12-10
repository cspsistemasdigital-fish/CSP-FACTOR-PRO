"""Application configuration.

Environment driven. Development uses SQLite; production must use PostgreSQL.
"""
import os
from datetime import timedelta
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _database_uri() -> str:
    # The Supabase/Vercel integration provides POSTGRES_URL_* variables rather
    # than DATABASE_URL. Prefer POSTGRES_URL in Vercel Functions: the integration
    # supplies its pooled connection there. Keep the direct/non-pooling URL as a
    # fallback for migrations and environments that do not provide the pooler.
    is_vercel = os.getenv("VERCEL") == "1"
    if is_vercel:
        variable_names = (
            "POSTGRES_URL",
            "SUPABASE_POSTGRES_URL",
            "POSTGRES_PRISMA_URL",
            "SUPABASE_POSTGRES_PRISMA_URL",
            "POSTGRES_URL_NON_POOLING",
            "SUPABASE_POSTGRES_URL_NON_POOLING",
            "DATABASE_URL",
        )
    else:
        variable_names = (
            "DATABASE_URL",
            "POSTGRES_URL_NON_POOLING",
            "POSTGRES_URL",
            "POSTGRES_PRISMA_URL",
        )

    url = None
    for variable_name in variable_names:
        candidate = (os.getenv(variable_name) or "").strip()
        if not candidate:
            continue
        if "[your-database-password]" in candidate.lower() or "://..." in candidate:
            continue
        postgres_prefixes = ("postgresql://", "postgresql+psycopg2://", "postgres://")
        if candidate.startswith(postgres_prefixes) or (
            not is_vercel and candidate.startswith("sqlite:///")
        ):
            url = candidate
            break
    if url is None:
        if is_vercel:
            raise RuntimeError(
                "Vercel exige uma URL PostgreSQL. Configure POSTGRES_URL (ou "
                "POSTGRES_PRISMA_URL/POSTGRES_URL_NON_POOLING) nas variáveis "
                "Production do serviço backend. SQLite não é suportado na Vercel."
            )
        url = "sqlite:///instance/factorpro.db"

    if url.startswith("postgres://"):
        url = "postgresql+psycopg2://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://"):]

    # Supabase/Vercel integration URLs can carry client-specific parameters
    # (for example `pgbouncer=true`) that libpq/psycopg2 does not understand.
    # Keep only documented libpq connection parameters so integration metadata
    # cannot turn a valid PostgreSQL URL into an invalid DSN.
    if url.startswith(("postgresql+psycopg2://", "postgresql://", "postgres://")):
        parts = urlsplit(url)
        libpq_options = {
            "application_name", "channel_binding", "connect_timeout", "options", "sslmode",
        }
        query = urlencode(
            [
                (key, value)
                for key, value in parse_qsl(parts.query, keep_blank_values=True)
                if key.lower() in libpq_options
            ]
        )
        url = urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment))

    # Make relative SQLite paths deterministic (always inside the backend folder).
    if url.startswith("sqlite:///") and not url.startswith("sqlite:////"):
        relative = url.replace("sqlite:///", "", 1)
        candidate = (BASE_DIR / relative).resolve()
        return f"sqlite:///{candidate.as_posix()}"
    return url


class Config:
    # Core
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-insecure-secret")
    JSON_SORT_KEYS = False
    PROPAGATE_EXCEPTIONS = False

    # Reverse proxy headers are opt-in and each trusted hop must be configured
    # explicitly. Keep host and client IP headers untrusted unless the proxy chain
    # has been verified for the deployment.
    PROXY_FIX_X_FOR = int(os.getenv("PROXY_FIX_X_FOR", "0"))
    PROXY_FIX_X_PROTO = int(os.getenv("PROXY_FIX_X_PROTO", "0"))

    # Database
    SQLALCHEMY_DATABASE_URI = _database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # Auth / JWT
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-only-insecure-jwt-secret")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=int(os.getenv("JWT_ACCESS_TOKEN_MINUTES", "120")))
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=int(os.getenv("JWT_REFRESH_TOKEN_DAYS", "7")))
    JWT_TOKEN_LOCATION = ["headers", "cookies"]
    JWT_COOKIE_SECURE = False          # overridden in production
    JWT_COOKIE_SAMESITE = "Lax"
    JWT_COOKIE_CSRF_PROTECT = False    # refresh cookie is httpOnly + SameSite=Lax
    JWT_REFRESH_COOKIE_PATH = "/api/auth"
    JWT_ACCESS_COOKIE_PATH = "/api"
    JWT_ERROR_MESSAGE_KEY = "message"

    # Uploads
    UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", "instance/uploads")
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024
    ALLOWED_UPLOAD_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "webp"}

    # Daily safety backup (schedule itself is configurable in Settings)
    BACKUP_FOLDER = os.getenv("BACKUP_FOLDER", "instance/backups")
    BACKUP_SCHEDULER_ENABLED = _bool("BACKUP_SCHEDULER_ENABLED", True)
    BACKUP_CHECK_INTERVAL_SECONDS = int(os.getenv("BACKUP_CHECK_INTERVAL_SECONDS", "60"))
    BACKUP_EMAIL_MAX_MB = int(os.getenv("BACKUP_EMAIL_MAX_MB", "15"))
    BACKUP_IMPORT_MAX_MB = int(os.getenv("BACKUP_IMPORT_MAX_MB", "10"))
    BACKUP_IMPORT_MAX_EXPANDED_MB = int(os.getenv("BACKUP_IMPORT_MAX_EXPANDED_MB", "200"))
    CRON_SECRET = os.getenv("CRON_SECRET", "")
    VERCEL_DEPLOYMENT = os.getenv("VERCEL") == "1"

    # Password recovery
    EXPOSE_RESET_TOKEN = _bool("EXPOSE_RESET_TOKEN", True)
    RESET_TOKEN_MINUTES = 30
    EMAIL_VERIFICATION_TOKEN_HOURS = 24
    FRONTEND_BASE_URL = os.getenv("FRONTEND_BASE_URL", "http://127.0.0.1:5000").rstrip("/")

    # Transactional e-mail (registration verification and password recovery). When MAIL_SERVER is empty the
    # system does not attempt delivery and only logs in development.
    MAIL_SERVER = os.getenv("MAIL_SERVER", "").strip()
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USE_TLS = _bool("MAIL_USE_TLS", True)
    MAIL_USE_SSL = _bool("MAIL_USE_SSL", False)
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "").strip()
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER", "FACTOR PRO <no-reply@factorpro.com.br>")
    MAIL_TIMEOUT_SECONDS = int(os.getenv("MAIL_TIMEOUT_SECONDS", "30"))

    # CORS (development front-end)
    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
        if origin.strip()
    ]

    # Login / sensitive-action throttling
    LOGIN_MAX_ATTEMPTS = 6
    LOGIN_WINDOW_SECONDS = 300
    AUTH_ACTION_MAX_ATTEMPTS = int(os.getenv("AUTH_ACTION_MAX_ATTEMPTS", "8"))
    AUTH_ACTION_WINDOW_SECONDS = int(os.getenv("AUTH_ACTION_WINDOW_SECONDS", "300"))
    RESET_PASSWORD_MAX_ATTEMPTS = int(os.getenv("RESET_PASSWORD_MAX_ATTEMPTS", "10"))
    # Optional shared store for multi-instance deployments. Leave empty to use
    # the in-memory fallback (single process only).
    RATE_LIMIT_STORAGE_URL = os.getenv("RATE_LIMIT_STORAGE_URL", "").strip()

    # Password hashing (lower cost only in the testing profile)
    PASSWORD_HASH_METHOD = "pbkdf2:sha256:600000"

    # Seed administrator
    ADMIN_NAME = os.getenv("ADMIN_NAME", "Administrador")
    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@factorpro.com.br")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "Admin@12345")
    # Dedicated emergency administrator account, created by `flask seed`.
    MASTER_ADMIN_NAME = os.getenv("MASTER_ADMIN_NAME", "Administrador Master")
    MASTER_ADMIN_EMAIL = os.getenv("MASTER_ADMIN_EMAIL", "claudionorpeixinhoweb@gmail.com")
    MASTER_ADMIN_PASSWORD = os.getenv("MASTER_ADMIN_PASSWORD", "@Pitico")


class DevelopmentConfig(Config):
    DEBUG = True
    JWT_COOKIE_SECURE = False


class TestingConfig(Config):
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.getenv("TEST_DATABASE_URL", "sqlite://")
    JWT_SECRET_KEY = "testing-jwt-secret-key-with-at-least-32-bytes"
    SECRET_KEY = "testing-secret-key-with-at-least-32-bytes"
    EXPOSE_RESET_TOKEN = True
    PASSWORD_HASH_METHOD = "pbkdf2:sha256:1000"
    LOGIN_MAX_ATTEMPTS = 100
    BACKUP_SCHEDULER_ENABLED = False


class ProductionConfig(Config):
    DEBUG = False
    JWT_COOKIE_SECURE = True
    JWT_COOKIE_SAMESITE = "Strict"
    EXPOSE_RESET_TOKEN = False

    def __init__(self):
        if "sqlite" in self.SQLALCHEMY_DATABASE_URI:
            raise RuntimeError(
                "Production requires PostgreSQL. Configure DATABASE_URL with a "
                "postgresql+psycopg2:// connection string."
            )


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(name: str | None = None):
    env = (name or os.getenv("FLASK_ENV") or "development").lower()
    return CONFIG_MAP.get(env, DevelopmentConfig)

