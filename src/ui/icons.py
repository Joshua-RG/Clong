"""Generación vectorial de iconos con QPainter (nítidos en HiDPI y sin archivos externos)."""

from __future__ import annotations

from pathlib import Path
import struct

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

APP_ICON_SIZES: tuple[int, ...] = (16, 24, 32, 48, 64, 128, 256)


def _render_icon(size: int, draw_fn) -> QIcon:
    """Renderiza un icono a 2x para máxima nitidez en pantallas Windows HiDPI."""
    scale = 2
    px = QPixmap(size * scale, size * scale)
    px.setDevicePixelRatio(scale)
    px.fill(Qt.GlobalColor.transparent)

    painter = QPainter(px)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    try:
        draw_fn(painter, float(size))
    finally:
        painter.end()

    return QIcon(px)


def _draw_app_mark(p: QPainter, s: float) -> None:
    """Dibuja el emblema minimalista de Clong escalable a cualquier resolución."""
    margin = max(1.0, s * 0.045)
    border_w = max(1.2, s * 0.045)
    stroke_w = max(1.6, s * 0.068)
    pendulum_w = max(1.8, s * 0.075)

    # Fondo redondeado carbón con borde ámbar sutil.
    p.setPen(QPen(QColor("#383226"), border_w))
    p.setBrush(QColor("#14171D"))
    p.drawRoundedRect(
        QRectF(margin, margin, s - 2.0 * margin, s - 2.0 * margin),
        s * 0.22,
        s * 0.22,
    )

    # Silueta piramidal del metrónomo en ámbar cálido.
    body = QPainterPath()
    body.moveTo(s * 0.50, s * 0.17)
    body.lineTo(s * 0.77, s * 0.81)
    body.lineTo(s * 0.23, s * 0.81)
    body.closeSubpath()

    p.setPen(
        QPen(
            QColor("#E5A93B"),
            stroke_w,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
            Qt.PenJoinStyle.RoundJoin,
        )
    )
    p.setBrush(QColor(229, 169, 59, 36))
    p.drawPath(body)

    # Péndulo inclinado con pesa dorada brillante.
    p.setPen(
        QPen(
            QColor("#F5C156"),
            pendulum_w,
            Qt.PenStyle.SolidLine,
            Qt.PenCapStyle.RoundCap,
        )
    )
    p.drawLine(QPointF(s * 0.50, s * 0.76), QPointF(s * 0.67, s * 0.27))

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#FFD479"))
    p.drawEllipse(QPointF(s * 0.61, s * 0.44), s * 0.082, s * 0.082)


def _render_app_pixmap(size: int) -> QPixmap:
    px = QPixmap(size, size)
    px.fill(Qt.GlobalColor.transparent)
    painter = QPainter(px)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    try:
        _draw_app_mark(painter, float(size))
    finally:
        painter.end()
    return px


def make_app_icon() -> QIcon:
    """Icono multi-resolución de Clong para barra de título, barra de tareas y Alt+Tab."""
    icon = QIcon()
    for size in APP_ICON_SIZES:
        icon.addPixmap(_render_app_pixmap(size))
    return icon


def export_app_ico(output_path: Path) -> Path:
    """Exporta un archivo Windows `.ico` multi-resolución (16..256 px) usando PNG embebido."""
    png_frames: list[tuple[int, bytes]] = []
    for size in APP_ICON_SIZES:
        pixmap = _render_app_pixmap(size)
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        pixmap.save(buf, "PNG")
        png_frames.append((size, bytes(buf.data())))
        buf.close()

    count = len(png_frames)
    header = struct.pack("<HHH", 0, 1, count)
    entries = bytearray()
    offset = 6 + count * 16

    for size, data in png_frames:
        dim = 0 if size >= 256 else size
        entries.extend(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset))
        offset += len(data)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("wb") as fh:
        fh.write(header)
        fh.write(entries)
        for _size, data in png_frames:
            fh.write(data)
    return output_path


def make_sidebar_toggle_icon(collapsed: bool, color: str = "#9AA3B5") -> QIcon:
    """Icono de flecha/panel para contraer o expandir la barra lateral."""

    def draw(p: QPainter, s: float) -> None:
        pen = QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)

        # Marco de sidebar minimalista.
        p.drawRoundedRect(QRectF(s * 0.14, s * 0.18, s * 0.72, s * 0.64), 3.0, 3.0)
        p.drawLine(QPointF(s * 0.38, s * 0.18), QPointF(s * 0.38, s * 0.82))

        # Chevron interior indicando dirección (expandir o colapsar).
        if collapsed:
            p.drawLine(QPointF(s * 0.56, s * 0.38), QPointF(s * 0.68, s * 0.50))
            p.drawLine(QPointF(s * 0.68, s * 0.50), QPointF(s * 0.56, s * 0.62))
        else:
            p.drawLine(QPointF(s * 0.66, s * 0.38), QPointF(s * 0.54, s * 0.50))
            p.drawLine(QPointF(s * 0.54, s * 0.50), QPointF(s * 0.66, s * 0.62))

    return _render_icon(20, draw)


