"""Vercel serverless entrypoint — wraps the Flask app for serverless Python.
Vercel detects api/index.py and serves it as a WSGI-compatible function.
"""
import sys
from pathlib import Path

# Ensure repo root is importable when Vercel runs the function.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402

app = create_app()
