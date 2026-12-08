"""Indicador visual minimalista de pulsos del compás activo (renderizado con QPainter)."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget


class BeatIndicatorWidget(QWidget):
    """Muestra los pulsos del compás activo con énfasis en Tiempo 1 y modo Count-in."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._beats_per_measure: int = 4
        self._active_beat: int = 0          # 0 = inactivo/detenido, 1..N = pulso activo
        self._sub_index: int = 0            # >0 indica subdivisión (ej. corchea intermedia)
        self._is_count_in: bool = False

        self.setMinimumHeight(46)
        self.setMaximumHeight(46)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    @property
    def beats_per_measure(self) -> int:
        return self._beats_per_measure

    @property
    def active_beat(self) -> int:
        return self._active_beat

    @property
    def is_count_in(self) -> bool:
        return self._is_count_in

    def sizeHint(self) -> QSize:
        return QSize(240, 46)

    def set_state(
        self,
        *,
        beats_per_measure: int,
        active_beat: int = 0,
        sub_index: int = 0,
        is_count_in: bool = False,
    ) -> None:
        """Actualiza el estado visual y repinta solo si hubo cambios."""
        clamped_beats = max(1, min(16, int(beats_per_measure)))
        clamped_active = max(0, min(clamped_beats, int(active_beat)))
        clamped_sub = max(0, int(sub_index))
        count_in_flag = bool(is_count_in)

        if (
            self._beats_per_measure == clamped_beats
            and self._active_beat == clamped_active
            and self._sub_index == clamped_sub
            and self._is_count_in == count_in_flag
        ):
            return

        self._beats_per_measure = clamped_beats
        self._active_beat = clamped_active
        self._sub_index = clamped_sub
        self._is_count_in = count_in_flag
        self.update()

    def reset(self, beats_per_measure: int = 4) -> None:
        self.set_state(
            beats_per_measure=beats_per_measure,
            active_beat=0,
            sub_index=0,
            is_count_in=False,
        )

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        n = self._beats_per_measure
        w = float(self.width())
        h = float(self.height())
        cy = h / 2.0

        # Ajustar radio y separación para que incluso 12 pulsos luzcan limpios y equilibrados.
        max_radius = 15.0 if n <= 6 else (12.5 if n <= 9 else 10.5)
        spacing = 12.0 if n <= 6 else 8.0
        total_span = n * (2.0 * max_radius) + (n - 1) * spacing
        if total_span > w - 16.0:
            scale = max(0.5, (w - 16.0) / total_span)
            max_radius *= scale
            spacing *= scale
            total_span = n * (2.0 * max_radius) + (n - 1) * spacing

        start_x = max(max_radius + 6.0, (w - total_span) / 2.0 + max_radius)

        font = QFont("Segoe UI", 9 if max_radius >= 12.0 else 8)
        font.setBold(True)
        painter.setFont(font)

        for beat_idx in range(1, n + 1):
            cx = start_x + (beat_idx - 1) * (2.0 * max_radius + spacing)
            is_downbeat = beat_idx == 1
            is_active = beat_idx == self._active_beat
            is_sub = is_active and self._sub_index > 0

            radius = max_radius if is_downbeat else max_radius * 0.88

            if is_active:
                if self._is_count_in:
                    base_color = QColor("#5EC7DC") if is_downbeat else QColor("#469FB3")
                    glow_color = QColor(79, 179, 200, 58)
                    text_color = QColor("#0E1418")
                else:
                    if is_sub:
                        # Subdivisión activa: tono ámbar más suave con anillo exterior.
                        base_color = QColor("#B9862D")
                        glow_color = QColor(229, 169, 59, 40)
                        text_color = QColor("#111318")
                    elif is_downbeat:
                        base_color = QColor("#F5C156")
                        glow_color = QColor(245, 193, 86, 72)
                        text_color = QColor("#111318")
                    else:
                        base_color = QColor("#DF9F32")
                        glow_color = QColor(223, 159, 50, 50)
                        text_color = QColor("#111318")

                # Halo suave alrededor del pulso activo.
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(glow_color)
                painter.drawEllipse(QPointF(cx, cy), radius + 5.0, radius + 5.0)

                painter.setBrush(base_color)
                painter.drawEllipse(QPointF(cx, cy), radius, radius)
            else:
                # Pulso inactivo: círculo oscuro con borde sutil (Tiempo 1 ligeramente más visible).
                border = QColor("#4A3F2B") if is_downbeat else QColor("#2D3546")
                painter.setPen(QPen(border, 1.5))
                painter.setBrush(QColor("#1E232E"))
                painter.drawEllipse(QPointF(cx, cy), radius, radius)
                text_color = QColor("#A6AFBF") if is_downbeat else QColor("#6E778A")

            painter.setPen(text_color)
            rect = QRectF(cx - radius, cy - radius, radius * 2.0, radius * 2.0)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(beat_idx))

        painter.end()
