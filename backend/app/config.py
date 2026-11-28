"""Configuración por variables de entorno."""

import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CARPETA_DATOS = Path(os.getenv("RUTA_VITAL_DATOS", RAIZ / "data"))
CARPETA_MODELOS = Path(os.getenv("RUTA_VITAL_MODELOS", RAIZ / "models"))

ORIGENES_POR_DEFECTO = "http://localhost:5173,http://127.0.0.1:5173"


def origenes_permitidos() -> list[str]:
    """ALLOWED_ORIGINS: lista separada por comas, por ejemplo
    'http://localhost:5173,https://ruta-vital.vercel.app'."""
    valor = os.getenv("ALLOWED_ORIGINS", ORIGENES_POR_DEFECTO)
    return [o.strip().rstrip("/") for o in valor.split(",") if o.strip()]


def regex_origenes() -> str | None:
    """ALLOWED_ORIGIN_REGEX (opcional): para las vistas previas de Vercel, por ejemplo
    'https://ruta-vital-.*\\.vercel\\.app'."""
    return os.getenv("ALLOWED_ORIGIN_REGEX") or None


AVISO = "Datos ficticios del reto. La herramienta sugiere; la decisión es del despachador."
VERSION = "1.0.0"
