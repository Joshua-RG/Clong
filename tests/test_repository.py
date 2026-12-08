"""Pruebas unitarias para la persistencia local en JSON (clong_data.json)."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.core.models import AppSettings, IntervalBlock, Song, Timbre
from src.core.music import CompoundBpmUnit, SubdivisionId, TimeSignature
from src.core.paths import get_data_file_path
from src.storage.repository import SCHEMA_VERSION, AppData, JsonRepository, StorageError


def _make_sample_song(name: str = "Nocturno en Mi♭") -> Song:
    return Song(
        name=name,
        blocks=[
            IntervalBlock(
                label="Intro",
                measures=4,
                time_signature=TimeSignature(4, 4),
                bpm=88.0,
                subdivision=SubdivisionId.BEAT.value,
            ),
            IntervalBlock(
                label="Sección cantabile",
                measures=8,
                time_signature=TimeSignature(6, 8),
                bpm=56.0,
                subdivision=SubdivisionId.EIGHTH.value,
                compound_bpm_unit=CompoundBpmUnit.DOTTED_QUARTER,
            ),
        ],
    )


class TestJsonRepository:
    def test_default_path_uses_core_path_resolver(self) -> None:
        repo = JsonRepository()
        assert repo.path == get_data_file_path()
        assert repo.path.name == "clong_data.json"

    def test_load_missing_file_returns_empty_defaults(self, tmp_path: Path) -> None:
        repo = JsonRepository(tmp_path / "clong_data.json")
        assert repo.exists() is False

        data = repo.load()
        assert data.schema_version == SCHEMA_VERSION
        assert data.songs == []
        assert data.settings == AppSettings()

    def test_save_and_load_roundtrip_preserves_utf8_and_leaves_no_temp_files(
        self, tmp_path: Path
    ) -> None:
        target = tmp_path / "clong_data.json"
        repo = JsonRepository(target)

        song = _make_sample_song()
        settings = AppSettings(
            timbre=Timbre.MECHANICAL,
            volume=0.72,
            count_in_measures=2,
            sidebar_collapsed=True,
        )
        repo.save(AppData(songs=[song], settings=settings))

        assert target.exists()
        # No deben quedar archivos .tmp residuales tras la escritura atómica.
        assert [p.name for p in tmp_path.iterdir()] == ["clong_data.json"]
        # UTF-8 legible sin escapes ASCII innecesarios.
        raw_text = target.read_text(encoding="utf-8")
        assert "Nocturno en Mi♭" in raw_text
        assert "Sección cantabile" in raw_text

        loaded = repo.load()
        assert loaded.schema_version == SCHEMA_VERSION
        assert loaded.settings == settings
        assert loaded.songs == [song]

    def test_upsert_delete_and_save_settings(self, tmp_path: Path) -> None:
        repo = JsonRepository(tmp_path / "clong_data.json")
        s1 = _make_sample_song("Preludio")
        s2 = _make_sample_song("Fuga")

        repo.upsert_song(s1)
        repo.upsert_song(s2)
        assert [s.id for s in repo.load().songs] == [s1.id, s2.id]

        # Actualizar s1 en su lugar preservando el orden.
        s1_updated = Song(id=s1.id, name="Preludio en Do mayor", blocks=s1.blocks)
        repo.upsert_song(s1_updated)
        loaded_songs = repo.load().songs
        assert [s.name for s in loaded_songs] == ["Preludio en Do mayor", "Fuga"]
        assert repo.get_song(s1.id) == s1_updated
        assert repo.get_song("inexistente") is None

        # Guardar preferencias no borra las canciones existentes.
        new_settings = AppSettings(timbre=Timbre.DIGITAL, volume=0.5, count_in_measures=3)
        repo.save_settings(new_settings)
        after_settings = repo.load()
        assert after_settings.settings == new_settings
        assert len(after_settings.songs) == 2

        # Eliminar canción por ID.
        repo.delete_song(s1.id)
        assert [s.id for s in repo.load().songs] == [s2.id]

    def test_corrupt_json_raises_on_load_and_backs_up_on_load_safe(
        self, tmp_path: Path
    ) -> None:
        target = tmp_path / "clong_data.json"
        target.write_text("{json roto!!!", encoding="utf-8")
        repo = JsonRepository(target)

        with pytest.raises(StorageError):
            repo.load()

        recovered, backup_path = repo.load_safe()
        assert recovered.songs == []
        assert recovered.settings == AppSettings()
        assert backup_path is not None
        assert backup_path.exists()
        assert backup_path.read_text(encoding="utf-8") == "{json roto!!!"
        assert target.exists() is False
