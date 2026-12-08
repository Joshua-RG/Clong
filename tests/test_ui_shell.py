"""Pruebas unitarias de la ventana principal y barra lateral colapsable."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
import pytest

from src.audio.engine import MetronomeEngine
from src.storage.repository import JsonRepository
from src.ui.main_window import MainWindow, load_stylesheet
from src.ui.widgets.sidebar import (
    SIDEBAR_COLLAPSED_WIDTH,
    SIDEBAR_EXPANDED_WIDTH,
    VIEW_EDITOR,
    VIEW_SONGS,
)


class _DummyStream:
    def __init__(self, **_kwargs: Any) -> None:
        pass

    def start(self) -> None:
        pass

    def stop(self) -> None:
        pass

    def close(self) -> None:
        pass


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    existing = QApplication.instance()
    if existing is not None:
        assert isinstance(existing, QApplication)
        return existing
    return QApplication([])


def test_load_stylesheet_returns_dark_theme_qss() -> None:
    qss = load_stylesheet()
    assert "#0F1115" in qss
    assert "#E5A93B" in qss
    assert "QFrame#Sidebar" in qss


def test_app_icon_and_windows_ico_asset_exist(qapp: QApplication) -> None:
    from src.core.paths import get_app_dir
    from src.ui.icons import APP_ICON_SIZES, make_app_icon

    icon = make_app_icon()
    assert not icon.isNull()
    available_widths = {sz.width() for sz in icon.availableSizes()}
    assert set(APP_ICON_SIZES).issubset(available_widths)

    ico_path = get_app_dir() / "assets" / "clong.ico"
    assert ico_path.exists()
    raw = ico_path.read_bytes()
    # Cabecera estándar ICO: 0x0000 (reservado), 0x0001 (tipo ICO), N imágenes.
    assert raw[:4] == b"\x00\x00\x01\x00"
    assert int.from_bytes(raw[4:6], "little") == len(APP_ICON_SIZES)


def test_main_window_navigation_and_sidebar_persistence(
    qapp: QApplication, tmp_path: Path
) -> None:
    repo = JsonRepository(tmp_path / "clong_data.json")
    engine = MetronomeEngine(stream_factory=lambda **kw: _DummyStream(**kw))

    win = MainWindow(repository=repo, engine=engine)
    try:
        assert win.active_view == VIEW_SONGS
        assert win.sidebar.is_collapsed is False
        assert win.sidebar.minimumWidth() == SIDEBAR_EXPANDED_WIDTH

        # Navegar a Editor y Reproductor.
        win.switch_view(VIEW_EDITOR)
        assert win.active_view == VIEW_EDITOR

        # Colapsar sidebar y comprobar que se persiste en JSON.
        win.sidebar.set_collapsed(True, animate=False)
        assert win.sidebar.is_collapsed is True
        assert win.sidebar.minimumWidth() == SIDEBAR_COLLAPSED_WIDTH
        assert repo.load().settings.sidebar_collapsed is True
    finally:
        win.close()

    # Al abrir una nueva ventana con el mismo repositorio, restaura el estado colapsado.
    engine2 = MetronomeEngine(stream_factory=lambda **kw: _DummyStream(**kw))
    win2 = MainWindow(repository=repo, engine=engine2)
    try:
        assert win2.sidebar.is_collapsed is True
        assert win2.sidebar.minimumWidth() == SIDEBAR_COLLAPSED_WIDTH
    finally:
        win2.close()
