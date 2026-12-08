"""Ventana principal de Clong en modo oscuro minimalista con barra lateral colapsable."""

from __future__ import annotations

from PySide6.QtCore import Qt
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
from src.core.paths import get_resource_path
from src.storage.repository import AppData, JsonRepository
from src.ui.icons import make_app_icon
from src.ui.widgets.sidebar import VIEW_EDITOR, VIEW_SONGS, CollapsibleSidebar


def load_stylesheet() -> str:
    """Carga la hoja de estilos QSS compatible con desarrollo y PyInstaller."""
    qss_path = get_resource_path("src", "ui", "styles.qss")
    return qss_path.read_text(encoding="utf-8")


class _PlaceholderView(QWidget):
    """Vista temporal limpia que será reemplazada en los Commits 9, 10 y 11."""

    def __init__(
        self,
        *,
        badge: str,
        title: str,
        subtitle: str,
        detail: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(16)

        header = QVBoxLayout()
        header.setSpacing(4)
        title_label = QLabel(title, self)
        title_label.setObjectName("ViewTitle")
        subtitle_label = QLabel(subtitle, self)
        subtitle_label.setObjectName("ViewSubtitle")
        header.addWidget(title_label)
        header.addWidget(subtitle_label)
        layout.addLayout(header)

        card = QFrame(self)
        card.setObjectName("Card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 18, 20, 18)
        card_layout.setSpacing(10)

        badge_label = QLabel(badge, card)
        badge_label.setObjectName("AccentBadge")
        badge_label.setSizePolicy(
            badge_label.sizePolicy().horizontalPolicy(),
            badge_label.sizePolicy().verticalPolicy(),
        )
        badge_row = QHBoxLayout()
        badge_row.setContentsMargins(0, 0, 0, 0)
        badge_row.addWidget(badge_label)
        badge_row.addStretch(1)

        detail_label = QLabel(detail, card)
        detail_label.setObjectName("MutedText")
        detail_label.setWordWrap(True)

        card_layout.addLayout(badge_row)
        card_layout.addWidget(detail_label)
        layout.addWidget(card)
        layout.addStretch(1)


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

        self._view_indices: dict[str, int] = {}
        self._configure_window()
        self._build_ui()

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

        settings = self._app_data.settings
        songs_count = len(self._app_data.songs)

        self._songs_view = _PlaceholderView(
            badge="PRÓXIMO: COMMIT 9",
            title="Canciones",
            subtitle="Gestiona tus partituras de piano con cambios de tempo y compás.",
            detail=(
                f"Canciones guardadas actualmente: {songs_count} "
                f"(archivo: {self._repository.path.name}). "
                "En el Commit 9 se conectará la lista interactiva para crear, abrir, "
                "renombrar, duplicar y eliminar canciones."
            ),
            parent=self._stack,
        )
        self._editor_view = _PlaceholderView(
            badge="PRÓXIMO: COMMITS 10–11",
            title="Editor y Reproductor",
            subtitle="Programa bloques de intervalos y practica en tiempo real sin drift.",
            detail=(
                f"Motor de audio listo a {self._engine.sample_rate:,} Hz · "
                f"Timbre: {settings.timbre.display_name} · "
                f"Volumen: {int(round(settings.volume * 100))}% · "
                f"Count-in: {settings.count_in_measures} compás(es). "
                "En los Commits 10 y 11 se añadirán las tarjetas editables de bloques, "
                "el indicador visual de pulsos y los atajos Espacio / Esc."
            ),
            parent=self._stack,
        )

        self._view_indices[VIEW_SONGS] = self._stack.addWidget(self._songs_view)
        self._view_indices[VIEW_EDITOR] = self._stack.addWidget(self._editor_view)

        layout.addWidget(self._sidebar)
        layout.addWidget(self._stack, 1)

        self.switch_view(VIEW_SONGS)

    def switch_view(self, view_id: str) -> None:
        """Cambia la vista activa en el contenedor principal."""
        if view_id not in self._view_indices:
            return
        self._stack.setCurrentIndex(self._view_indices[view_id])
        self._sidebar.set_active_view(view_id)

    def _on_sidebar_collapsed_changed(self, collapsed: bool) -> None:
        self._app_data.settings.sidebar_collapsed = collapsed
        self._repository.save(self._app_data)

    def closeEvent(self, event: QCloseEvent) -> None:
        self._engine.close()
        super().closeEvent(event)
