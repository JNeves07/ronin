"""Entrypoint serverless da Vercel para o Swarmurai."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from mangum import Mangum

from app.main import app

handler = Mangum(app, lifespan="off")
__all__ = ["app", "handler"]
