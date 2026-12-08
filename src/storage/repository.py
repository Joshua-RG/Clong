"""Persistencia local atómica en JSON para canciones, intervalos y preferencias."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import json
import os
from pathlib import Path
import tempfile
from typing import Any

from src.core.models import AppSettings, Song
from src.core.paths import get_data_file_path

SCHEMA_VERSION: int = 1


class StorageError(RuntimeError):
    """Error al leer, validar o escribir el archivo local de datos de Clong."""


@dataclass
class AppData:
    """Contenedor raíz serializado en `clong_data.json`."""

    songs: list[Song] = field(default_factory=list)
    settings: AppSettings = field(default_factory=AppSettings)
    schema_version: int = SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "settings": self.settings.to_dict(),
            "songs": [song.to_dict() for song in self.songs],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppData:
        if not isinstance(data, dict):
            raise ValueError("El archivo de datos debe contener un objeto JSON en la raíz.")

        raw_version = data.get("schema_version", SCHEMA_VERSION)
        if not isinstance(raw_version, int) or raw_version < 1:
            raise ValueError(f"schema_version inválido: {raw_version!r}.")

        raw_settings = data.get("settings")
        settings = (
            AppSettings.from_dict(raw_settings)
            if isinstance(raw_settings, dict)
            else AppSettings()
        )

        raw_songs = data.get("songs", [])
        if not isinstance(raw_songs, list):
            raise ValueError("El campo 'songs' debe ser una lista.")
        songs = [Song.from_dict(item) for item in raw_songs]

        return cls(
            songs=songs,
            settings=settings,
            schema_version=raw_version,
        )


class JsonRepository:
    """Repositorio local respaldado por un archivo JSON con escritura atómica."""

    def __init__(self, path: Path | None = None) -> None:
        self._path: Path = Path(path) if path is not None else get_data_file_path()

    @property
    def path(self) -> Path:
        return self._path

    def exists(self) -> bool:
        return self._path.exists()

    def load(self) -> AppData:
        """Carga `clong_data.json`. Si no existe aún, retorna un `AppData` vacío por defecto."""
        if not self._path.exists():
            return AppData()

        try:
            raw_text = self._path.read_text(encoding="utf-8")
            payload = json.loads(raw_text)
            return AppData.from_dict(payload)
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
            raise StorageError(
                f"No se pudo leer el archivo de datos '{self._path}': {exc}"
            ) from exc

    def load_safe(self) -> tuple[AppData, Path | None]:
        """Carga los datos o respalda un archivo corrupto para evitar pérdida de información.

        Retorna `(app_data, backup_path)`, donde `backup_path` es `None` si la carga fue normal.
        """
        try:
            return self.load(), None
        except StorageError:
            backup_path = self._backup_corrupt_file()
            return AppData(), backup_path

    def save(self, data: AppData) -> None:
        """Guarda `AppData` de forma atómica (archivo temporal + fsync + os.replace)."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        serialized = json.dumps(data.to_dict(), indent=2, ensure_ascii=False) + "\n"

        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self._path.parent,
                prefix=f".{self._path.stem}.",
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                tmp_path = Path(tmp_file.name)
                tmp_file.write(serialized)
                tmp_file.flush()
                os.fsync(tmp_file.fileno())

            os.replace(tmp_path, self._path)
            tmp_path = None
        except OSError as exc:
            raise StorageError(
                f"No se pudo guardar el archivo de datos '{self._path}': {exc}"
            ) from exc
        finally:
            if tmp_path is not None and tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass

    def save_settings(self, settings: AppSettings) -> AppData:
        """Actualiza y persiste únicamente las preferencias del usuario."""
        data = self.load()
        data.settings = settings
        self.save(data)
        return data

    def upsert_song(self, song: Song) -> AppData:
        """Inserta una canción nueva o reemplaza la existente con el mismo `id`."""
        data = self.load()
        for idx, existing in enumerate(data.songs):
            if existing.id == song.id:
                data.songs[idx] = song
                self.save(data)
                return data
        data.songs.append(song)
        self.save(data)
        return data

    def delete_song(self, song_id: str) -> AppData:
        """Elimina la canción con el `id` indicado y persiste el cambio."""
        data = self.load()
        data.songs = [s for s in data.songs if s.id != song_id]
        self.save(data)
        return data

    def get_song(self, song_id: str) -> Song | None:
        """Busca una canción por `id` en el repositorio."""
        data = self.load()
        for song in data.songs:
            if song.id == song_id:
                return song
        return None

    def _backup_corrupt_file(self) -> Path | None:
        if not self._path.exists():
            return None
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = self._path.with_name(
            f"{self._path.stem}.corrupt.{timestamp}{self._path.suffix}"
        )
        try:
            os.replace(self._path, backup_path)
            return backup_path
        except OSError:
            return None
