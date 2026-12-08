"""Ventana principal de Clong en modo oscuro minimalista con barra lateral colapsable."""

from __future__ import annotations

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from src import __app_name__
from src.audio.engine import MetronomeEngine
from src.core.models import Song
from src.core.paths import get_resource_path
from src.storage.repository import AppData, JsonRepository
from src.ui.icons import make_app_icon
from src.ui.songs_view import SongsView
from src.ui.widgets.sidebar import VIEW_EDITOR, VIEW_SONGS, CollapsibleSidebar


def load_stylesheet() -> str:
    """Carga la hoja de estilos QSS compatible con desarrollo y PyInstaller."""
    qss_path = get_resource_path("src", "ui", "styles.qss")
    return qss_path.read_text(encoding="utf-8")


class _EditorPlaceholderView(QWidget):
    """Vista temporal del Editor y Reproductor que se implementará en los Commits 10 y 11."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(16)

        header = QVBoxLayout()
        header.setSpacing(4)
        self._title_label = QLabel("Editor y Reproductor", self)
        self._title_label.setObjectName("ViewTitle")
        self._subtitle_label = QLabel(
            "Programa bloques de intervalos y practica en tiempo real sin drift.", self
        )
        self._subtitle_label.setObjectName("ViewSubtitle")
        header.addWidget(self._title_label)
        header.addWidget(self._subtitle_label)
        layout.addLayout(header)

        card = QFrame(self)
        card.setObjectName("Card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 18, 20, 18)
        card_layout.setSpacing(10)

        badge_label = QLabel("PRÓXIMO: COMMITS 10–11", card)
        badge_label.setObjectName("AccentBadge")
        badge_row = QHBoxLayout()
        badge_row.setContentsMargins(0, 0, 0, 0)
        badge_row.addWidget(badge_label)
        badge_row.addStretch(1)

        self._detail_label = QLabel("", card)
        self._detail_label.setObjectName("MutedText")
        self._detail_label.setWordWrap(True)

        card_layout.addLayout(badge_row)
        card_layout.addWidget(self._detail_label)
        layout.addWidget(card)
        layout.addStretch(1)

    def update_summary(self, song: Song | None, engine_info: str) -> None:
        if song is None:
            self._title_label.setText("Editor y Reproductor")
            self._detail_label.setText(
                f"Ninguna canción abierta todavía. Crea o abre una desde la vista Canciones.\n\n{engine_info}"
            )
            return

        self._title_label.setText(f"Editor — {song.name}")
        self._detail_label.setText(
            f"Canción activa: {song.name} · {len(song.blocks)} bloque(s) · "
            f"{song.total_measures} compases · Duración {song.format_duration()}.\n\n"
            f"{engine_info}\n\n"
            "En el Commit 10 se incorporarán las tarjetas editables de intervalos y en el "
            "Commit 11 el reproductor sincronizado con indicador visual de pulsos."
        )


class MainWindow(QMainWindow):
    """Ventana única de Clong que integra sidebar, vistas, repositorio y motor de audio."""

    def __init__(
        self,
        *,
        repository: JsonRepository | None = None,
        engine: MetronomeEngine | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._repository = repository or JsonRepository()
        self._app_data, self._corrupt_backup = self._repository.load_safe()

        settings = self._app_data.settings
        self._engine = engine or MetronomeEngine(
            timbre=settings.timbre,
            volume=settings.volume,
        )

        self._active_song_id: str | None = (
            self._app_data.songs[0].id if self._app_data.songs else None
        )
        self._view_indices: dict[str, int] = {}

        self._configure_window()
        self._build_ui()
        self._refresh_views()

    @property
    def repository(self) -> JsonRepository:
        return self._repository

    @property
    def app_data(self) -> AppData:
        return self._app_data

    @property
    def engine(self) -> MetronomeEngine:
        return self._engine

    @property
    def sidebar(self) -> CollapsibleSidebar:
        return self._sidebar

    @property
    def songs_view(self) -> SongsView:
        return self._songs_view

    @property
    def active_song_id(self) -> str | None:
        return self._active_song_id

    @property
    def active_song(self) -> Song | None:
        if self._active_song_id is None:
            return None
        for song in self._app_data.songs:
            if song.id == self._active_song_id:
                return song
        return None

    @property
    def active_view(self) -> str:
        current_idx = self._stack.currentIndex()
        for view_id, idx in self._view_indices.items():
            if idx == current_idx:
                return view_id
        return VIEW_SONGS

    def _configure_window(self) -> None:
        self.setWindowTitle(f"{__app_name__} — Metrónomo Programable")
        self.setWindowIcon(make_app_icon())
        self.setMinimumSize(920, 620)
        self.resize(1120, 720)

    def _build_ui(self) -> None:
        root = QWidget(self)
        root.setObjectName("RootContainer")
        self.setCentralWidget(root)

        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._sidebar = CollapsibleSidebar(
            collapsed=self._app_data.settings.sidebar_collapsed,
            parent=root,
        )
        self._sidebar.view_selected.connect(self.switch_view)
        self._sidebar.collapsed_changed.connect(self._on_sidebar_collapsed_changed)

        self._stack = QStackedWidget(root)
        self._stack.setObjectName("ContentStack")

        self._songs_view = SongsView(parent=self._stack)
        self._songs_view.song_opened.connect(self.open_song)
        self._songs_view.song_created.connect(self.create_song)
        self._songs_view.song_renamed.connect(self.rename_song)
        self._songs_view.song_duplicated.connect(self.duplicate_song)
        self._songs_view.song_deleted.connect(self.delete_song)

        self._editor_view = _EditorPlaceholderView(parent=self._stack)

        self._view_indices[VIEW_SONGS] = self._stack.addWidget(self._songs_view)
        self._view_indices[VIEW_EDITOR] = self._stack.addWidget(self._editor_view)

        layout.addWidget(self._sidebar)
        layout.addWidget(self._stack, 1)

        self.switch_view(VIEW_SONGS)

    def _refresh_views(self) -> None:
        self._songs_view.set_songs(self._app_data.songs, self._active_song_id)
        settings = self._app_data.settings
        engine_info = (
            f"Motor de audio listo a {self._engine.sample_rate:,} Hz · "
            f"Timbre: {settings.timbre.display_name} · "
            f"Volumen: {int(round(settings.volume * 100))}% · "
            f"Count-in: {settings.count_in_measures} compás(es)."
        )
        self._editor_view.update_summary(self.active_song, engine_info)

    def switch_view(self, view_id: str) -> None:
        """Cambia la vista activa en el contenedor principal."""
        if view_id not in self._view_indices:
            return
        self._stack.setCurrentIndex(self._view_indices[view_id])
        self._sidebar.set_active_view(view_id)

    def open_song(self, song_id: str) -> None:
        """Selecciona una canción y navega a la vista Editor y Reproductor."""
        if not any(s.id == song_id for s in self._app_data.songs):
            return
        if self._active_song_id != song_id:
            self._engine.stop()
        self._active_song_id = song_id
        self._refresh_views()
        self.switch_view(VIEW_EDITOR)

    def create_song(self, song: Song, *, open_in_editor: bool = True) -> None:
        """Agrega y persiste una canción nueva."""
        self._app_data.songs.append(song)
        self._active_song_id = song.id
        self._repository.save(self._app_data)
        self._refresh_views()
        if open_in_editor:
            self.switch_view(VIEW_EDITOR)

    def rename_song(self, song_id: str, new_name: str) -> None:
        """Renombra una canción existente y persiste el cambio."""
        cleaned = new_name.strip()
        if not cleaned:
            return
        for song in self._app_data.songs:
            if song.id == song_id:
                song.name = cleaned
                self._repository.save(self._app_data)
                self._refresh_views()
                return

    def duplicate_song(self, song_id: str) -> Song | None:
        """Duplica una canción y la inserta justo debajo de la original."""
        for idx, song in enumerate(self._app_data.songs):
            if song.id == song_id:
                copy = song.duplicate()
                self._app_data.songs.insert(idx + 1, copy)
                self._repository.save(self._app_data)
                self._refresh_views()
                return copy
        return None

    def delete_song(self, song_id: str) -> None:
        """Elimina una canción y actualiza la selección activa si corresponde."""
        before = len(self._app_data.songs)
        self._app_data.songs = [s for s in self._app_data.songs if s.id != song_id]
        if len(self._app_data.songs) == before:
            return

        if self._active_song_id == song_id:
            self._engine.stop()
            self._active_song_id = (
                self._app_data.songs[0].id if self._app_data.songs else None
            )

        self._repository.save(self._app_data)
        self._refresh_views()

    def _on_sidebar_collapsed_changed(self, collapsed: bool) -> None:
        self._app_data.settings.sidebar_collapsed = collapsed
        self._repository.save(self._app_data)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._engine.close()
        super().closeEvent(event)
