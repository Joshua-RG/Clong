"""Panel superior de reproducción en vivo sincronizado con el motor de audio."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from src.audio.engine import PlaybackSnapshot, PlaybackState
from src.core.models import AppSettings, Song, Timbre, format_duration
from src.ui.icons import (
    make_pause_icon,
    make_play_icon,
    make_stop_icon,
    make_volume_icon,
)
from src.ui.widgets.beat_indicator import BeatIndicatorWidget


class PlaybackPanel(QFrame):
    """Combina controles de timbre/volumen/count-in y monitor rítmico sincronizado."""

    play_pause_requested = Signal()
    stop_requested = Signal()
    timbre_changed = Signal(object)      # Timbre
    volume_changed = Signal(float)       # 0.0 .. 1.0
    count_in_changed = Signal(int)       # >= 0

    def __init__(
        self,
        settings: AppSettings,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("PlaybackPanel")
        self.setProperty("countIn", False)

        self._updating_controls = False
        self._build_ui()
        self.apply_settings(settings)

    @property
    def beat_indicator(self) -> BeatIndicatorWidget:
        return self._beat_indicator

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(12)

        # --- Fila 1: Controles de audio (Timbre, Volumen, Count-in) ---
        controls_row = QHBoxLayout()
        controls_row.setSpacing(14)

        timbre_lbl = QLabel("Timbre", self)
        timbre_lbl.setObjectName("FieldLabel")
        self._timbre_combo = QComboBox(self)
        self._timbre_combo.setMinimumWidth(116)
        for timbre in Timbre:
            self._timbre_combo.addItem(timbre.display_name, timbre.value)
        self._timbre_combo.currentIndexChanged.connect(self._on_timbre_combo_changed)

        vol_icon = QLabel(self)
        vol_icon.setPixmap(make_volume_icon("#9AA3B5").pixmap(QSize(16, 16)))
        vol_icon.setFixedSize(18, 18)

        self._volume_slider = QSlider(Qt.Orientation.Horizontal, self)
        self._volume_slider.setRange(0, 100)
        self._volume_slider.setFixedWidth(120)
        self._volume_slider.setToolTip("Volumen maestro")
        self._volume_slider.valueChanged.connect(self._on_volume_slider_changed)

        self._volume_label = QLabel("80%", self)
        self._volume_label.setObjectName("MutedText")
        self._volume_label.setMinimumWidth(34)

        count_in_lbl = QLabel("Count-in", self)
        count_in_lbl.setObjectName("FieldLabel")
        self._count_in_spin = QSpinBox(self)
        self._count_in_spin.setRange(0, 8)
        self._count_in_spin.setSuffix(" comp.")
        self._count_in_spin.setMinimumWidth(88)
        self._count_in_spin.setToolTip(
            "Compases de conteo previo antes de iniciar la reproducción (0 = sin conteo)."
        )
        self._count_in_spin.valueChanged.connect(self._on_count_in_spin_changed)

        shortcuts_hint = QLabel("Espacio: Play/Pausa · Esc: Stop", self)
        shortcuts_hint.setObjectName("MutedText")

        controls_row.addWidget(timbre_lbl)
        controls_row.addWidget(self._timbre_combo)
        controls_row.addSpacing(4)
        controls_row.addWidget(vol_icon)
        controls_row.addWidget(self._volume_slider)
        controls_row.addWidget(self._volume_label)
        controls_row.addSpacing(4)
        controls_row.addWidget(count_in_lbl)
        controls_row.addWidget(self._count_in_spin)
        controls_row.addStretch(1)
        controls_row.addWidget(shortcuts_hint)
        root.addLayout(controls_row)

        divider = QFrame(self)
        divider.setObjectName("PlaybackDivider")
        root.addWidget(divider)

        # --- Fila 2: Transporte + Indicador de pulsos + Lectura en vivo ---
        live_row = QHBoxLayout()
        live_row.setSpacing(18)

        # Transporte (Play/Pausa + Stop)
        transport_col = QHBoxLayout()
        transport_col.setSpacing(8)

        self._play_pause_btn = QPushButton(" Reproducir", self)
        self._play_pause_btn.setProperty("variant", "primary")
        self._play_pause_btn.setIcon(make_play_icon("#111318"))
        self._play_pause_btn.setIconSize(QSize(15, 15))
        self._play_pause_btn.setMinimumWidth(128)
        self._play_pause_btn.setMinimumHeight(40)
        self._play_pause_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._play_pause_btn.setToolTip("Reproducir / Pausar (Espacio)")
        self._play_pause_btn.clicked.connect(self.play_pause_requested.emit)

        self._stop_btn = QPushButton(" Detener", self)
        self._stop_btn.setIcon(make_stop_icon("#ECEFF4"))
        self._stop_btn.setIconSize(QSize(13, 13))
        self._stop_btn.setMinimumHeight(40)
        self._stop_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._stop_btn.setToolTip("Detener reproducción (Esc)")
        self._stop_btn.setEnabled(False)
        self._stop_btn.clicked.connect(self.stop_requested.emit)

        transport_col.addWidget(self._play_pause_btn)
        transport_col.addWidget(self._stop_btn)

        # Centro: indicador visual de pulsos
        self._beat_indicator = BeatIndicatorWidget(self)

        # Derecha: compás actual, insignia count-in, bloque y BPM activos
        info_col = QVBoxLayout()
        info_col.setSpacing(2)
        info_col.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        top_info = QHBoxLayout()
        top_info.setContentsMargins(0, 0, 0, 0)
        top_info.setSpacing(8)
        top_info.setAlignment(Qt.AlignmentFlag.AlignRight)

        self._count_in_badge = QLabel("COUNT-IN", self)
        self._count_in_badge.setObjectName("CountInBadge")
        self._count_in_badge.setVisible(False)

        self._measure_label = QLabel("Listo", self)
        self._measure_label.setObjectName("LiveMeasureLabel")
        self._measure_label.setProperty("countIn", False)

        top_info.addWidget(self._count_in_badge)
        top_info.addWidget(self._measure_label)

        bottom_info = QHBoxLayout()
        bottom_info.setContentsMargins(0, 0, 0, 0)
        bottom_info.setSpacing(10)
        bottom_info.setAlignment(Qt.AlignmentFlag.AlignRight)

        self._block_label = QLabel("—", self)
        self._block_label.setObjectName("LiveBlockLabel")

        self._tempo_label = QLabel("4/4 · 120 BPM", self)
        self._tempo_label.setObjectName("LiveTempoLabel")

        bottom_info.addWidget(self._block_label)
        bottom_info.addWidget(self._tempo_label)

        info_col.addLayout(top_info)
        info_col.addLayout(bottom_info)

        live_row.addLayout(transport_col)
        live_row.addWidget(self._beat_indicator, 1)
        live_row.addLayout(info_col)
        root.addLayout(live_row)

        # --- Fila 3: Barra de progreso + tiempo transcurrido ---
        prog_row = QHBoxLayout()
        prog_row.setSpacing(10)

        self._progress_bar = QProgressBar(self)
        self._progress_bar.setObjectName("PlaybackProgress")
        self._progress_bar.setProperty("countIn", False)
        self._progress_bar.setRange(0, 1000)
        self._progress_bar.setValue(0)
        self._progress_bar.setTextVisible(False)

        self._time_label = QLabel("00:00 / 00:00", self)
        self._time_label.setObjectName("MutedText")
        self._time_label.setMinimumWidth(86)
        self._time_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        prog_row.addWidget(self._progress_bar, 1)
        prog_row.addWidget(self._time_label)
        root.addLayout(prog_row)

    def apply_settings(self, settings: AppSettings) -> None:
        self._updating_controls = True
        try:
            idx = self._timbre_combo.findData(settings.timbre.value)
            if idx >= 0:
                self._timbre_combo.setCurrentIndex(idx)
            vol_pct = int(round(settings.volume * 100))
            self._volume_slider.setValue(vol_pct)
            self._volume_label.setText(f"{vol_pct}%")
            self._count_in_spin.setValue(settings.count_in_measures)
        finally:
            self._updating_controls = False

    def set_idle_song(self, song: Song | None) -> None:
        """Restablece el panel con los datos iniciales de la canción cuando está detenido."""
        self._set_count_in_visual(False)
        self._play_pause_btn.setText(" Reproducir")
        self._play_pause_btn.setIcon(make_play_icon("#111318"))
        self._play_pause_btn.setEnabled(song is not None and bool(song.blocks))
        self._stop_btn.setEnabled(False)
        self._progress_bar.setValue(0)

        if song is None or not song.blocks:
            self._beat_indicator.reset(4)
            self._measure_label.setText("Listo")
            self._block_label.setText("—")
            self._tempo_label.setText("—")
            self._time_label.setText("00:00 / 00:00")
            return

        first = song.blocks[0]
        pattern = first.measure_pattern()
        self._beat_indicator.reset(pattern.beats_per_measure)
        self._measure_label.setText(f"Comp. 1 / {song.total_measures}")
        self._block_label.setText(first.label or "Bloque 1")
        self._tempo_label.setText(f"{first.time_signature} · {first.bpm:g} BPM")
        self._time_label.setText(f"00:00 / {song.format_duration()}")

    def update_from_snapshot(
        self, snapshot: PlaybackSnapshot, song: Song | None
    ) -> None:
        """Sincroniza el panel visual con la instantánea actual del motor de audio."""
        if snapshot.state == PlaybackState.STOPPED:
            self.set_idle_song(song)
            return

        is_playing = snapshot.state == PlaybackState.PLAYING
        self._play_pause_btn.setEnabled(True)
        self._stop_btn.setEnabled(True)
        if is_playing:
            self._play_pause_btn.setText(" Pausar")
            self._play_pause_btn.setIcon(make_pause_icon("#111318"))
        else:
            self._play_pause_btn.setText(" Reanudar")
            self._play_pause_btn.setIcon(make_play_icon("#111318"))

        if snapshot.total_samples > 0:
            ratio = min(1.0, max(0.0, snapshot.sample_index / float(snapshot.total_samples)))
            self._progress_bar.setValue(int(round(ratio * 1000)))
        else:
            self._progress_bar.setValue(0)

        self._time_label.setText(
            f"{format_duration(snapshot.elapsed_seconds)} / "
            f"{format_duration(snapshot.total_duration_seconds)}"
        )

        ev = snapshot.current_event
        if ev is None:
            return

        self._set_count_in_visual(ev.is_count_in)
        self._beat_indicator.set_state(
            beats_per_measure=ev.beats_per_measure,
            active_beat=ev.beat_number,
            sub_index=ev.sub_index,
            is_count_in=ev.is_count_in,
        )

        if ev.is_count_in:
            self._measure_label.setText(f"Conteo {ev.measure_number}")
        else:
            total_m = song.total_measures if song is not None else ev.measure_number
            self._measure_label.setText(f"Comp. {ev.measure_number} / {total_m}")

        block_name = ev.block_label or f"Bloque {ev.block_index + 1}"
        self._block_label.setText(block_name)
        self._tempo_label.setText(f"{ev.time_signature} · {ev.bpm:g} BPM")

    def _set_count_in_visual(self, active: bool) -> None:
        self._count_in_badge.setVisible(active)
        for widget in (self, self._measure_label, self._progress_bar):
            if bool(widget.property("countIn")) != active:
                widget.setProperty("countIn", active)
                widget.style().unpolish(widget)
                widget.style().polish(widget)
                widget.update()

    def _on_timbre_combo_changed(self) -> None:
        if self._updating_controls:
            return
        data = self._timbre_combo.currentData()
        if isinstance(data, str):
            self.timbre_changed.emit(Timbre(data))

    def _on_volume_slider_changed(self, value: int) -> None:
        self._volume_label.setText(f"{value}%")
        if self._updating_controls:
            return
        self.volume_changed.emit(value / 100.0)

    def _on_count_in_spin_changed(self, value: int) -> None:
        if self._updating_controls:
            return
        self.count_in_changed.emit(int(value))
