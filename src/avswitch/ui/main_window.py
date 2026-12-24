"""Main window: video tab + audio tab."""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QMainWindow, QMessageBox, QPushButton, QScrollArea,
    QSlider, QTabWidget, QVBoxLayout, QWidget,
)

from .. import __version__, APP_NAME, APP_TITLE
from ..audio import candidate_profiles, list_cards, list_sinks, \
    profile_kind, profile_sink_hint, set_card_profile, set_default_sink, \
    set_mute, set_volume, test_tone, type_label
from ..backends.base import Monitor, Mode
from ..backends.xrandr import XrandrBackend
from ..backends import cinnamon, xfce
from ..config import Config
from ..de import detect_de
from .monitor_card import MonitorCard

MODE_KEYS = ("extend", "mirror", "single")


def _theme_icon(*names: str) -> QIcon:
    for n in names:
        icon = QIcon.fromTheme(n)
        if not icon.isNull():
            return icon
    return QIcon()


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(self.tr("About"))
        self.setFixedSize(340, 280)
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignCenter)
        lay.setSpacing(10)

        from pathlib import Path
        icon = QLabel()
        svg = Path(__file__).parent.parent / "resources" / "avswitch.svg"
        if svg.exists():
            icon.setPixmap(QIcon(str(svg)).pixmap(48, 48))
        else:
            icon.setText("▭")
            icon.setStyleSheet("font-size: 40px; color: #4a90d9;")
        icon.setAlignment(Qt.AlignCenter)
        lay.addWidget(icon)

        name = QLabel(APP_NAME)
        name.setAlignment(Qt.AlignCenter)
        name.setStyleSheet("font-weight: bold; font-size: 15px;")
        lay.addWidget(name)

        title = QLabel(APP_TITLE)
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 12px; color: #555;")
        lay.addWidget(title)

        desc = QLabel(
            self.tr("X11系デスクトップ（Cinnamon / MATE / XFCE など）向けの\n"
                    "映像・音声出力切替ツール"))
        desc.setAlignment(Qt.AlignCenter)
        desc.setWordWrap(True)
        desc.setStyleSheet("font-size: 12px; color: #555;")
        lay.addWidget(desc)

        ver = QLabel(f"Version {__version__}")
        ver.setAlignment(Qt.AlignCenter)
        ver.setStyleSheet("color: #777;")
        lay.addWidget(ver)

        link = QLabel('<a href="https://cuculhart.com">https://cuculhart.com</a>')
        link.setAlignment(Qt.AlignCenter)
        link.setOpenExternalLinks(True)
        lay.addWidget(link)

        btn = QPushButton(self.tr("閉じる"))
        btn.setDefault(True)
        btn.clicked.connect(self.accept)
        lay.addWidget(btn, alignment=Qt.AlignCenter)


class AudioDeviceButton(QPushButton):
    def __init__(self, sink, parent=None):
        super().__init__(parent)
        self.sink = sink
        self.setCheckable(True)
        self.setAutoExclusive(True)
        icon = {"speaker": "🔊", "hdmi": "🖥️", "usb": "🎧",
                "bluetooth": "📶"}.get(sink.device_type, "🔈")
        self.setText(
            f"{icon}  {sink.description}\n"
            f"     {type_label(sink.device_type)}"
        )
        self.setStyleSheet(
            "QPushButton { text-align: left; padding: 10px 12px;"
            " border: 1px solid #ddd; border-radius: 8px; background: white; }"
            "QPushButton:checked { border: 2px solid #4a90d9;"
            " background: #f0f7ff; }"
        )


class AudioProfileButton(QPushButton):
    """Selectable entry for an inactive card profile (e.g. HDMI)."""
    def __init__(self, card_name: str, profile, parent=None):
        super().__init__(parent)
        self.card_name = card_name
        self.profile = profile
        self.setCheckable(True)
        self.setAutoExclusive(True)
        kind = profile_kind(profile.name)
        icon = {"speaker": "🔊", "hdmi": "🖥️", "usb": "🎧",
                "bluetooth": "📶"}.get(kind, "🔈")
        self.setText(
            f"{icon}  {profile.description}\n"
            f"     {self.tr('選択して有効化')}"
        )
        self.setStyleSheet(
            "QPushButton { text-align: left; padding: 10px 12px;"
            " border: 1px dashed #999; border-radius: 8px; background: #fcfcfc; }"
            "QPushButton:checked { border: 2px solid #4a90d9;"
            " background: #f0f7ff; }"
        )


