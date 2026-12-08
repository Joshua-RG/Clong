"""Pruebas headless para reproducción sincronizada, pulsos visuales y atajos Espacio/Esc."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication
import pytest

from src.audio.engine import MetronomeEngine, PlaybackState
from src.core.models import IntervalBlock, Song, Timbre
from src.core.music import TimeSignature
from src.storage.repository import JsonRepository
from src.ui.main_window import MainWindow


class _DummyStream:
    def __init__(self, **_kwargs: Any) -> None:
        self.started = False
        self.stopped = False
        self.closed = False

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True

    def close(self) -> None:
        self.closed = True


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    existing = QApplication.instance()
    if existing is not None:
        assert isinstance(existing, QApplication)
        return existing
    return QApplication([])


def _two_block_song() -> Song:
    return Song(
        name="Práctica en vivo",
        blocks=[
            IntervalBlock(
                label="Intro",
                measures=1,
                time_signature=TimeSignature(4, 4),
                bpm=120.0,
            ),  # 2.0 s = 88,200 muestras
            IntervalBlock(
                label="Vals",
                measures=1,
                time_signature=TimeSignature(3, 4),
                bpm=120.0,
            ),  # 1.5 s = 66,150 muestras
        ],
    )


def test_live_playback_panel_sync_block_highlighting_and_settings(
    qapp: QApplication, tmp_path: Path
) -> None:
    repo = JsonRepository(tmp_path / "clong_data.json")
    engine = MetronomeEngine(stream_factory=lambda **kw: _DummyStream(**kw))
    win = MainWindow(repository=repo, engine=engine)

    try:
        song = _two_block_song()
        win.create_song(song)
        editor = win.editor_view
        panel = editor.playback_panel

        # Cambiar timbre, volumen y count-in desde controles -> aplica en vivo y persiste.
        mech_idx = panel._timbre_combo.findData(Timbre.MECHANICAL.value)
        panel._timbre_combo.setCurrentIndex(mech_idx)
        panel._volume_slider.setValue(65)
        panel._count_in_spin.setValue(1)

        assert engine.snapshot().timbre == Timbre.MECHANICAL
        assert engine.snapshot().volume == pytest.approx(0.65)
        persisted_settings = repo.load().settings
        assert persisted_settings.timbre == Timbre.MECHANICAL
        assert persisted_settings.volume == pytest.approx(0.65)
        assert persisted_settings.count_in_measures == 1

        # Iniciar desde bloque 0 con 1 compás de count-in (88,200 muestras).
        win.play_from_block(0)
        assert engine.snapshot().state == PlaybackState.PLAYING

        # Avanzar a mitad del pulso 1 del count-in.
        engine.render_frames(512)
        win.sync_playback_ui()
        assert panel.beat_indicator.is_count_in is True
        assert panel.beat_indicator.active_beat == 1
        assert "Conteo" in panel._measure_label.text()
        assert editor.playing_block_index == 0

        # Avanzar hasta el bloque 1 ("Vals", comienza en 88,200 + 88,200 = 176,400).
        while engine.snapshot().sample_index < 177_000:
            engine.render_frames(1024)
        win.sync_playback_ui()

        assert panel.beat_indicator.is_count_in is False
        assert panel.beat_indicator.beats_per_measure == 3
        assert panel._block_label.text() == "Vals"
        assert "3/4 · 120 BPM" == panel._tempo_label.text()
        assert editor.playing_block_index == 1
        assert bool(editor.block_cards[1].property("playingBlock")) is True
        assert bool(editor.block_cards[0].property("playingBlock")) is False

        # Reproducir directamente desde el bloque 1 mediante su botón ▶.
        editor.block_cards[1]._play_btn.click()
        engine.render_frames(512)
        win.sync_playback_ui()
        assert editor.playing_block_index == 1
        assert panel.beat_indicator.is_count_in is True
        assert panel._block_label.text() == "Vals"

        # Stop limpia resaltado y detiene el timer.
        win.stop_playback()
        assert engine.snapshot().state == PlaybackState.STOPPED
        assert editor.playing_block_index is None
        assert bool(editor.block_cards[1].property("playingBlock")) is False
    finally:
        win.close()


def test_keyboard_shortcuts_space_and_esc_respect_text_inputs(
    qapp: QApplication, tmp_path: Path
) -> None:
    repo = JsonRepository(tmp_path / "clong_data.json")
    engine = MetronomeEngine(stream_factory=lambda **kw: _DummyStream(**kw))
    win = MainWindow(repository=repo, engine=engine)
    win.show()

    try:
        win.create_song(_two_block_song())
        qapp.processEvents()

        # Asegurar foco fuera de QLineEdit -> Espacio inicia reproducción.
        win.editor_view.playback_panel._play_pause_btn.setFocus()
        qapp.processEvents()

        space_evt = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier, " ")
        assert win.eventFilter(win, space_evt) is True
        assert engine.snapshot().state == PlaybackState.PLAYING

        # Espacio de nuevo -> Pausa.
        space_evt2 = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier, " ")
        assert win.eventFilter(win, space_evt2) is True
        assert engine.snapshot().state == PlaybackState.PAUSED

        # Esc -> Detiene completamente.
        esc_evt = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)
        assert win.eventFilter(win, esc_evt) is True
        assert engine.snapshot().state == PlaybackState.STOPPED

        # Si el usuario está escribiendo en un QLineEdit, Espacio NO debe disparar Play.
        label_input = win.editor_view.block_cards[0]._label_input
        label_input.setFocus()
        qapp.processEvents()
        if QApplication.focusWidget() is label_input:
            space_in_text = QKeyEvent(
                QEvent.Type.KeyPress, Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier, " "
            )
            assert win.eventFilter(label_input, space_in_text) is False
            assert engine.snapshot().state == PlaybackState.STOPPED
    finally:
        win.close()
