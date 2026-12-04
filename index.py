"""Vercel entry point for the complete Flask application."""
import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

# Vercel Functions have a read-only deployment filesystem. Keep temporary
# runtime files out of the source bundle; use durable external storage for data.
os.environ.setdefault("FLASK_INSTANCE_PATH", "/tmp/factorpro-instance")
os.environ.setdefault("UPLOAD_FOLDER", "/tmp/factorpro-uploads")
os.environ.setdefault("BACKUP_FOLDER", "/tmp/factorpro-backups")
os.environ.setdefault("BACKUP_SCHEDULER_ENABLED", "false")

from app import create_app  # noqa: E402

app = create_app()
