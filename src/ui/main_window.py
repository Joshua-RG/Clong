"""Ventana principal de Clong: sidebar, vistas, motor de audio y atajos de teclado."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtGui import QCloseEvent, QKeyEvent
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QWidget,
)

from src import __app_name__
from src.audio.engine import MetronomeEngine, PlaybackState
from src.core.models import Song, Timbre
from src.core.paths import get_resource_path
from src.storage.repository import AppData, JsonRepository
from src.ui.editor_view import EditorView
from src.ui.icons import make_app_icon
from src.ui.songs_view import SongsView
from src.ui.widgets.sidebar import VIEW_EDITOR, VIEW_SONGS, CollapsibleSidebar

UI_SYNC_INTERVAL_MS: int = 16  # ~60 Hz únicamente para pintura visual (nunca dispara audio)


def load_stylesheet() -> str:
    """Carga la hoja de estilos QSS compatible con desarrollo y PyInstaller."""
    qss_path = get_resource_path("src", "ui", "styles.qss")
    return qss_path.read_text(encoding="utf-8")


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

        # Timer visual ligero (~60 Hz) que corre únicamente mientras hay reproducción activa.
        self._sync_timer = QTimer(self)
        self._sync_timer.setInterval(UI_SYNC_INTERVAL_MS)
        self._sync_timer.timeout.connect(self.sync_playback_ui)

        self._configure_window()
        self._build_ui()
        self._refresh_views()

        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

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
    def editor_view(self) -> EditorView:
        return self._editor_view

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
        self.setMinimumSize(960, 660)
        self.resize(1180, 760)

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

        self._editor_view = EditorView(
            settings=self._app_data.settings,
            parent=self._stack,
        )
        self._editor_view.song_changed.connect(self._on_active_song_edited)
        self._editor_view.play_from_block_requested.connect(self.play_from_block)
        self._editor_view.go_to_songs_requested.connect(
            lambda: self.switch_view(VIEW_SONGS)
        )

        panel = self._editor_view.playback_panel
        panel.play_pause_requested.connect(self.toggle_play_pause)
        panel.stop_requested.connect(self.stop_playback)
        panel.timbre_changed.connect(self.set_timbre)
        panel.volume_changed.connect(self.set_volume)
        panel.count_in_changed.connect(self.set_count_in_measures)

        self._view_indices[VIEW_SONGS] = self._stack.addWidget(self._songs_view)
        self._view_indices[VIEW_EDITOR] = self._stack.addWidget(self._editor_view)

        layout.addWidget(self._sidebar)
        layout.addWidget(self._stack, 1)

        self.switch_view(VIEW_SONGS)

    def _refresh_views(self) -> None:
        self._songs_view.set_songs(self._app_data.songs, self._active_song_id)
        self._editor_view.set_song(self.active_song)

    def switch_view(self, view_id: str) -> None:
        """Cambia la vista activa en el contenedor principal."""
        if view_id not in self._view_indices:
            return
        self._stack.setCurrentIndex(self._view_indices[view_id])
        self._sidebar.set_active_view(view_id)

    # --- Gestión de canciones ---

    def open_song(self, song_id: str) -> None:
        """Selecciona una canción y navega a la vista Editor y Reproductor."""
        if not any(s.id == song_id for s in self._app_data.songs):
            return
        if self._active_song_id != song_id:
            self.stop_playback()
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
            self.stop_playback()
            self._active_song_id = (
                self._app_data.songs[0].id if self._app_data.songs else None
            )

        self._repository.save(self._app_data)
        self._refresh_views()

    def _on_active_song_edited(self, _song: Song) -> None:
        """Persiste cambios de bloques; detiene reproducción si estaba activa para evitar desfase."""
        if self._engine.snapshot().state != PlaybackState.STOPPED:
            self.stop_playback()
        self._repository.save(self._app_data)
        self._songs_view.set_songs(self._app_data.songs, self._active_song_id)

    # --- Control de reproducción y preferencias en vivo ---

    def play_from_block(self, block_index: int = 0) -> None:
        """Inicia la reproducción desde el bloque indicado respetando el count-in configurado."""
        song = self.active_song
        if song is None or not song.blocks:
            return

        try:
            self._engine.play(
                song,
                start_block_index=block_index,
                count_in_measures=self._app_data.settings.count_in_measures,
            )
        except Exception as exc:
            self._show_audio_error(exc)
            return

        if not self._sync_timer.isActive():
            self._sync_timer.start()
        self.sync_playback_ui()

    def toggle_play_pause(self) -> None:
        """Alterna Play / Pausa / Reanudar sobre la canción activa."""
        song = self.active_song
        if song is None or not song.blocks:
            return

        try:
            self._engine.toggle_play_pause(
                song,
                start_block_index=0,
                count_in_measures=self._app_data.settings.count_in_measures,
            )
        except Exception as exc:
            self._show_audio_error(exc)
            return

        snap = self._engine.snapshot()
        if snap.state == PlaybackState.PLAYING:
            if not self._sync_timer.isActive():
                self._sync_timer.start()
        else:
            self._sync_timer.stop()
        self._editor_view.update_playback(snap)

    def stop_playback(self) -> None:
        """Detiene la reproducción y limpia el indicador visual y el resaltado de bloque."""
        self._sync_timer.stop()
        self._engine.stop()
        self._editor_view.update_playback(self._engine.snapshot())

    def sync_playback_ui(self) -> None:
        """Consulta el reloj del motor y actualiza el panel visual (sin bloquear audio)."""
        snap = self._engine.snapshot()
        self._editor_view.update_playback(snap)
        if snap.state != PlaybackState.PLAYING:
            self._sync_timer.stop()

    def set_timbre(self, timbre: Timbre) -> None:
        """Cambia el timbre en vivo y lo persiste en clong_data.json."""
        self._engine.set_timbre(timbre)
        self._app_data.settings.timbre = timbre
        self._repository.save(self._app_data)

    def set_volume(self, volume: float) -> None:
        """Actualiza el volumen maestro en vivo y lo persiste."""
        self._engine.set_volume(volume)
        self._app_data.settings.volume = volume
        self._repository.save(self._app_data)

    def set_count_in_measures(self, measures: int) -> None:
        """Actualiza los compases de count-in y los persiste."""
        self._app_data.settings.count_in_measures = max(0, int(measures))
        self._repository.save(self._app_data)

    def _on_sidebar_collapsed_changed(self, collapsed: bool) -> None:
        self._app_data.settings.sidebar_collapsed = collapsed
        self._repository.save(self._app_data)

    def _show_audio_error(self, exc: Exception) -> None:
        self._sync_timer.stop()
        QMessageBox.warning(
            self,
            "Error de audio",
            f"No se pudo iniciar la reproducción de audio.\n\nDetalle: {exc}",
        )

    # --- Atajos globales Espacio (Play/Pausa) y Esc (Stop) ---

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.KeyPress and isinstance(event, QKeyEvent):
            # Nunca interceptar teclas cuando hay un diálogo modal abierto.
            if QApplication.activeModalWidget() is None and self._belongs_to_window(watched):
                key = event.key()
                focus = QApplication.focusWidget()

                if key == Qt.Key.Key_Space:
                    # Respetar la barra espaciadora al escribir en campos de texto.
                    if (
                        not isinstance(focus, QLineEdit)
                        and self.active_view == VIEW_EDITOR
                        and self.active_song is not None
                        and not event.isAutoRepeat()
                    ):
                        self.toggle_play_pause()
                        return True

                elif key == Qt.Key.Key_Escape:
                    if isinstance(focus, QLineEdit):
                        focus.clearFocus()
                    if self._engine.snapshot().state != PlaybackState.STOPPED:
                        self.stop_playback()
                        return True

        return super().eventFilter(watched, event)

    def _belongs_to_window(self, obj: QObject) -> bool:
        if obj is self:
            return True
        if isinstance(obj, QWidget):
            return obj.window() is self
        return False

    def closeEvent(self, event: QCloseEvent) -> None:
        self._sync_timer.stop()
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)
        self._engine.close()
        super().closeEvent(event)
