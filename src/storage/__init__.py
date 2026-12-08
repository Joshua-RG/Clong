"""Persistencia local de canciones, intervalos y preferencias en JSON."""

from src.storage.repository import (
    SCHEMA_VERSION,
    AppData,
    JsonRepository,
    StorageError,
)

__all__ = [
    "AppData",
    "JsonRepository",
    "SCHEMA_VERSION",
    "StorageError",
]
