"""Pruebas unitarias para la resolución de rutas (desarrollo y PyInstaller)."""

from __future__ import annotations

from pathlib import Path
import sys

from src.core import paths


def test_source_mode_resolves_project_root(monkeypatch) -> None:
    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.delattr(sys, "_MEIPASS", raising=False)

    expected_root = Path(__file__).resolve().parents[1]

    assert paths.is_frozen() is False
    assert paths.get_app_dir() == expected_root
    assert paths.get_resource_dir() == expected_root
    assert paths.get_data_file_path() == expected_root / "clong_data.json"
    assert paths.get_resource_path("src", "ui", "styles.qss") == (
        expected_root / "src" / "ui" / "styles.qss"
    )


def test_frozen_mode_keeps_data_next_to_exe_and_outside_meipass(
    monkeypatch, tmp_path: Path
) -> None:
    exe_dir = tmp_path / "portable_clong"
    meipass_dir = tmp_path / "temp_meipass"
    exe_dir.mkdir()
    meipass_dir.mkdir()
    fake_exe = exe_dir / "Clong.exe"

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(fake_exe))
    monkeypatch.setattr(sys, "_MEIPASS", str(meipass_dir), raising=False)

    assert paths.is_frozen() is True
    assert paths.get_app_dir() == exe_dir.resolve()
    assert paths.get_data_file_path() == exe_dir.resolve() / "clong_data.json"
    assert paths.get_data_file_path().parent != meipass_dir.resolve()

    assert paths.get_resource_dir() == meipass_dir.resolve()
    assert paths.get_resource_path("src", "ui", "styles.qss") == (
        meipass_dir.resolve() / "src" / "ui" / "styles.qss"
    )


def test_frozen_mode_without_meipass_falls_back_to_app_dir(
    monkeypatch, tmp_path: Path
) -> None:
    exe_dir = tmp_path / "onedir_clong"
    exe_dir.mkdir()
    fake_exe = exe_dir / "Clong.exe"

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(fake_exe))
    monkeypatch.delattr(sys, "_MEIPASS", raising=False)

    assert paths.get_app_dir() == exe_dir.resolve()
    assert paths.get_resource_dir() == exe_dir.resolve()
