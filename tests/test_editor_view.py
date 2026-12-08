"""Pruebas headless para el editor de bloques de intervalos y cálculos en vivo."""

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


def test_editor_block_crud_reorder_and_live_calculations(
    qapp: QApplication, tmp_path: Path
) -> None:
    repo = JsonRepository(tmp_path / "clong_data.json")
    engine = MetronomeEngine(stream_factory=lambda **kw: _DummyStream(**kw))
    win = MainWindow(repository=repo, engine=engine)

    try:
        song = Song(
            name="Sonatina",
            blocks=[
                IntervalBlock(
                    label="Intro",
                    measures=5,
                    time_signature=TimeSignature(4, 4),
                    bpm=120.0,
                ),  # Comp. 1–5 (10s)
                IntervalBlock(
                    label="Tema A",
                    measures=5,
                    time_signature=TimeSignature(3, 4),
                    bpm=90.0,
                ),  # Comp. 6–10 (10s)
            ],
        )
        win.create_song(song)
        editor = win.editor_view

        cards = editor.block_cards
        assert len(cards) == 2
        assert cards[0]._range_badge.text() == "Comp. 1–5"
        assert cards[1]._range_badge.text() == "Comp. 6–10"
        assert editor._measures_pill.text() == "10 compases"
        assert editor._duration_pill.text() == "Duración 00:20"

        # 1. Edición en línea: cambiar compases del bloque 0 (5 -> 2) y pasarlo a 6/8.
        assert cards[0]._compound_container.isVisible() is False
        cards[0]._measures_spin.setValue(2)
        idx_6_8 = cards[0]._ts_combo.findData("6/8")
        cards[0]._ts_combo.setCurrentIndex(idx_6_8)

        assert cards[0]._compound_container.isHidden() is False
        assert cards[0]._range_badge.text() == "Comp. 1–2"
        assert cards[1]._range_badge.text() == "Comp. 3–7"
        assert editor._measures_pill.text() == "7 compases"

        # Cambiar unidad compuesta a Corchea y subdivisión a Corcheas.
        eighth_unit_idx = cards[0]._compound_combo.findData(CompoundBpmUnit.EIGHTH.value)
        cards[0]._compound_combo.setCurrentIndex(eighth_unit_idx)
        eighth_sub_idx = cards[0]._sub_combo.findData(SubdivisionId.EIGHTH.value)
        cards[0]._sub_combo.setCurrentIndex(eighth_sub_idx)

        persisted = repo.get_song(song.id)
        assert persisted is not None
        assert persisted.blocks[0].time_signature == TimeSignature(6, 8)
        assert persisted.blocks[0].compound_bpm_unit == CompoundBpmUnit.EIGHTH
        assert persisted.blocks[0].subdivision == SubdivisionId.EIGHTH.value

        # 2. Agregar bloque -> hereda compás/BPM del último bloque.
        added = editor.add_block()
        assert added is not None
        assert len(editor.block_cards) == 3
        assert added.time_signature == TimeSignature(3, 4)
        assert added.bpm == 90.0

        # 3. Duplicar bloque 1.
        dup = editor.duplicate_block(song.blocks[1].id)
        assert dup is not None
        assert len(editor.block_cards) == 4

        # 4. Mover bloque arriba/abajo y reordenar (como tras drag-and-drop).
        first_id = song.blocks[0].id
        assert editor.move_block(first_id, +1) is True
        assert song.blocks[1].id == first_id

        reversed_ids = [b.id for b in reversed(song.blocks)]
        assert editor.reorder_blocks(reversed_ids) is True
        assert [b.id for b in repo.get_song(song.id).blocks] == reversed_ids

        # 5. Eliminar bloques hasta quedar con 1 (no permite borrar el último).
        while len(song.blocks) > 1:
            assert editor.delete_block(song.blocks[-1].id) is True
        assert editor.delete_block(song.blocks[0].id) is False
        assert len(repo.get_song(song.id).blocks) == 1
    finally:
        win.close()
