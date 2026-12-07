"""Punto de entrada principal de Clong.

En esta fase inicial verifica el entorno y muestra las rutas resueltas.
En el Commit 8 se conectará el arranque de la ventana gráfica PySide6.
"""

from __future__ import annotations

from src import __app_name__, __version__
from src.core.paths import (
    get_app_dir,
    get_data_file_path,
    get_resource_dir,
    is_frozen,
)


def main() -> int:
    mode = "Ejecutable (PyInstaller)" if is_frozen() else "Desarrollo (fuente)"
    print(f"{__app_name__} v{__version__}")
    print(f"Modo de ejecución : {mode}")
    print(f"Carpeta de app    : {get_app_dir()}")
    print(f"Carpeta de assets : {get_resource_dir()}")
    print(f"Archivo de datos  : {get_data_file_path()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
