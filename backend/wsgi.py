"""WSGI entry point.

Development:  flask --app wsgi run --debug
Production:   waitress-serve --port=8000 wsgi:app
"""
import os

# Vercel Functions have a read-only deployment filesystem. Runtime scratch data
# belongs in /tmp; this branch does not affect Render or container deployments.
if os.getenv("VERCEL") == "1":
    # Vercel is always a production deployment for this Flask API. If FLASK_ENV
    # was omitted, avoid silently starting with DevelopmentConfig and SQLite.
    os.environ.setdefault("FLASK_ENV", "production")
    os.environ.setdefault("FLASK_INSTANCE_PATH", "/tmp/factorpro-instance")
    os.environ.setdefault("UPLOAD_FOLDER", "/tmp/factorpro-uploads")
    os.environ.setdefault("BACKUP_FOLDER", "/tmp/factorpro-backups")
    os.environ.setdefault("BACKUP_SCHEDULER_ENABLED", "false")

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
