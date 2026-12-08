"""Punto de entrada principal de Clong (aplicación de escritorio PySide6)."""

from __future__ import annotations

import ctypes
import sys

from src import __app_name__, __version__
from src.core.paths import (
    get_app_dir,
    get_data_file_path,
    get_resource_dir,
    is_frozen,
)

WINDOWS_APP_USER_MODEL_ID = "Clong.Metronome.App.1"


def _set_windows_app_id() -> None:
    """Asigna AppUserModelID explícito en Windows para mostrar el icono propio en la barra de tareas."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            WINDOWS_APP_USER_MODEL_ID
        )
    except Exception:
        pass


def _print_runtime_info() -> None:
    mode = "Ejecutable (PyInstaller)" if is_frozen() else "Desarrollo (fuente)"
    print(f"{__app_name__} v{__version__}")
    print(f"Modo de ejecución : {mode}")
    print(f"Carpeta de app    : {get_app_dir()}")
    print(f"Carpeta de assets : {get_resource_dir()}")
    print(f"Archivo de datos  : {get_data_file_path()}")


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if "--info" in args:
        _print_runtime_info()
        return 0

    _set_windows_app_id()

    from PySide6.QtWidgets import QApplication

    from src.ui.icons import make_app_icon
    from src.ui.main_window import MainWindow, load_stylesheet

    app = QApplication(sys.argv)
    app.setApplicationName(__app_name__)
    app.setApplicationVersion(__version__)
    app.setWindowIcon(make_app_icon())
    app.setStyleSheet(load_stylesheet())

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
