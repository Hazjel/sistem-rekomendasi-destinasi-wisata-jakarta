"""Vercel entrypoint for the FastAPI backend.

Keeping the entrypoint at the repository root lets Vercel expose the FastAPI
routes exactly as they are declared (for example, ``/health`` and ``/venues``)
without a catch-all rewrite that changes the ASGI request path.
"""
import os
import sys


ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

# config.py and the serving layer use paths relative to the repository root.
os.chdir(ROOT)

from src.api.api import app  # noqa: E402,F401
