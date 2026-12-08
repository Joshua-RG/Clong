"""Interfaz gráfica de escritorio construida con PySide6."""

from src.ui.main_window import MainWindow, load_stylesheet
from src.ui.songs_view import SongsView, create_default_song, create_example_song

__all__ = [
    "MainWindow",
    "SongsView",
    "create_default_song",
    "create_example_song",
    "load_stylesheet",
]