class MainWindow(QMainWindow):
    def __init__(self, config: Config, parent=None):
        super().__init__(parent)
        self.config = config
        self.backend = XrandrBackend()
        self.de = detect_de()
        self.monitors: list[Monitor] = []
        self.cards: list[MonitorCard] = []
        self.sinks = []
        self.display_mode = "extend"

        self.setWindowTitle(APP_NAME)
        self.resize(1060, 640)
        self._build_ui()
        self.refresh()
        self._load_last_audio()

        # hotplug detection: poll DRM connector status (cheap file reads)
        self._drm_sig = self._read_drm_status()
        self._hotplug_timer = QTimer(self)
        self._hotplug_timer.setInterval(2000)
        self._hotplug_timer.timeout.connect(self._poll_hotplug)
        self._hotplug_timer.start()

    @staticmethod
    def _read_drm_status() -> tuple:
        import glob
        sig = []
        try:
            for p in sorted(glob.glob("/sys/class/drm/card*-*/status")):
                with open(p) as f:
                    sig.append((p, f.read().strip()))
        except OSError:
            pass
        return tuple(sig)

    def _poll_hotplug(self) -> None:
        sig = self._read_drm_status()
        if sig and sig != self._drm_sig:
            self._drm_sig = sig
            self.refresh()

    # ==================================================================
    # UI construction
    # ==================================================================
    def _build_ui(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.refresh_btn = QPushButton(
            _theme_icon("view-refresh", "gtk-refresh"),
            self.tr("システム構成を再取得"))
        self.refresh_btn.clicked.connect(self.refresh)

        # tabs + refresh button
        self._build_video_page()
        self._build_audio_page()

        self.video_page = QWidget()
        vl = QVBoxLayout(self.video_page)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.addWidget(self._video_container)

        self.audio_page = QWidget()
        al = QVBoxLayout(self.audio_page)
        al.setContentsMargins(0, 0, 0, 0)
        al.addWidget(self._audio_container)

        header = QWidget()
        h = QHBoxLayout(header)
        h.setContentsMargins(12, 8, 12, 0)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.video_page, self.tr("映像出力"))
        self.tabs.addTab(self.audio_page, self.tr("音声出力"))
        h.addWidget(self.tabs, 1)
        root.addWidget(header)

        self.setCentralWidget(central)

    def _build_video_page(self) -> None:
        self._video_container = QWidget()
        lay = QVBoxLayout(self._video_container)
        lay.setContentsMargins(12, 10, 12, 10)

        self.mode_labels = {
            "extend": self.tr("拡張"),
            "mirror": self.tr("ミラー"),
            "single": self.tr("シングル"),
        }
        self.mode_descs = {
            "extend": self.tr("モニターを横に並べて拡張します"),
            "mirror": self.tr("すべてのモニターに同じ画面を表示します"),
            "single": self.tr("1台のモニターのみを使用します"),
        }
        # mode selector
        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel(self.tr("表示モード:")))
        self.mode_btns: dict[str, QPushButton] = {}
        for key in MODE_KEYS:
            b = QPushButton(self.mode_labels[key])
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.clicked.connect(lambda _=False, k=key: self._set_mode(k))
            self.mode_btns[key] = b
            mode_row.addWidget(b)
        self.mode_desc = QLabel(self.mode_descs["extend"])
        self.mode_desc.setStyleSheet("color: #888; font-size: 11px;")
        mode_row.addWidget(self.mode_desc)
        mode_row.addStretch(1)
        lay.addLayout(mode_row)
        self.mode_btns["extend"].setChecked(True)

        # monitor cards (3 columns, wrap, scrollable)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        self.cards_row = QWidget()
        self.cards_layout = QGridLayout(self.cards_row)
        self.cards_layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.cards_layout.setSpacing(10)
        scroll.setWidget(self.cards_row)
        lay.addWidget(scroll, 1)

        # bottombar
        bar = QHBoxLayout()
        bar.addWidget(QLabel(self.tr("プロファイル:")))
        self.profile_combo = QComboBox()
        self.profile_combo.setMinimumWidth(140)
        self.profile_combo.activated.connect(self._apply_profile)
        bar.addWidget(self.profile_combo)
        self.warn_label = QLabel("")
        self.warn_label.setStyleSheet("color: #c0392b; font-size: 11px;")
        bar.addWidget(self.warn_label, 1)
        bar.addSpacing(24)
        bar.addWidget(self.refresh_btn)
        bar.addSpacing(8)
        self.save_btn = QPushButton(
            _theme_icon("document-save"), self.tr("保存"))
        self.save_btn.clicked.connect(self._save_profile)
        bar.addWidget(self.save_btn)
        self.apply_btn = QPushButton(
            _theme_icon("dialog-ok-apply", "dialog-apply",
                        "object-select", "emblem-ok"),
            self.tr("適用"))
        self.apply_btn.setDefault(True)
        self.apply_btn.clicked.connect(self._apply_video)
        bar.addWidget(self.apply_btn)
        about_btn = QPushButton(
            _theme_icon("help-about"), self.tr("About"))
        about_btn.clicked.connect(lambda: AboutDialog(self).exec())
        bar.addWidget(about_btn)
        lay.addLayout(bar)

    def _build_audio_page(self) -> None:
        self._audio_container = QWidget()
        lay = QVBoxLayout(self._audio_container)
        lay.setContentsMargins(12, 10, 12, 10)

        # volume + mute row
        vol_row = QHBoxLayout()
        vol_icon = QLabel()
        _pm = _theme_icon("audio-volume-high").pixmap(16, 16)
        if _pm.isNull():
            vol_icon.setText("🔊")
        else:
            vol_icon.setPixmap(_pm)
        vol_row.addWidget(vol_icon)
        self.volume_slider = QSlider(Qt.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(100)
        self.volume_slider.valueChanged.connect(self._on_volume)
        vol_row.addWidget(self.volume_slider, 1)
        self.volume_label = QLabel("100%")
        self.volume_label.setFixedWidth(40)
        vol_row.addWidget(self.volume_label)
        self.mute_check = QCheckBox(self.tr("ミュート"))
        self.mute_check.toggled.connect(self._on_mute)
        vol_row.addWidget(self.mute_check)
        lay.addLayout(vol_row)

        # device grid
        self.audio_grid = QGridLayout()
        self.audio_grid.setSpacing(8)
        lay.addLayout(self.audio_grid)
        lay.addStretch(1)

        bar = QHBoxLayout()
        self.test_btn = QPushButton(
            _theme_icon("media-playback-start", "media-play"),
            self.tr("テスト再生"))
        self.test_btn.clicked.connect(self._test_tone)
        bar.addWidget(self.test_btn)
        bar.addStretch(1)
        about_btn = QPushButton(
            _theme_icon("help-about"), self.tr("About"))
        about_btn.clicked.connect(lambda: AboutDialog(self).exec())
        bar.addWidget(about_btn)
        lay.addLayout(bar)

    # ==================================================================
    # Refresh / populate
    # ==================================================================
    def refresh(self) -> None:
        try:
            self.monitors = self.backend.list_monitors()
        except RuntimeError as e:
            QMessageBox.warning(self, APP_NAME, str(e))
            self.monitors = []
        self._rebuild_cards()
        self._rebuild_audio()
        self._reload_profiles()
        self._validate()

    def _rebuild_cards(self) -> None:
        # clear old cards
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.cards = []

        connected = [m for m in self.monitors if m.connected]
        connected.sort(key=lambda m: m.position[0])
        order_max = max(1, len(connected))

        def add_card(card: MonitorCard) -> None:
            idx = len(self.cards)
            self.cards.append(card)
            self.cards_layout.addWidget(card, idx // 3, idx % 3)

        # workspace assignment only on capable DEs (Cinnamon)
        ws_options = None
        if self.de.workspace_per_monitor and self.de.name == "cinnamon":
            ws_options = cinnamon.list_workspace_names() or [
                self.tr("デスクトップ %1").arg(i + 1)
                for i in range(cinnamon.workspace_count())
            ]

        for i, m in enumerate(connected, 1):
            card = MonitorCard()
            sources = [x.name for x in connected]
            card.set_monitor(m, order=i, order_max=order_max,
                             mirror_sources=sources,
                             ws_options=ws_options)
            card.changed.connect(self._validate)
            card.primary_check.toggled.connect(
                lambda checked, c=card: self._on_primary_toggled(c, checked))
            add_card(card)
        # disconnected monitors shown too (dimmed)
        for m in self.monitors:
            if not m.connected:
                card = MonitorCard()
                card.set_monitor(m, order=1, order_max=1, mirror_sources=[])
                card.enabled_check.setEnabled(False)
                add_card(card)

        # auto-detect display mode from the actual current state, but
        # only when the monitor configuration changed — never override
        # the user's explicit selection on a plain refresh (BUG-002).
        sig = tuple(sorted(
            (m.name, m.enabled,
             (m.mode.width, m.mode.height) if m.mode else None,
             m.position)
            for m in connected))
        if sig != getattr(self, "_monitor_sig", None):
            self._monitor_sig = sig
            self._set_mode(self._detect_mode(connected))

    @staticmethod
    def _detect_mode(connected: list[Monitor]) -> str:
        on = [m for m in connected if m.enabled]
        if len(on) <= 1:
            return "single"
        positions = {m.position for m in on}
        sizes = {(m.mode.width, m.mode.height)
                 for m in on if m.mode is not None}
        if len(positions) == 1 and len(sizes) == 1:
            return "mirror"
        return "extend"

    def _rebuild_audio(self) -> None:
        while self.audio_grid.count():
            item = self.audio_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        try:
            self.sinks = list_sinks()
        except RuntimeError:
            self.sinks = []
        i = 0
        for sink in self.sinks:
            btn = AudioDeviceButton(sink)
            btn.setChecked(sink.is_default)
            btn.toggled.connect(self._on_sink_toggled)
            self.audio_grid.addWidget(btn, i // 2, i % 2)
            i += 1
        # offer inactive but available output profiles (e.g. HDMI) that
        # currently produce no sink
        active_kinds = {s.device_type for s in self.sinks}
        for card in list_cards():
            for prof in candidate_profiles(card):
                if prof.active:
                    continue
                kind = profile_kind(prof.name)
                if kind in active_kinds:
                    continue  # already represented by a live sink
                btn = AudioProfileButton(card.name, prof)
                btn.toggled.connect(self._on_profile_toggled)
                self.audio_grid.addWidget(btn, i // 2, i % 2)
                i += 1
        self._sync_volume_ui()

    def _sync_volume_ui(self) -> None:
        default = next((s for s in self.sinks if s.is_default), None)
        if default:
            self.volume_slider.blockSignals(True)
            self.volume_slider.setValue(min(default.volume, 100))
            self.volume_slider.blockSignals(False)
            self.volume_label.setText(f"{min(default.volume, 100)}%")
            self.mute_check.blockSignals(True)
            self.mute_check.setChecked(default.muted)
            self.mute_check.blockSignals(False)

    # ==================================================================
    # Events
    # ==================================================================
    def _on_tab_changed(self, idx: int) -> None:
        pass

    def _on_primary_toggled(self, card: MonitorCard, checked: bool) -> None:
        """Primary is exclusive — uncheck others."""
        if not checked:
            return
        for other in self.cards:
            if other is not card and other.monitor and other.monitor.connected:
                other.primary_check.setChecked(False)

    def _set_mode(self, key: str) -> None:
        self.display_mode = key
        btn = self.mode_btns.get(key)
        if btn is not None and not btn.isChecked():
            btn.setChecked(True)
        self.mode_desc.setText(self.mode_descs[key])
        # show mirror combo only in mirror mode
        for card in self.cards:
            card.set_mirror_mode(key == "mirror",
                                 [c.monitor.name for c in self.cards
                                  if c.monitor and c.monitor.connected])
        self._validate()

    def _validate(self) -> None:
        on = sum(
            1 for c in self.cards
            if c.monitor and c.monitor.connected and c.enabled_check.isChecked()
        )
        ok = True
        msg = ""
        if self.display_mode == "single":
            if on < 1:
                ok, msg = False, self.tr(
                    "シングルモードでは1台以上のモニターをONにしてください")
        else:
            if on < 2:
                ok, msg = False, self.tr(
                    "拡張/ミラーモードでは2台以上のモニターをONにしてください")
        self.warn_label.setText(msg)
        self.apply_btn.setEnabled(ok)
        self.save_btn.setEnabled(ok)

    # ------------------------------------------------------------------
    def _apply_video(self) -> None:
        # build monitor configs
        mons: list[Monitor] = []
        order_map: list[tuple[int, str]] = []
        primary_name = None
        mirror_of = {}

        for card in self.cards:
            if not card.monitor:
                continue
            v = card.values()
            m = Monitor(
                name=card.monitor.name,
                connected=card.monitor.connected,
                enabled=v["enabled"] and card.monitor.connected,
                mode=v["mode"],
                rotation=v["rotation"],
                primary=v["primary"],
                modes=card.monitor.modes,
            )
            mons.append(m)
            if m.enabled:
                order_map.append((v["order"], m.name))
                if v["primary"] and primary_name is None:
                    primary_name = m.name
                if self.display_mode == "mirror" and v.get("mirror_of"):
                    mirror_of[m.name] = v["mirror_of"]

        order_map.sort()
        order = [name for _, name in order_map]
        if primary_name is None and order:
            primary_name = order[0]

        ok = self.backend.apply(
            mons,
            display_mode=self.display_mode,
            order=order,
            mirror_of=mirror_of,
            primary=primary_name,
        )
        if ok:
            # DE-specific follow-ups (best effort)
            if self.de.name == "xfce":
                xfce.persist_layout(mons)
            if self.de.name == "cinnamon":
                conn_names = sorted(
                    (m.name for m in self.monitors if m.connected),
                    key=lambda n: next(
                        m.position[0] for m in self.monitors
                        if m.name == n))
                for card in self.cards:
                    if not card.monitor or not card.values().get("enabled"):
                        continue
                    ws = card.values().get("workspace", -1)
                    if ws is not None and ws >= 0:
                        mon_idx = conn_names.index(card.monitor.name) \
                            if card.monitor.name in conn_names else 0
                        cinnamon.activate_workspace(ws, mon_idx)
            self.refresh()
        else:
            detail = getattr(self.backend, "last_error", "") or ""
            QMessageBox.warning(
                self, APP_NAME,
                self.tr("ディスプレイ設定の適用に失敗しました。")
                + (f"\n\n{detail}" if detail else ""))

    # ------------------------------------------------------------------
    # Audio
    # ------------------------------------------------------------------
    def _on_sink_toggled(self, checked: bool) -> None:
        if not checked:
            return
        btn = self.sender()
        if btn and getattr(btn, "sink", None):
            set_default_sink(btn.sink.name)
            self.sinks = list_sinks()
            self._sync_volume_ui()

    def _on_profile_toggled(self, checked: bool) -> None:
        """Switch card profile to expose e.g. HDMI, then select its sink."""
        if not checked:
            return
        btn = self.sender()
        if not (btn and getattr(btn, "profile", None)):
            return
        prof = btn.profile
        if not set_card_profile(btn.card_name, prof.name):
            QMessageBox.warning(
                self, APP_NAME,
                self.tr("プロファイルの切り替えに失敗しました。"))
            btn.setChecked(False)
            return
        # pick the new sink created by this profile
        try:
            self.sinks = list_sinks()
        except RuntimeError:
            self.sinks = []
        hint = profile_sink_hint(prof.name)
        target = next(
            (s for s in self.sinks if hint and hint in s.name),
            self.sinks[0] if self.sinks else None,
        )
        if target:
            set_default_sink(target.name)
            self.sinks = list_sinks()
        self._rebuild_audio()

    def _default_sink(self):
        return next((s for s in self.sinks if s.is_default), None)

    def _on_volume(self, value: int) -> None:
        self.volume_label.setText(f"{value}%")
        sink = self._default_sink()
        if sink:
            set_volume(sink.name, value)
            sink.volume = value

    def _on_mute(self, muted: bool) -> None:
        sink = self._default_sink()
        if sink:
            set_mute(sink.name, muted)
            sink.muted = muted

    def _test_tone(self) -> None:
        if not test_tone():
            QMessageBox.information(
                self, APP_NAME,
                self.tr("テスト音声を再生できませんでした（paplay が必要です）。"))

    # ------------------------------------------------------------------
    # Profiles
    # ------------------------------------------------------------------
    def _reload_profiles(self) -> None:
        self.profile_combo.blockSignals(True)
        self.profile_combo.clear()
        self.profile_combo.addItem(self.tr("（プロファイルなし）"), None)
        for name in self.config.list_profiles():
            self.profile_combo.addItem(name, name)
        self.profile_combo.blockSignals(False)

    def _current_payload(self) -> dict:
        video = {"mode": self.display_mode, "monitors": {}}
        for card in self.cards:
            if card.monitor:
                v = card.values()
                m = v.get("mode")
                v["mode"] = (
                    {"width": m.width, "height": m.height,
                     "refresh_rate": m.refresh_rate}
                    if m is not None else None
                )
                video["monitors"][card.monitor.name] = v
        sink = self._default_sink()
        audio = {
            "sink": sink.name if sink else None,
            "volume": self.volume_slider.value(),
            "mute": self.mute_check.isChecked(),
        }
        return {"video": video, "audio": audio}

    def _apply_profile(self, index: int) -> None:
        name = self.profile_combo.itemData(index)
        if not name:
            return
        payload = self.config.load_profile(name)
        if not payload:
            return
        # audio first (safe)
        audio = payload.get("audio", {})
        if audio.get("sink"):
            set_default_sink(audio["sink"])
            self.sinks = list_sinks()
            self._sync_volume_ui()
        sink_name = audio.get("sink") or (
            self._default_sink().name if self._default_sink() else None)
        if audio.get("volume") is not None and sink_name:
            set_volume(sink_name, int(audio["volume"]))
        if audio.get("mute") is not None and sink_name:
            set_mute(sink_name, bool(audio["mute"]))
        self.refresh()
        # video: restore per-monitor values then apply
        video = payload.get("video", {})
        saved = video.get("monitors", {})
        for card in self.cards:
            if not card.monitor or card.monitor.name not in saved:
                continue
            v = saved[card.monitor.name]
            card.enabled_check.setChecked(bool(v.get("enabled")))
            md = v.get("mode")
            mode = Mode(md["width"], md["height"], md["refresh_rate"]) \
                if isinstance(md, dict) else md
            idx = card.mode_combo.findData(mode)
            if idx >= 0:
                card.mode_combo.setCurrentIndex(idx)
            ri = card.rotation_combo.findData(v.get("rotation", "normal"))
            if ri >= 0:
                card.rotation_combo.setCurrentIndex(ri)
            oi = card.order_combo.findData(v.get("order", 1))
            if oi >= 0:
                card.order_combo.setCurrentIndex(oi)
            card.primary_check.setChecked(bool(v.get("primary")))
        # display mode
        mode = video.get("mode", "extend")
        if mode in self.mode_btns:
            self.mode_btns[mode].setChecked(True)
            self._set_mode(mode)
        self._apply_video()

    def _save_profile(self) -> None:
        from PySide6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(
            self, APP_NAME, self.tr("プロファイル名:"))
        if ok and name.strip():
            self.config.save_profile(name.strip(), self._current_payload())
            self._reload_profiles()
            idx = self.profile_combo.findText(name.strip())
            if idx >= 0:
                self.profile_combo.setCurrentIndex(idx)

    def _load_last_audio(self) -> None:
        sink_name = self.config.get("last_sink")
        if sink_name:
            set_default_sink(sink_name)
            self._rebuild_audio()

    def closeEvent(self, event):
        sink = self._default_sink()
        if sink:
            self.config.set("last_sink", sink.name)
        super().closeEvent(event)
