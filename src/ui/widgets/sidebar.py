"""Barra lateral izquierda desplegable/colapsable para navegar entre vistas."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QParallelAnimationGroup, QPropertyAnimation, QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from src import __app_name__, __version__
from src.ui.icons import (
    make_app_icon,
    make_editor_icon,
    make_sidebar_toggle_icon,
    make_songs_icon,
)

VIEW_SONGS = "songs"
VIEW_EDITOR = "editor"

SIDEBAR_EXPANDED_WIDTH = 224
SIDEBAR_COLLAPSED_WIDTH = 64

_ICON_MUTED = "#9AA3B5"
_ICON_ACTIVE = "#F2BE5C"


class CollapsibleSidebar(QFrame):
    """Barra lateral minimalista con modo expandido (icono + texto) y contraído (solo iconos)."""

    view_selected = Signal(str)
    collapsed_changed = Signal(bool)

    def __init__(
        self,
        *,
        collapsed: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")

        self._collapsed = collapsed
        self._active_view = VIEW_SONGS
        self._animation_group: QParallelAnimationGroup | None = None

        self._build_ui()
        self._apply_collapsed_state(collapsed=self._collapsed, animate=False)
        self.set_active_view(VIEW_SONGS)

    @property
    def is_collapsed(self) -> bool:
        return self._collapsed

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 14, 10, 12)
        root.setSpacing(6)

        # Cabecera: marca + botón colapsar/expandir.
        self._header_row = QHBoxLayout()
        self._header_row.setContentsMargins(4, 0, 2, 10)
        self._header_row.setSpacing(8)

        self._brand_icon_label = QLabel(self)
        self._brand_icon_label.setPixmap(make_app_icon().pixmap(QSize(26, 26)))
        self._brand_icon_label.setFixedSize(26, 26)

        self._brand_text_box = QWidget(self)
        brand_text_layout = QVBoxLayout(self._brand_text_box)
        brand_text_layout.setContentsMargins(0, 0, 0, 0)
        brand_text_layout.setSpacing(0)

        self._brand_title = QLabel(__app_name__, self._brand_text_box)
        self._brand_title.setObjectName("BrandTitle")
        self._brand_subtitle = QLabel("Metrónomo de piano", self._brand_text_box)
        self._brand_subtitle.setObjectName("BrandSubtitle")
        brand_text_layout.addWidget(self._brand_title)
        brand_text_layout.addWidget(self._brand_subtitle)

        self._toggle_btn = QPushButton(self)
        self._toggle_btn.setObjectName("SidebarToggleBtn")
        self._toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._toggle_btn.setIconSize(QSize(18, 18))
        self._toggle_btn.clicked.connect(self.toggle_collapsed)

        self._header_row.addWidget(self._brand_icon_label)
        self._header_row.addWidget(self._brand_text_box, 1)
        self._header_row.addWidget(self._toggle_btn)
        root.addLayout(self._header_row)

        # Botones de navegación (2 vistas principales).
        self._songs_btn = self._create_nav_button(VIEW_SONGS, "Canciones")
        self._editor_btn = self._create_nav_button(VIEW_EDITOR, "Editor y Reproductor")

        root.addWidget(self._songs_btn)
        root.addWidget(self._editor_btn)
        root.addStretch(1)

        # Pie discreto con versión.
        self._version_label = QLabel(f"v{__version__}", self)
        self._version_label.setObjectName("VersionLabel")
        self._version_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
        root.addWidget(self._version_label)

    def _create_nav_button(self, view_id: str, label: str) -> QPushButton:
        btn = QPushButton(self)
        btn.setProperty("navButton", True)
        btn.setProperty("active", False)
        btn.setProperty("collapsed", False)
        btn.setProperty("fullText", label)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setIconSize(QSize(19, 19))
        btn.setMinimumHeight(40)
        btn.setToolTip(label)
        btn.clicked.connect(lambda _checked=False, v=view_id: self._on_nav_clicked(v))
        return btn

    def _on_nav_clicked(self, view_id: str) -> None:
        self.set_active_view(view_id)
        self.view_selected.emit(view_id)

    def set_active_view(self, view_id: str) -> None:
        """Actualiza el resaltado visual de la vista activa."""
        self._active_view = view_id
        for btn, vid, icon_fn in (
            (self._songs_btn, VIEW_SONGS, make_songs_icon),
            (self._editor_btn, VIEW_EDITOR, make_editor_icon),
        ):
            is_active = vid == view_id
            btn.setProperty("active", is_active)
            btn.setIcon(icon_fn(_ICON_ACTIVE if is_active else _ICON_MUTED))
            self._repolish(btn)

    def toggle_collapsed(self) -> None:
        self.set_collapsed(not self._collapsed, animate=True)

    def set_collapsed(self, collapsed: bool, *, animate: bool = True) -> None:
        if self._collapsed == collapsed:
            return
        self._collapsed = collapsed
        self._apply_collapsed_state(collapsed=collapsed, animate=animate)
        self.collapsed_changed.emit(self._collapsed)

    def _apply_collapsed_state(self, *, collapsed: bool, animate: bool) -> None:
        target_width = SIDEBAR_COLLAPSED_WIDTH if collapsed else SIDEBAR_EXPANDED_WIDTH

        self._brand_icon_label.setVisible(not collapsed)
        self._brand_text_box.setVisible(not collapsed)
        self._version_label.setVisible(not collapsed)
        self._header_row.setAlignment(
            Qt.AlignmentFlag.AlignCenter if collapsed else Qt.AlignmentFlag.AlignVCenter
        )

        self._toggle_btn.setIcon(make_sidebar_toggle_icon(collapsed, _ICON_MUTED))
        self._toggle_btn.setToolTip(
            "Expandir barra lateral" if collapsed else "Contraer barra lateral"
        )

        for btn in (self._songs_btn, self._editor_btn):
            full_text = str(btn.property("fullText"))
            btn.setText("" if collapsed else f"  {full_text}")
            btn.setProperty("collapsed", collapsed)
            self._repolish(btn)

        if animate:
            if self._animation_group is not None:
                self._animation_group.stop()
            start_width = self.width() or target_width
            anim_min = QPropertyAnimation(self, b"minimumWidth", self)
            anim_min.setDuration(150)
            anim_min.setStartValue(start_width)
            anim_min.setEndValue(target_width)
            anim_min.setEasingCurve(QEasingCurve.Type.OutCubic)

            anim_max = QPropertyAnimation(self, b"maximumWidth", self)
            anim_max.setDuration(150)
            anim_max.setStartValue(start_width)
            anim_max.setEndValue(target_width)
            anim_max.setEasingCurve(QEasingCurve.Type.OutCubic)

            group = QParallelAnimationGroup(self)
            group.addAnimation(anim_min)
            group.addAnimation(anim_max)
            self._animation_group = group
            group.start()
        else:
            self.setMinimumWidth(target_width)
            self.setMaximumWidth(target_width)

    @staticmethod
    def _repolish(widget: QWidget) -> None:
        widget.style().unpolish(widget)
        widget.style().polish(widget)
        widget.update()
