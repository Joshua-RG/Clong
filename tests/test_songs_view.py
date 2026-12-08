"""Pruebas headless para la vista de gestión de canciones (SongsView + MainWindow)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
import pytest

from src.audio.engine import MetronomeEngine
from src.core.models import IntervalBlock, Song
from src.core.music import CompoundBpmUnit, SubdivisionId, TimeSignature
from src.storage.repository import JsonRepository
from src.ui.main_window import MainWindow
from src.ui.songs_view import create_default_song
from src.ui.widgets.sidebar import VIEW_EDITOR, VIEW_SONGS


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


def test_songs_crud_navigation_and_persistence(
    qapp: QApplication, tmp_path: Path
) -> None:
    repo = JsonRepository(tmp_path / "clong_data.json")
    engine = MetronomeEngine(stream_factory=lambda **kw: _DummyStream(**kw))
    win = MainWindow(repository=repo, engine=engine)

    try:
        # Inicio vacío.
        assert win.active_view == VIEW_SONGS
        assert win.active_song is None
        assert win.songs_view.visible_song_ids == []

        # Crear canción multi-sección -> abre en Editor y persiste en JSON.
        study = Song(
            name="Estudio Op. 25",
            blocks=[
                IntervalBlock(label="Intro", measures=4, time_signature=TimeSignature(4, 4), bpm=96.0),
                IntervalBlock(
                    label="Tema",
                    measures=8,
                    time_signature=TimeSignature(6, 8),
                    bpm=66.0,
                    subdivision=SubdivisionId.EIGHTH.value,
                    compound_bpm_unit=CompoundBpmUnit.DOTTED_QUARTER,
                ),
            ],
        )
        assert study.total_measures == 12
        win.create_song(study)

        assert win.active_view == VIEW_EDITOR
        assert win.active_song_id == study.id
        assert win.songs_view.visible_song_ids == [study.id]
        assert len(repo.load().songs) == 1

        # Crear segunda canción sin cambiar de vista y buscar.
        win.switch_view(VIEW_SONGS)
        nocturne = create_default_song("Nocturno Op. 9")
        win.create_song(nocturne, open_in_editor=False)
        assert win.songs_view.visible_song_ids == [study.id, nocturne.id]

        win.songs_view.set_search_query("nocturno")
        assert win.songs_view.visible_song_ids == [nocturne.id]
        win.songs_view.set_search_query("")

        # Renombrar y duplicar.
        win.rename_song(nocturne.id, "Nocturno en Mi♭")
        assert repo.get_song(nocturne.id).name == "Nocturno en Mi♭"

        duplicated = win.duplicate_song(nocturne.id)
        assert duplicated is not None
        assert duplicated.name == "Nocturno en Mi♭ (copia)"
        assert len(win.app_data.songs) == 3

        # Abrir canción duplicada -> cambia al Editor.
        win.open_song(duplicated.id)
        assert win.active_view == VIEW_EDITOR
        assert win.active_song_id == duplicated.id

        # Eliminar canción activa -> reasigna activa y persiste.
        win.delete_song(duplicated.id)
        assert len(repo.load().songs) == 2
        assert win.active_song_id == study.id
    finally:
        win.close()
