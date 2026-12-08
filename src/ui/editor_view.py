"""Vista de Editor y Reproductor: panel en vivo + editor de bloques de intervalos."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QDropEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from src.audio.engine import PlaybackSnapshot
from src.core.models import AppSettings, IntervalBlock, Song
from src.core.music import SubdivisionId, TimeSignature
from src.ui.icons import make_plus_icon
from src.ui.widgets.block_card import BlockCard
from src.ui.widgets.playback_panel import PlaybackPanel


class BlockListWidget(QListWidget):
    """Lista de tarjetas de bloques con reordenamiento nativo por drag-and-drop."""

    order_changed = Signal(list)  # Emite la lista ordenada de block_id tras soltar

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("BlockList")
        self.setSpacing(8)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    def dropEvent(self, event: QDropEvent) -> None:
        super().dropEvent(event)
        ordered_ids: list[str] = []
        for row in range(self.count()):
            item = self.item(row)
            if item is not None:
                block_id = item.data(Qt.ItemDataRole.UserRole)
                if isinstance(block_id, str):
                    ordered_ids.append(block_id)
        if ordered_ids:
            self.order_changed.emit(ordered_ids)


class EditorView(QWidget):
    """Vista combinada de reproductor sincronizado y edición de bloques de intervalos."""

    song_changed = Signal(object)              # Emite Song actualizado para persistencia
    play_from_block_requested = Signal(int)    # Emite block_index 0-based
    go_to_songs_requested = Signal()

    def __init__(
        self,
        settings: AppSettings | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._song: Song | None = None
        self._cards_by_id: dict[str, BlockCard] = {}
        self._playing_block_index: int | None = None
        self._initial_settings = settings or AppSettings()

        self._build_ui()
        self.set_song(None)

    @property
    def song(self) -> Song | None:
        return self._song

    @property
    def playback_panel(self) -> PlaybackPanel:
        return self._playback_panel

    @property
    def playing_block_index(self) -> int | None:
        return self._playing_block_index

    @property
    def block_cards(self) -> list[BlockCard]:
        """Devuelve las tarjetas actuales en el orden visual de la lista."""
        cards: list[BlockCard] = []
        for row in range(self._block_list.count()):
            item = self._block_list.item(row)
            if item is None:
                continue
            widget = self._block_list.itemWidget(item)
            if isinstance(widget, BlockCard):
                cards.append(widget)
        return cards

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 24, 32, 20)
        root.setSpacing(14)

        # --- Cabecera de canción ---
        self._header_widget = QWidget(self)
        header = QHBoxLayout(self._header_widget)
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        self._song_title = QLabel("Editor y Reproductor", self._header_widget)
        self._song_title.setObjectName("ViewTitle")

        stats_row = QHBoxLayout()
        stats_row.setContentsMargins(0, 0, 0, 0)
        stats_row.setSpacing(8)
        self._blocks_pill = QLabel("0 bloques", self._header_widget)
        self._blocks_pill.setObjectName("StatPill")
        self._measures_pill = QLabel("0 compases", self._header_widget)
        self._measures_pill.setObjectName("StatPill")
        self._duration_pill = QLabel("Duración 00:00", self._header_widget)
        self._duration_pill.setObjectName("StatPill")
        stats_row.addWidget(self._blocks_pill)
        stats_row.addWidget(self._measures_pill)
        stats_row.addWidget(self._duration_pill)
        stats_row.addStretch(1)

        title_col.addWidget(self._song_title)
        title_col.addLayout(stats_row)

        self._add_block_btn = QPushButton(" Agregar bloque", self._header_widget)
        self._add_block_btn.setProperty("variant", "primary")
        self._add_block_btn.setIcon(make_plus_icon("#111318"))
        self._add_block_btn.setIconSize(QSize(15, 15))
        self._add_block_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._add_block_btn.setMinimumHeight(38)
        self._add_block_btn.clicked.connect(self.add_block)

        header.addLayout(title_col, 1)
        header.addWidget(self._add_block_btn)
        root.addWidget(self._header_widget)

        # --- Panel de reproducción sincronizado en vivo ---
        self._playback_panel = PlaybackPanel(self._initial_settings, parent=self)
        root.addWidget(self._playback_panel)

        # --- Etiqueta de sección de bloques ---
        self._section_hint = QLabel(
            "Bloques de intervalos · Arrastra las tarjetas o usa ↑ / ↓ para reordenar · ▶ reproduce desde ese bloque",
            self,
        )
        self._section_hint.setObjectName("MutedText")
        root.addWidget(self._section_hint)

        # --- Lista drag-and-drop de bloques ---
        self._block_list = BlockListWidget(self)
        self._block_list.order_changed.connect(self.reorder_blocks)
        root.addWidget(self._block_list, 1)

        # --- Estado vacío cuando no hay canción seleccionada ---
        self._empty_card = QFrame(self)
        self._empty_card.setObjectName("Card")
        empty_layout = QVBoxLayout(self._empty_card)
        empty_layout.setContentsMargins(28, 32, 28, 32)
        empty_layout.setSpacing(12)
        empty_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        empty_title = QLabel("No hay ninguna canción abierta", self._empty_card)
        empty_title.setObjectName("SongCardTitle")
        empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        empty_desc = QLabel(
            "Crea o selecciona una canción en la vista Canciones para programar "
            "sus bloques de intervalos y practicar con el metrónomo.",
            self._empty_card,
        )
        empty_desc.setObjectName("MutedText")
        empty_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)

        go_btn = QPushButton("Ir a Canciones", self._empty_card)
        go_btn.setProperty("variant", "primary")
        go_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        go_btn.clicked.connect(self.go_to_songs_requested.emit)

        empty_layout.addWidget(empty_title)
        empty_layout.addWidget(empty_desc)
        empty_layout.addWidget(go_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self._empty_card)

    def set_song(self, song: Song | None) -> None:
        """Carga una canción en el editor y reconstruye sus tarjetas de bloques."""
        self._song = song
        self._playing_block_index = None

        has_song = song is not None
        self._header_widget.setVisible(has_song)
        self._playback_panel.setVisible(has_song)
        self._section_hint.setVisible(has_song)
        self._block_list.setVisible(has_song)
        self._empty_card.setVisible(not has_song)

        if song is None:
            self._block_list.clear()
            self._cards_by_id.clear()
            self._playback_panel.set_idle_song(None)
            return

        self._song_title.setText(song.name)
        self._rebuild_block_list()
        self._update_header_stats()
        self._playback_panel.set_idle_song(song)

    def update_playback(self, snapshot: PlaybackSnapshot) -> None:
        """Actualiza el panel de reproducción y resalta automáticamente el bloque activo."""
        self._playback_panel.update_from_snapshot(snapshot, self._song)
        ev = snapshot.current_event
        next_block_idx = ev.block_index if ev is not None else None
        self.set_playing_block(next_block_idx)

    def set_playing_block(self, block_index: int | None) -> None:
        """Resalta visualmente el bloque en reproducción y lo mantiene visible en pantalla."""
        previous = self._playing_block_index
        self._playing_block_index = block_index
        if self._song is None:
            return

        for idx, block in enumerate(self._song.blocks):
            card = self._cards_by_id.get(block.id)
            if card is not None:
                card.set_playing(block_index is not None and idx == block_index)

        if (
            block_index is not None
            and block_index != previous
            and 0 <= block_index < self._block_list.count()
        ):
            item = self._block_list.item(block_index)
            if item is not None:
                self._block_list.scrollToItem(
                    item, QAbstractItemView.ScrollHint.EnsureVisible
                )

    def _rebuild_block_list(self) -> None:
        self._block_list.clear()
        self._cards_by_id.clear()

        if self._song is None:
            return

        ranges = self._song.block_ranges()
        total = len(self._song.blocks)

        for idx, (block, block_range) in enumerate(zip(self._song.blocks, ranges)):
            card = BlockCard(
                block,
                block_range,
                index=idx,
                total_blocks=total,
                is_playing=(
                    self._playing_block_index is not None
                    and idx == self._playing_block_index
                ),
                parent=self._block_list,
            )
            card.block_edited.connect(self._on_block_edited)
            card.play_requested.connect(self._on_play_block_requested)
            card.move_up_requested.connect(lambda bid: self.move_block(bid, -1))
            card.move_down_requested.connect(lambda bid: self.move_block(bid, +1))
            card.duplicate_requested.connect(self.duplicate_block)
            card.delete_requested.connect(self.delete_block)

            item = QListWidgetItem(self._block_list)
            item.setData(Qt.ItemDataRole.UserRole, block.id)
            item.setSizeHint(QSize(card.sizeHint().width(), max(88, card.sizeHint().height())))
            self._block_list.addItem(item)
            self._block_list.setItemWidget(item, card)
            self._cards_by_id[block.id] = card

    def _update_header_stats(self) -> None:
        if self._song is None:
            return
        blocks_n = len(self._song.blocks)
        measures_n = self._song.total_measures
        self._blocks_pill.setText("1 bloque" if blocks_n == 1 else f"{blocks_n} bloques")
        self._measures_pill.setText(
            "1 compás" if measures_n == 1 else f"{measures_n} compases"
        )
        self._duration_pill.setText(f"Duración {self._song.format_duration()}")

    def _update_ranges_in_place(self) -> None:
        """Recalcula rangos acumulados y totales sin perder el foco del input editado."""
        if self._song is None:
            return
        ranges = self._song.block_ranges()
        total = len(self._song.blocks)
        for idx, (block, block_range) in enumerate(zip(self._song.blocks, ranges)):
            card = self._cards_by_id.get(block.id)
            if card is not None:
                card.update_range(block_range, index=idx, total_blocks=total)
        self._update_header_stats()
        if self._playing_block_index is None:
            self._playback_panel.set_idle_song(self._song)

    def _find_block_index(self, block_id: str) -> int | None:
        if self._song is None:
            return None
        for idx, block in enumerate(self._song.blocks):
            if block.id == block_id:
                return idx
        return None

    def add_block(self) -> IntervalBlock | None:
        """Agrega un nuevo bloque al final heredando métrica y BPM del último bloque."""
        if self._song is None:
            return None

        if self._song.blocks:
            last = self._song.blocks[-1]
            new_block = IntervalBlock(
                label="",
                measures=4,
                time_signature=last.time_signature,
                bpm=last.bpm,
                subdivision=last.subdivision,
                compound_bpm_unit=last.compound_bpm_unit,
            )
        else:
            new_block = IntervalBlock(
                label="Sección A",
                measures=4,
                time_signature=TimeSignature(4, 4),
                bpm=120.0,
                subdivision=SubdivisionId.BEAT.value,
            )

        self._song.blocks.append(new_block)
        self._rebuild_block_list()
        self._update_header_stats()
        self._block_list.scrollToBottom()
        self.song_changed.emit(self._song)
        return new_block

    def duplicate_block(self, block_id: str) -> IntervalBlock | None:
        """Duplica un bloque y lo inserta inmediatamente debajo del original."""
        idx = self._find_block_index(block_id)
        if self._song is None or idx is None:
            return None

        cloned = self._song.blocks[idx].clone()
        self._song.blocks.insert(idx + 1, cloned)
        self._rebuild_block_list()
        self._update_header_stats()
        self.song_changed.emit(self._song)
        return cloned

    def delete_block(self, block_id: str) -> bool:
        """Elimina un bloque (siempre que quede al menos 1 bloque en la canción)."""
        idx = self._find_block_index(block_id)
        if self._song is None or idx is None or len(self._song.blocks) <= 1:
            return False

        self._song.blocks.pop(idx)
        self._rebuild_block_list()
        self._update_header_stats()
        self.song_changed.emit(self._song)
        return True

    def move_block(self, block_id: str, delta: int) -> bool:
        """Mueve un bloque hacia arriba (delta=-1) o hacia abajo (delta=+1)."""
        idx = self._find_block_index(block_id)
        if self._song is None or idx is None:
            return False

        target = idx + delta
        if not (0 <= target < len(self._song.blocks)):
            return False

        block = self._song.blocks.pop(idx)
        self._song.blocks.insert(target, block)
        self._rebuild_block_list()
        self._update_header_stats()
        self.song_changed.emit(self._song)
        return True

    def reorder_blocks(self, ordered_ids: list[str]) -> bool:
        """Reordena `song.blocks` según los IDs resultantes del drag-and-drop."""
        if self._song is None:
            return False

        by_id = {b.id: b for b in self._song.blocks}
        if len(ordered_ids) != len(by_id) or set(ordered_ids) != set(by_id.keys()):
            self._rebuild_block_list()
            return False

        current_ids = [b.id for b in self._song.blocks]
        if ordered_ids == current_ids:
            self._rebuild_block_list()
            return False

        self._song.blocks = [by_id[bid] for bid in ordered_ids]
        self._rebuild_block_list()
        self._update_header_stats()
        self.song_changed.emit(self._song)
        return True

    def _on_block_edited(self, block_id: str, updated_block: IntervalBlock) -> None:
        idx = self._find_block_index(block_id)
        if self._song is None or idx is None:
            return

        self._song.blocks[idx] = updated_block
        self._update_ranges_in_place()
        self.song_changed.emit(self._song)

    def _on_play_block_requested(self, block_id: str) -> None:
        idx = self._find_block_index(block_id)
        if idx is not None:
            self.play_from_block_requested.emit(idx)
