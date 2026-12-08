"""Tarjeta compacta editable para un bloque de intervalos dentro del editor."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from src.core.models import MAX_BPM, MIN_BPM, BlockRange, IntervalBlock, format_duration
from src.core.music import (
    PRESET_TIME_SIGNATURES,
    SUBDIVISIONS,
    CompoundBpmUnit,
    TimeSignature,
)
from src.ui.icons import (
    make_arrow_down_icon,
    make_arrow_up_icon,
    make_duplicate_icon,
    make_grip_icon,
    make_play_icon,
    make_trash_icon,
)

_CUSTOM_TS_SENTINEL = "__custom__"
_EXTRA_PRESETS: tuple[TimeSignature, ...] = (
    TimeSignature(5, 4),
    TimeSignature(7, 8),
)


class _CustomTimeSignatureDialog(QDialog):
    """Diálogo pequeño y validado para ingresar una firma de compás personalizada (ej. 5/8)."""

    def __init__(
        self, initial: TimeSignature, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Compás personalizado")
        self.setModal(True)
        self.setMinimumWidth(310)

        self._result: TimeSignature | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        label = QLabel("Ingresa la firma de compás (ej. 5/4, 7/8, 2/2, 15/8):", self)
        self._input = QLineEdit(str(initial), self)
        self._input.selectAll()

        self._error = QLabel("", self)
        self._error.setStyleSheet("color: #E06C6C; font-size: 12px;")
        self._error.setVisible(False)

        buttons = QDialogButtonBox(self)
        cancel_btn = buttons.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        ok_btn = buttons.addButton("Aplicar", QDialogButtonBox.ButtonRole.AcceptRole)
        ok_btn.setProperty("variant", "primary")

        cancel_btn.clicked.connect(self.reject)
        ok_btn.clicked.connect(self._validate_and_accept)
        self._input.returnPressed.connect(self._validate_and_accept)

        layout.addWidget(label)
        layout.addWidget(self._input)
        layout.addWidget(self._error)
        layout.addWidget(buttons)

    @property
    def time_signature(self) -> TimeSignature | None:
        return self._result

    def _validate_and_accept(self) -> None:
        try:
            self._result = TimeSignature.parse(self._input.text())
        except ValueError as exc:
            self._error.setText(str(exc))
            self._error.setVisible(True)
            self._input.setFocus()
            return
        self.accept()


class BlockCard(QFrame):
    """Tarjeta compacta de 2 filas para editar, reordenar o reproducir un bloque."""

    block_edited = Signal(str, object)   # (block_id, IntervalBlock actualizado)
    play_requested = Signal(str)         # block_id
    move_up_requested = Signal(str)      # block_id
    move_down_requested = Signal(str)    # block_id
    duplicate_requested = Signal(str)    # block_id
    delete_requested = Signal(str)       # block_id

    def __init__(
        self,
        block: IntervalBlock,
        block_range: BlockRange,
        *,
        index: int,
        total_blocks: int,
        is_playing: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._block_id = block.id
        self._current_ts = block.time_signature
        self._updating_ui = False

        self.setObjectName("BlockCard")
        self.setProperty("playingBlock", is_playing)

        self._build_ui()
        self._populate_from_block(block)
        self.update_range(block_range, index=index, total_blocks=total_blocks)

    @property
    def block_id(self) -> str:
        return self._block_id

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 11)
        root.setSpacing(8)

        # --- Fila 1: agarre drag, rango acumulado, etiqueta, duración y botones rápidos ---
        row1 = QHBoxLayout()
        row1.setSpacing(8)

        grip = QLabel(self)
        grip.setPixmap(make_grip_icon("#5D6678").pixmap(QSize(16, 16)))
        grip.setFixedSize(16, 20)
        grip.setToolTip("Arrastra la tarjeta para reordenar")
        grip.setCursor(Qt.CursorShape.OpenHandCursor)

        self._range_badge = QLabel("Comp. 1–4", self)
        self._range_badge.setObjectName("RangeBadge")
        self._range_badge.setMinimumWidth(82)
        self._range_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self._label_input = QLineEdit(self)
        self._label_input.setObjectName("BlockLabelInput")
        self._label_input.setPlaceholderText("Etiqueta opcional (ej. Intro, Tema A, Puente...)")
        self._label_input.textEdited.connect(self._emit_updated_block)

        self._duration_pill = QLabel("00:08", self)
        self._duration_pill.setObjectName("StatPill")
        self._duration_pill.setToolTip("Duración estimada de este bloque")

        self._play_btn = self._icon_button(
            make_play_icon("#F2BE5C"), "Reproducir desde este bloque"
        )
        self._play_btn.clicked.connect(lambda: self.play_requested.emit(self._block_id))

        self._up_btn = self._icon_button(
            make_arrow_up_icon("#9AA3B5"), "Subir bloque"
        )
        self._up_btn.clicked.connect(lambda: self.move_up_requested.emit(self._block_id))

        self._down_btn = self._icon_button(
            make_arrow_down_icon("#9AA3B5"), "Bajar bloque"
        )
        self._down_btn.clicked.connect(lambda: self.move_down_requested.emit(self._block_id))

        self._dup_btn = self._icon_button(
            make_duplicate_icon("#9AA3B5"), "Duplicar bloque"
        )
        self._dup_btn.clicked.connect(lambda: self.duplicate_requested.emit(self._block_id))

        self._del_btn = self._icon_button(
            make_trash_icon("#E06C6C"), "Eliminar bloque", danger_hover=True
        )
        self._del_btn.clicked.connect(lambda: self.delete_requested.emit(self._block_id))

        row1.addWidget(grip)
        row1.addWidget(self._range_badge)
        row1.addWidget(self._label_input, 1)
        row1.addWidget(self._duration_pill)
        row1.addWidget(self._play_btn)
        row1.addWidget(self._up_btn)
        row1.addWidget(self._down_btn)
        row1.addWidget(self._dup_btn)
        row1.addWidget(self._del_btn)
        root.addLayout(row1)

        # --- Fila 2: parámetros musicales (Compases, Compás, Unidad compuesta, BPM, Subdivisión) ---
        row2 = QHBoxLayout()
        row2.setContentsMargins(24, 0, 0, 0)
        row2.setSpacing(10)

        # Compases
        measures_lbl = QLabel("Compases", self)
        measures_lbl.setObjectName("FieldLabel")
        self._measures_spin = QSpinBox(self)
        self._measures_spin.setRange(1, 999)
        self._measures_spin.setMinimumWidth(68)
        self._measures_spin.valueChanged.connect(self._emit_updated_block)

        # Firma de compás
        ts_lbl = QLabel("Compás", self)
        ts_lbl.setObjectName("FieldLabel")
        self._ts_combo = QComboBox(self)
        self._ts_combo.setMinimumWidth(78)
        self._populate_ts_combo(TimeSignature(4, 4))
        self._ts_combo.currentIndexChanged.connect(self._on_ts_combo_changed)

        # Unidad de BPM para compases compuestos (visible solo en 6/8, 9/8, 12/8, etc.)
        self._compound_container = QWidget(self)
        compound_layout = QHBoxLayout(self._compound_container)
        compound_layout.setContentsMargins(0, 0, 0, 0)
        compound_layout.setSpacing(6)

        compound_lbl = QLabel("Pulso BPM", self._compound_container)
        compound_lbl.setObjectName("FieldLabel")
        self._compound_combo = QComboBox(self._compound_container)
        self._compound_combo.setMinimumWidth(160)
        for unit in CompoundBpmUnit:
            self._compound_combo.addItem(unit.display_name, unit.value)
        self._compound_combo.setToolTip(
            "Define si el BPM marca la negra con puntillo (estándar en piano) o la corchea."
        )
        self._compound_combo.currentIndexChanged.connect(self._emit_updated_block)
        compound_layout.addWidget(compound_lbl)
        compound_layout.addWidget(self._compound_combo)

        # BPM
        bpm_lbl = QLabel("Tempo", self)
        bpm_lbl.setObjectName("FieldLabel")
        self._bpm_spin = QSpinBox(self)
        self._bpm_spin.setRange(int(MIN_BPM), int(MAX_BPM))
        self._bpm_spin.setSuffix(" BPM")
        self._bpm_spin.setMinimumWidth(98)
        self._bpm_spin.valueChanged.connect(self._emit_updated_block)

        # Subdivisión (cargada dinámicamente desde el registro extensible)
        sub_lbl = QLabel("Subdivisión", self)
        sub_lbl.setObjectName("FieldLabel")
        self._sub_combo = QComboBox(self)
        self._sub_combo.setMinimumWidth(104)
        for spec in SUBDIVISIONS.list_all():
            self._sub_combo.addItem(spec.label, spec.key)
        self._sub_combo.currentIndexChanged.connect(self._emit_updated_block)

        row2.addWidget(measures_lbl)
        row2.addWidget(self._measures_spin)
        row2.addWidget(ts_lbl)
        row2.addWidget(self._ts_combo)
        row2.addWidget(self._compound_container)
        row2.addWidget(bpm_lbl)
        row2.addWidget(self._bpm_spin)
        row2.addWidget(sub_lbl)
        row2.addWidget(self._sub_combo)
        row2.addStretch(1)
        root.addLayout(row2)

    def _icon_button(
        self, icon, tooltip: str, *, danger_hover: bool = False
    ) -> QPushButton:
        btn = QPushButton(self)
        btn.setProperty("iconOnly", True)
        if danger_hover:
            btn.setProperty("dangerHover", True)
        btn.setIcon(icon)
        btn.setIconSize(QSize(15, 15))
        btn.setToolTip(tooltip)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        return btn

    def _populate_ts_combo(self, current: TimeSignature) -> None:
        self._ts_combo.blockSignals(True)
        self._ts_combo.clear()

        ordered = list(PRESET_TIME_SIGNATURES) + list(_EXTRA_PRESETS)
        if current not in ordered:
            ordered.append(current)

        for ts in ordered:
            self._ts_combo.addItem(str(ts), str(ts))
        self._ts_combo.addItem("Otro...", _CUSTOM_TS_SENTINEL)

        idx = self._ts_combo.findData(str(current))
        if idx >= 0:
            self._ts_combo.setCurrentIndex(idx)
        self._ts_combo.blockSignals(False)

    def _populate_from_block(self, block: IntervalBlock) -> None:
        self._updating_ui = True
        try:
            self._current_ts = block.time_signature
            self._label_input.setText(block.label)
            self._measures_spin.setValue(block.measures)
            self._populate_ts_combo(block.time_signature)

            comp_idx = self._compound_combo.findData(block.compound_bpm_unit.value)
            if comp_idx >= 0:
                self._compound_combo.setCurrentIndex(comp_idx)
            self._compound_container.setVisible(block.time_signature.is_compound)

            self._bpm_spin.setValue(int(round(block.bpm)))

            sub_idx = self._sub_combo.findData(block.subdivision)
            if sub_idx >= 0:
                self._sub_combo.setCurrentIndex(sub_idx)
        finally:
            self._updating_ui = False

    def update_range(
        self,
        block_range: BlockRange,
        *,
        index: int,
        total_blocks: int,
    ) -> None:
        """Actualiza rango acumulado, duración y botones de orden sin recrear el widget."""
        self._range_badge.setText(block_range.format_measures())
        self._duration_pill.setText(format_duration(block_range.duration_seconds))
        self._up_btn.setEnabled(index > 0)
        self._down_btn.setEnabled(index < total_blocks - 1)
        self._del_btn.setEnabled(total_blocks > 1)
        self._del_btn.setToolTip(
            "Eliminar bloque"
            if total_blocks > 1
            else "Una canción debe tener al menos un bloque"
        )

    def set_playing(self, is_playing: bool) -> None:
        """Resalta la tarjeta cuando este bloque está sonando en el reproductor."""
        if bool(self.property("playingBlock")) == is_playing:
            return
        self.setProperty("playingBlock", is_playing)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def build_block(self) -> IntervalBlock:
        """Construye la instancia actual de IntervalBlock a partir de los controles."""
        return IntervalBlock(
            id=self._block_id,
            label=self._label_input.text(),
            measures=self._measures_spin.value(),
            time_signature=self._current_ts,
            bpm=float(self._bpm_spin.value()),
            subdivision=str(self._sub_combo.currentData()),
            compound_bpm_unit=CompoundBpmUnit(str(self._compound_combo.currentData())),
        )

    def _on_ts_combo_changed(self) -> None:
        if self._updating_ui:
            return
        data = self._ts_combo.currentData()
        if data == _CUSTOM_TS_SENTINEL:
            dialog = _CustomTimeSignatureDialog(self._current_ts, parent=self)
            if dialog.exec() == QDialog.DialogCode.Accepted and dialog.time_signature is not None:
                self._current_ts = dialog.time_signature
                self._populate_ts_combo(self._current_ts)
            else:
                # Restaurar selección anterior si el usuario canceló.
                self._populate_ts_combo(self._current_ts)
                return
        elif isinstance(data, str):
            self._current_ts = TimeSignature.parse(data)

        self._compound_container.setVisible(self._current_ts.is_compound)
        self._emit_updated_block()

    def _emit_updated_block(self) -> None:
        if self._updating_ui:
            return
        self.block_edited.emit(self._block_id, self.build_block())