def make_songs_icon(color: str = "#9AA3B5") -> QIcon:
    """Icono minimalista de biblioteca de canciones/partituras."""

    def draw(p: QPainter, s: float) -> None:
        pen = QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)

        # Tres líneas de lista + corchea musical a la derecha.
        p.drawLine(QPointF(s * 0.16, s * 0.28), QPointF(s * 0.56, s * 0.28))
        p.drawLine(QPointF(s * 0.16, s * 0.50), QPointF(s * 0.52, s * 0.50))
        p.drawLine(QPointF(s * 0.16, s * 0.72), QPointF(s * 0.44, s * 0.72))

        # Plica y bandera de nota musical.
        p.drawLine(QPointF(s * 0.72, s * 0.24), QPointF(s * 0.72, s * 0.68))
        p.drawLine(QPointF(s * 0.72, s * 0.24), QPointF(s * 0.86, s * 0.30))
        p.setBrush(QColor(color))
        p.drawEllipse(QPointF(s * 0.64, s * 0.70), s * 0.085, s * 0.07)

    return _render_icon(20, draw)


def make_editor_icon(color: str = "#9AA3B5") -> QIcon:
    """Icono minimalista de metrónomo para la vista Editor y Reproductor."""

    def draw(p: QPainter, s: float) -> None:
        pen = QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)

        # Cuerpo triangular del metrónomo.
        path = QPainterPath()
        path.moveTo(s * 0.50, s * 0.16)
        path.lineTo(s * 0.78, s * 0.82)
        path.lineTo(s * 0.22, s * 0.82)
        path.closeSubpath()
        p.drawPath(path)

        # Péndulo.
        p.drawLine(QPointF(s * 0.50, s * 0.78), QPointF(s * 0.68, s * 0.32))
        p.setBrush(QColor(color))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(s * 0.61, s * 0.49), s * 0.075, s * 0.075)

    return _render_icon(20, draw)


def make_plus_icon(color: str = "#111318") -> QIcon:
    """Icono '+' minimalista para agregar canciones o bloques."""

    def draw(p: QPainter, s: float) -> None:
        pen = QPen(QColor(color), 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawLine(QPointF(s * 0.50, s * 0.22), QPointF(s * 0.50, s * 0.78))
        p.drawLine(QPointF(s * 0.22, s * 0.50), QPointF(s * 0.78, s * 0.50))

    return _render_icon(18, draw)


def make_play_icon(color: str = "#F2BE5C") -> QIcon:
    """Triángulo de reproducción minimalista."""

    def draw(p: QPainter, s: float) -> None:
        path = QPainterPath()
        path.moveTo(s * 0.30, s * 0.20)
        path.lineTo(s * 0.80, s * 0.50)
        path.lineTo(s * 0.30, s * 0.80)
        path.closeSubpath()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(color))
        p.drawPath(path)

    return _render_icon(18, draw)


