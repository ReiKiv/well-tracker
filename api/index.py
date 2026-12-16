"""Vercel serverless entrypoint — wraps the Flask app for serverless Python.
Vercel detects api/index.py and serves it as a WSGI-compatible function.
"""
import sys
from pathlib import Path

# Ensure repo root is importable when Vercel runs the function.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from werkzeug.middleware.dispatcher import DispatcherMiddleware

from app import create_app

app = create_app()

# Modern Vercel rewrites hit this function as /api/index (the destination path,
# not the browser's original URL). Strip that prefix so Flask sees the real
# route: / , /login , /meals , etc.
application = DispatcherMiddleware(app, {"/api/index": app})
