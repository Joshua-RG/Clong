"""Vista de gestión de canciones guardadas (crear, abrir, renombrar, duplicar, eliminar)."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.core.models import IntervalBlock, Song
from src.core.music import CompoundBpmUnit, SubdivisionId, TimeSignature
from src.ui.icons import (
    make_duplicate_icon,
    make_edit_icon,
    make_play_icon,
    make_plus_icon,
    make_trash_icon,
)


def create_default_song(name: str) -> Song:
    """Crea una canción nueva con un bloque inicial 4/4 listo para practicar."""
    return Song(
        name=name,
        blocks=[
            IntervalBlock(
                label="Sección A",
                measures=4,
                time_signature=TimeSignature(4, 4),
                bpm=120.0,
                subdivision=SubdivisionId.BEAT.value,
            )
        ],
    )


def create_example_song() -> Song:
    """Crea una partitura de ejemplo con cambios de tempo, compás simple y compuesto."""
    return Song(
        name="Estudio de ejemplo (Piano)",
        blocks=[
            IntervalBlock(
                label="Intro",
                measures=4,
                time_signature=TimeSignature(4, 4),
                bpm=96.0,
                subdivision=SubdivisionId.BEAT.value,
            ),
            IntervalBlock(
                label="Tema A",
                measures=8,
                time_signature=TimeSignature(3, 4),
                bpm=120.0,
                subdivision=SubdivisionId.EIGHTH.value,
            ),
            IntervalBlock(
                label="Puente 6/8",
                measures=4,
                time_signature=TimeSignature(6, 8),
                bpm=66.0,
                subdivision=SubdivisionId.EIGHTH.value,
                compound_bpm_unit=CompoundBpmUnit.DOTTED_QUARTER,
            ),
            IntervalBlock(
                label="Coda",
                measures=4,
                time_signature=TimeSignature(4, 4),
                bpm=84.0,
                subdivision=SubdivisionId.BEAT.value,
            ),
        ],
    )


class _SongNameDialog(QDialog):
    """Diálogo oscuro compacto para crear o renombrar una canción."""

    def __init__(
        self,
        *,
        title: str,
        prompt: str,
        initial_text: str = "",
        confirm_label: str = "Guardar",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        label = QLabel(prompt, self)
        self._input = QLineEdit(self)
        self._input.setPlaceholderText("Ej. Nocturno Op. 9 n.º 2")
        self._input.setText(initial_text)
        self._input.selectAll()

        self._error_label = QLabel("", self)
        self._error_label.setStyleSheet("color: #E06C6C; font-size: 12px;")
        self._error_label.setVisible(False)

        buttons = QDialogButtonBox(self)
        cancel_btn = buttons.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        self._ok_btn = buttons.addButton(confirm_label, QDialogButtonBox.ButtonRole.AcceptRole)
        self._ok_btn.setProperty("variant", "primary")
        self._ok_btn.setDefault(True)

        cancel_btn.clicked.connect(self.reject)
        self._ok_btn.clicked.connect(self._on_accept)
        self._input.returnPressed.connect(self._on_accept)

        layout.addWidget(label)
        layout.addWidget(self._input)
        layout.addWidget(self._error_label)
        layout.addWidget(buttons)

    @property
    def song_name(self) -> str:
        return self._input.text().strip()

    def _on_accept(self) -> None:
        if not self.song_name:
            self._error_label.setText("Escribe un nombre para la canción.")
            self._error_label.setVisible(True)
            self._input.setFocus()
            return
        self.accept()


class SongCard(QFrame):
    """Tarjeta compacta para una canción guardada con resumen y acciones rápidas."""

    open_requested = Signal(str)
    rename_requested = Signal(str)
    duplicate_requested = Signal(str)
    delete_requested = Signal(str)

    def __init__(
        self,
        song: Song,
        *,
        is_active: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._song = song
        self.setObjectName("SongCard")
        self.setProperty("activeSong", is_active)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._build_ui(is_active=is_active)

    @property
    def song_id(self) -> str:
        return self._song.id

    def _build_ui(self, *, is_active: bool) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(16, 14, 14, 14)
        root.setSpacing(14)

        # Columna izquierda: título + métricas resumidas.
        info_col = QVBoxLayout()
        info_col.setSpacing(6)

        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(8)

        title_label = QLabel(self._song.name, self)
        title_label.setObjectName("SongCardTitle")
        title_row.addWidget(title_label)

        if is_active:
            active_badge = QLabel("ABIERTA", self)
            active_badge.setObjectName("AccentBadge")
            title_row.addWidget(active_badge)

        title_row.addStretch(1)
        info_col.addLayout(title_row)

        pills_row = QHBoxLayout()
        pills_row.setContentsMargins(0, 0, 0, 0)
        pills_row.setSpacing(6)

        blocks_count = len(self._song.blocks)
        blocks_text = "1 bloque" if blocks_count == 1 else f"{blocks_count} bloques"
        measures_count = self._song.total_measures
        measures_text = "1 compás" if measures_count == 1 else f"{measures_count} compases"

        pills = [
            blocks_text,
            measures_text,
            f"Duración {self._song.format_duration()}",
        ]
        bpm_summary = self._format_bpm_range()
        if bpm_summary:
            pills.append(bpm_summary)

        for text in pills:
            pill = QLabel(text, self)
            pill.setObjectName("StatPill")
            pills_row.addWidget(pill)

        pills_row.addStretch(1)
        info_col.addLayout(pills_row)

        root.addLayout(info_col, 1)

        # Columna derecha: acciones rápidas.
        actions_row = QHBoxLayout()
        actions_row.setSpacing(6)

        open_btn = QPushButton(" Abrir", self)
        open_btn.setIcon(make_play_icon("#111318" if is_active else "#F2BE5C"))
        open_btn.setIconSize(QSize(14, 14))
        open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        if is_active:
            open_btn.setProperty("variant", "primary")
        open_btn.clicked.connect(lambda: self.open_requested.emit(self._song.id))

        rename_btn = QPushButton(self)
        rename_btn.setProperty("iconOnly", True)
        rename_btn.setIcon(make_edit_icon("#9AA3B5"))
        rename_btn.setIconSize(QSize(16, 16))
        rename_btn.setToolTip("Renombrar canción")
        rename_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        rename_btn.clicked.connect(lambda: self.rename_requested.emit(self._song.id))

        dup_btn = QPushButton(self)
        dup_btn.setProperty("iconOnly", True)
        dup_btn.setIcon(make_duplicate_icon("#9AA3B5"))
        dup_btn.setIconSize(QSize(16, 16))
        dup_btn.setToolTip("Duplicar canción")
        dup_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        dup_btn.clicked.connect(lambda: self.duplicate_requested.emit(self._song.id))

        del_btn = QPushButton(self)
        del_btn.setProperty("iconOnly", True)
        del_btn.setProperty("dangerHover", True)
        del_btn.setIcon(make_trash_icon("#E06C6C"))
        del_btn.setIconSize(QSize(16, 16))
        del_btn.setToolTip("Eliminar canción")
        del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        del_btn.clicked.connect(lambda: self.delete_requested.emit(self._song.id))

        actions_row.addWidget(open_btn)
        actions_row.addWidget(rename_btn)
        actions_row.addWidget(dup_btn)
        actions_row.addWidget(del_btn)
        root.addLayout(actions_row)

    def _format_bpm_range(self) -> str:
        if not self._song.blocks:
            return ""
        bpms = [block.bpm for block in self._song.blocks]
        low, high = min(bpms), max(bpms)
        if low == high:
            return f"{low:g} BPM"
        return f"{low:g}–{high:g} BPM"

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.open_requested.emit(self._song.id)
        super().mouseDoubleClickEvent(event)


class SongsView(QWidget):
    """Vista principal de biblioteca de canciones de Clong."""

    song_opened = Signal(str)
    song_created = Signal(object)       # Emite una instancia de Song
    song_renamed = Signal(str, str)     # Emite (song_id, new_name)
    song_duplicated = Signal(str)       # Emite song_id
    song_deleted = Signal(str)          # Emite song_id

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._songs: list[Song] = []
        self._active_song_id: str | None = None
        self._cards: list[SongCard] = []

        self._build_ui()

    @property
    def visible_song_ids(self) -> list[str]:
        return [card.song_id for card in self._cards]

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 24)
        root.setSpacing(18)

        # Cabecera: título, conteo y botón de nueva canción.
        header = QHBoxLayout()
        header.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        title = QLabel("Canciones", self)
        title.setObjectName("ViewTitle")
        self._subtitle = QLabel("0 partituras guardadas", self)
        self._subtitle.setObjectName("ViewSubtitle")
        title_col.addWidget(title)
        title_col.addWidget(self._subtitle)

        self._new_btn = QPushButton(" Nueva canción", self)
        self._new_btn.setProperty("variant", "primary")
        self._new_btn.setIcon(make_plus_icon("#111318"))
        self._new_btn.setIconSize(QSize(15, 15))
        self._new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._new_btn.setMinimumHeight(38)
        self._new_btn.clicked.connect(self._prompt_create_song)

        header.addLayout(title_col, 1)
        header.addWidget(self._new_btn)
        root.addLayout(header)

        # Barra de búsqueda rápida.
        self._search_input = QLineEdit(self)
        self._search_input.setPlaceholderText("Buscar canción por nombre...")
        self._search_input.setClearButtonEnabled(True)
        self._search_input.textChanged.connect(self._render_list)
        root.addWidget(self._search_input)

        # Área desplazable de tarjetas.
        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self._list_container = QWidget(self._scroll)
        self._list_layout = QVBoxLayout(self._list_container)
        self._list_layout.setContentsMargins(0, 2, 4, 12)
        self._list_layout.setSpacing(10)
        self._list_layout.addStretch(1)

        self._scroll.setWidget(self._list_container)
        root.addWidget(self._scroll, 1)

    def set_songs(
        self, songs: list[Song], active_song_id: str | None = None
    ) -> None:
        """Refresca la lista de canciones y actualiza el subtítulo y tarjetas."""
        self._songs = list(songs)
        self._active_song_id = active_song_id

        count = len(self._songs)
        if count == 0:
            self._subtitle.setText("Todavía no tienes partituras guardadas.")
        elif count == 1:
            self._subtitle.setText("1 partitura guardada · doble clic para abrir en el editor.")
        else:
            self._subtitle.setText(
                f"{count} partituras guardadas · doble clic para abrir en el editor."
            )

        self._search_input.setVisible(count > 0)
        self._render_list()

    def set_search_query(self, query: str) -> None:
        self._search_input.setText(query)

    def _clear_list(self) -> None:
        self._cards.clear()
        while self._list_layout.count() > 0:
            item = self._list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _render_list(self) -> None:
        self._clear_list()

        if not self._songs:
            self._list_layout.addWidget(self._build_empty_state())
            self._list_layout.addStretch(1)
            return

        query = self._search_input.text().strip().lower()
        filtered = (
            [s for s in self._songs if query in s.name.lower()]
            if query
            else self._songs
        )

        if not filtered:
            no_match = QFrame(self._list_container)
            no_match.setObjectName("Card")
            nm_layout = QVBoxLayout(no_match)
            nm_layout.setContentsMargins(24, 24, 24, 24)
            msg = QLabel(
                f"No hay canciones que coincidan con \"{self._search_input.text().strip()}\".",
                no_match,
            )
            msg.setObjectName("MutedText")
            msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
            nm_layout.addWidget(msg)
            self._list_layout.addWidget(no_match)
            self._list_layout.addStretch(1)
            return

        for song in filtered:
            card = SongCard(
                song,
                is_active=(song.id == self._active_song_id),
                parent=self._list_container,
            )
            card.open_requested.connect(self.song_opened.emit)
            card.rename_requested.connect(self._prompt_rename_song)
            card.duplicate_requested.connect(self.song_duplicated.emit)
            card.delete_requested.connect(self._prompt_delete_song)
            self._cards.append(card)
            self._list_layout.addWidget(card)

        self._list_layout.addStretch(1)

    def _build_empty_state(self) -> QFrame:
        card = QFrame(self._list_container)
        card.setObjectName("Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(28, 32, 28, 32)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title = QLabel("Tu repertorio está vacío", card)
        title.setObjectName("SongCardTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        desc = QLabel(
            "Crea tu primera canción para programar compases, cambios de BPM y subdivisiones,\n"
            "o carga una partitura de ejemplo para explorar Clong de inmediato.",
            card,
        )
        desc.setObjectName("MutedText")
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc.setWordWrap(True)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        create_btn = QPushButton(" Crear primera canción", card)
        create_btn.setProperty("variant", "primary")
        create_btn.setIcon(make_plus_icon("#111318"))
        create_btn.setIconSize(QSize(15, 15))
        create_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        create_btn.clicked.connect(self._prompt_create_song)

        example_btn = QPushButton("Cargar obra de ejemplo", card)
        example_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        example_btn.clicked.connect(self._create_example)

        btn_row.addWidget(create_btn)
        btn_row.addWidget(example_btn)

        layout.addWidget(title)
        layout.addWidget(desc)
        layout.addSpacing(6)
        layout.addLayout(btn_row)
        return card

    def _find_song(self, song_id: str) -> Song | None:
        for song in self._songs:
            if song.id == song_id:
                return song
        return None

    def _prompt_create_song(self) -> None:
        dialog = _SongNameDialog(
            title="Nueva canción",
            prompt="Nombre de la canción o partitura:",
            confirm_label="Crear",
            parent=self,
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.song_created.emit(create_default_song(dialog.song_name))

    def _create_example(self) -> None:
        self.song_created.emit(create_example_song())

    def _prompt_rename_song(self, song_id: str) -> None:
        song = self._find_song(song_id)
        if song is None:
            return
        dialog = _SongNameDialog(
            title="Renombrar canción",
            prompt="Nuevo nombre para la canción:",
            initial_text=song.name,
            confirm_label="Renombrar",
            parent=self,
        )
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.song_name != song.name:
            self.song_renamed.emit(song_id, dialog.song_name)

    def _prompt_delete_song(self, song_id: str) -> None:
        song = self._find_song(song_id)
        if song is None:
            return
        reply = QMessageBox.question(
            self,
            "Eliminar canción",
            f"¿Seguro que deseas eliminar \"{song.name}\"?\n"
            "Esta acción borrará sus bloques de intervalos de clong_data.json.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.song_deleted.emit(song_id)
