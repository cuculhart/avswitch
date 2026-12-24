"""Monitor card widget: 3-row layout per UI mock."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QSizePolicy, QVBoxLayout, QWidget,
)

from ..backends.base import Monitor, Mode

ROTATION_KEYS = ("normal", "left", "right", "inverted")


class MonitorCard(QFrame):
    changed = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.monitor: Monitor | None = None
        self.setFrameShape(QFrame.StyledPanel)
        self.setStyleSheet(
            "MonitorCard { border: 1px solid #ddd; border-radius: 8px;"
            " background: white; }"
            "MonitorCard[off='true'] { opacity: 0.55; }"
        )
        self._build()
        self.setProperty("off", False)

    # ------------------------------------------------------------------
    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(4)

        # row1: icon + name
        row1 = QHBoxLayout()
        icon = QLabel("▭")
        icon.setStyleSheet("font-size: 20px; color: #555;")
        row1.addWidget(icon)
        self.name_label = QLabel("—")
        self.name_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        row1.addWidget(self.name_label)
        row1.addStretch(1)
        root.addLayout(row1)

        # row2: status + ON/OFF toggle
        row2 = QHBoxLayout()
        self.status_label = QLabel("")
        self.status_label.setStyleSheet(
            "font-size: 11px; color: #2e7d32; background: #e8f5e9;"
            " padding: 2px 8px; border-radius: 8px;"
        )
        row2.addWidget(self.status_label)
        row2.addStretch(1)
        self.primary_check = QCheckBox(self.tr("プライマリ"))
        self.primary_check.setStyleSheet("font-size: 11px;")
        self.primary_check.toggled.connect(self._on_change)
        row2.addWidget(self.primary_check)
        self.enabled_check = QCheckBox(self.tr("使用"))
        self.enabled_check.setChecked(True)
        self.enabled_check.toggled.connect(self._on_toggle)
        row2.addWidget(self.enabled_check)
        root.addLayout(row2)

        # rows 3+: properties grid
        grid = QGridLayout()
        grid.setVerticalSpacing(6)
        grid.setHorizontalSpacing(8)
        root.addLayout(grid)
        self.grid = grid

        def add_row(label: str, widget: QWidget) -> None:
            lab = QLabel(label)
            lab.setStyleSheet("font-size: 12px; color: #555;")
            grid.addWidget(lab, grid.rowCount(), 0)
            grid.addWidget(widget, grid.rowCount() - 1, 1)

        self.mode_combo = QComboBox()
        self.mode_combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.mode_combo.currentIndexChanged.connect(self._on_change)
        add_row(self.tr("解像度"), self.mode_combo)

        self.rotation_combo = QComboBox()
        rotation_labels = {
            "normal": self.tr("水平"),
            "left": self.tr("左90°"),
            "right": self.tr("右90°"),
            "inverted": self.tr("180°"),
        }
        for key in ROTATION_KEYS:
            self.rotation_combo.addItem(rotation_labels[key], key)
        self.rotation_combo.currentIndexChanged.connect(self._on_change)
        add_row(self.tr("向き"), self.rotation_combo)

        self.order_combo = QComboBox()
        self.order_combo.currentIndexChanged.connect(self._on_change)
        add_row(self.tr("並び順"), self.order_combo)

        self.mirror_combo = QComboBox()
        self.mirror_combo.setVisible(False)
        self.mirror_combo.currentIndexChanged.connect(self._on_change)
        add_row(self.tr("ミラー元"), self.mirror_combo)

        self._ws_capable = False
        self.ws_combo = QComboBox()
        self.ws_combo.setEnabled(False)
        self.ws_combo.addItem(self.tr("この DE では利用できません"))
        add_row(self.tr("表示内容"), self.ws_combo)

    # ------------------------------------------------------------------
    def set_monitor(self, m: Monitor, order: int, order_max: int,
                    mirror_sources: list[str],
                    ws_options: list[str] | None = None) -> None:
        """Populate card from backend Monitor."""
        self.monitor = m
        self._ws_capable = bool(ws_options)
        if ws_options:
            self.ws_combo.blockSignals(True)
            self.ws_combo.clear()
            for name in ws_options:
                self.ws_combo.addItem(name)
            self.ws_combo.blockSignals(False)
        self.name_label.setText(m.display_name)

        if m.connected:
            self.status_label.setText(
                self.tr("接続中") + (self.tr(" / プライマリ") if m.primary else "")
            )
            self.status_label.setStyleSheet(
                "font-size: 11px; color: #2e7d32; background: #e8f5e9;"
                " padding: 2px 8px; border-radius: 8px;"
            )
        else:
            self.status_label.setText(self.tr("未接続"))
            self.status_label.setStyleSheet(
                "font-size: 11px; color: #999; background: #eee;"
                " padding: 2px 8px; border-radius: 8px;"
            )

        # resolution/rate combo
        self.mode_combo.blockSignals(True)
        self.mode_combo.clear()
        for mode in m.modes:
            self.mode_combo.addItem(mode.label, mode)
        # select current
        idx = 0
        if m.mode is not None:
            for i, mode in enumerate(m.modes):
                if (mode.width == m.mode.width
                        and mode.height == m.mode.height
                        and abs(mode.refresh_rate - m.mode.refresh_rate) < 0.01):
                    idx = i
                    break
        self.mode_combo.setCurrentIndex(idx)
        self.mode_combo.blockSignals(False)

        # rotation
        self.rotation_combo.blockSignals(True)
        ri = self.rotation_combo.findData(m.rotation)
        self.rotation_combo.setCurrentIndex(max(0, ri))
        self.rotation_combo.blockSignals(False)

        # order combo
        self.order_combo.blockSignals(True)
        self.order_combo.clear()
        for i in range(1, order_max + 1):
            self.order_combo.addItem(str(i), i)
        self.order_combo.setCurrentIndex(min(order - 1, order_max - 1))
        self.order_combo.blockSignals(False)

        # mirror sources
        self.mirror_combo.blockSignals(True)
        self.mirror_combo.clear()
        for name in mirror_sources:
            self.mirror_combo.addItem(name, name)
        self.mirror_combo.blockSignals(False)

        # enabled state
        self.enabled_check.blockSignals(True)
        self.enabled_check.setChecked(m.enabled and m.connected)
        self.enabled_check.setEnabled(m.connected)
        self.enabled_check.blockSignals(False)
        self._apply_off_style()

        self.primary_check.blockSignals(True)
        self.primary_check.setChecked(m.primary)
        self.primary_check.blockSignals(False)

    # ------------------------------------------------------------------
    def _on_toggle(self, _checked: bool) -> None:
        self._apply_off_style()
        self._on_change()

    def _apply_off_style(self) -> None:
        off = not (self.monitor and self.monitor.connected
                   and self.enabled_check.isChecked())
        self.setProperty("off", off)
        self.style().unpolish(self)
        self.style().polish(self)
        for w in (self.mode_combo, self.rotation_combo, self.order_combo,
                  self.mirror_combo, self.ws_combo, self.primary_check):
            w.setEnabled(not off and (w is not self.ws_combo))
        self.ws_combo.setEnabled(self._ws_capable and not off)

    def _on_change(self) -> None:
        self.changed.emit()

    # ------------------------------------------------------------------
    def values(self) -> dict:
        mode = self.mode_combo.currentData()
        return {
            "enabled": bool(self.monitor and self.monitor.connected
                            and self.enabled_check.isChecked()),
            "mode": mode,
            "rotation": self.rotation_combo.currentData(),
            "order": self.order_combo.currentData() or 1,
            "primary": self.primary_check.isChecked(),
            "mirror_of": self.mirror_combo.currentData(),
            "workspace": self.ws_combo.currentIndex(),
        }

    def set_mirror_mode(self, visible: bool, sources: list[str]) -> None:
        self.mirror_combo.setVisible(visible)
        if visible and self.monitor:
            self.mirror_combo.blockSignals(True)
            self.mirror_combo.clear()
            for name in sources:
                if name != self.monitor.name:
                    self.mirror_combo.addItem(name, name)
            self.mirror_combo.blockSignals(False)