def make_edit_icon(color: str = "#9AA3B5") -> QIcon:
    """Icono de lápiz para renombrar o editar."""

    def draw(p: QPainter, s: float) -> None:
        pen = QPen(QColor(color), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        path = QPainterPath()
        path.moveTo(s * 0.22, s * 0.78)
        path.lineTo(s * 0.26, s * 0.60)
        path.lineTo(s * 0.66, s * 0.20)
        path.lineTo(s * 0.80, s * 0.34)
        path.lineTo(s * 0.40, s * 0.74)
        path.closeSubpath()
        p.drawPath(path)

    return _render_icon(18, draw)


def make_duplicate_icon(color: str = "#9AA3B5") -> QIcon:
    """Icono de duplicar (dos tarjetas superpuestas)."""

    def draw(p: QPainter, s: float) -> None:
        pen = QPen(QColor(color), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(s * 0.34, s * 0.34, s * 0.46, s * 0.46), 2.5, 2.5)
        p.drawLine(QPointF(s * 0.20, s * 0.62), QPointF(s * 0.20, s * 0.22))
        p.drawLine(QPointF(s * 0.20, s * 0.22), QPointF(s * 0.62, s * 0.22))

    return _render_icon(18, draw)


def make_trash_icon(color: str = "#E06C6C") -> QIcon:
    """Icono minimalista de papelera para eliminar."""

    def draw(p: QPainter, s: float) -> None:
        pen = QPen(QColor(color), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(s * 0.20, s * 0.28), QPointF(s * 0.80, s * 0.28))
        p.drawLine(QPointF(s * 0.38, s * 0.18), QPointF(s * 0.62, s * 0.18))
        p.drawRoundedRect(QRectF(s * 0.28, s * 0.28, s * 0.44, s * 0.54), 2.5, 2.5)
        p.drawLine(QPointF(s * 0.43, s * 0.42), QPointF(s * 0.43, s * 0.68))
        p.drawLine(QPointF(s * 0.57, s * 0.42), QPointF(s * 0.57, s * 0.68))

    return _render_icon(18, draw)


def make_arrow_up_icon(color: str = "#9AA3B5") -> QIcon:
    """Flecha minimalista hacia arriba para reordenar bloques."""

    def draw(p: QPainter, s: float) -> None:
        pen = QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.drawLine(QPointF(s * 0.50, s * 0.24), QPointF(s * 0.50, s * 0.78))
        p.drawLine(QPointF(s * 0.28, s * 0.46), QPointF(s * 0.50, s * 0.24))
        p.drawLine(QPointF(s * 0.72, s * 0.46), QPointF(s * 0.50, s * 0.24))

    return _render_icon(16, draw)


def make_arrow_down_icon(color: str = "#9AA3B5") -> QIcon:
    """Flecha minimalista hacia abajo para reordenar bloques."""

    def draw(p: QPainter, s: float) -> None:
        pen = QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.drawLine(QPointF(s * 0.50, s * 0.22), QPointF(s * 0.50, s * 0.76))
        p.drawLine(QPointF(s * 0.28, s * 0.54), QPointF(s * 0.50, s * 0.76))
        p.drawLine(QPointF(s * 0.72, s * 0.54), QPointF(s * 0.50, s * 0.76))

    return _render_icon(16, draw)


def make_grip_icon(color: str = "#5D6678") -> QIcon:
    """Agarre de 6 puntos indicando que la tarjeta se puede arrastrar."""

    def draw(p: QPainter, s: float) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(color))
        r = s * 0.075
        for x in (0.36, 0.64):
            for y in (0.26, 0.50, 0.74):
                p.drawEllipse(QPointF(s * x, s * y), r, r)

    return _render_icon(16, draw)


def make_pause_icon(color: str = "#111318") -> QIcon:
    """Icono de pausa minimalista (dos barras redondeadas)."""

    def draw(p: QPainter, s: float) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(color))
        p.drawRoundedRect(QRectF(s * 0.25, s * 0.20, s * 0.18, s * 0.60), 2.0, 2.0)
        p.drawRoundedRect(QRectF(s * 0.57, s * 0.20, s * 0.18, s * 0.60), 2.0, 2.0)

    return _render_icon(18, draw)


def make_stop_icon(color: str = "#ECEFF4") -> QIcon:
    """Icono de detener minimalista (cuadrado redondeado)."""

    def draw(p: QPainter, s: float) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(color))
        p.drawRoundedRect(QRectF(s * 0.24, s * 0.24, s * 0.52, s * 0.52), 2.5, 2.5)

    return _render_icon(18, draw)


def make_volume_icon(color: str = "#9AA3B5") -> QIcon:
    """Icono minimalista de altavoz/volumen."""

    def draw(p: QPainter, s: float) -> None:
        pen = QPen(QColor(color), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)

        speaker = QPainterPath()
        speaker.moveTo(s * 0.18, s * 0.40)
        speaker.lineTo(s * 0.34, s * 0.40)
        speaker.lineTo(s * 0.54, s * 0.24)
        speaker.lineTo(s * 0.54, s * 0.76)
        speaker.lineTo(s * 0.34, s * 0.60)
        speaker.lineTo(s * 0.18, s * 0.60)
        speaker.closeSubpath()
        p.drawPath(speaker)

        p.drawArc(QRectF(s * 0.52, s * 0.34, s * 0.24, s * 0.32), -45 * 16, 90 * 16)
        p.drawArc(QRectF(s * 0.56, s * 0.22, s * 0.32, s * 0.56), -48 * 16, 96 * 16)

    return _render_icon(18, draw)
