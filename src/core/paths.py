"""Resolución de rutas compatible con ejecución en desarrollo y PyInstaller.

Separación intencional de dos conceptos:
- Directorio de aplicación (`get_app_dir`): ubicación persistente y escribible
  para datos del usuario (como `clong_data.json`). En un ejecutable PyInstaller
  apunta siempre a la carpeta de `sys.executable`, nunca a `_MEIPASS`.
- Directorio de recursos (`get_resource_dir`): ubicación de solo lectura para
  recursos empaquetados (como hojas de estilo QSS o iconos). En `--onefile`
  apunta a `sys._MEIPASS`; en desarrollo apunta a la raíz del proyecto.
"""

from __future__ import annotations

import sys
from pathlib import Path

DEFAULT_DATA_FILENAME = "clong_data.json"


def is_frozen() -> bool:
    """Indica si la aplicación corre empaquetada con PyInstaller."""
    return bool(getattr(sys, "frozen", False))


def get_app_dir() -> Path:
    """Devuelve la carpeta raíz persistente donde viven los datos del usuario."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def get_resource_dir() -> Path:
    """Devuelve la carpeta base para recursos estáticos de solo lectura."""
    meipass = getattr(sys, "_MEIPASS", None)
    if is_frozen() and meipass:
        return Path(meipass).resolve()
    return get_app_dir()


def get_resource_path(*relative_parts: str) -> Path:
    """Construye la ruta absoluta hacia un recurso empaquetado."""
    return get_resource_dir().joinpath(*relative_parts)


def get_data_file_path(filename: str = DEFAULT_DATA_FILENAME) -> Path:
    """Devuelve la ruta persistente del archivo JSON de datos de Clong."""
    return get_app_dir() / filename
