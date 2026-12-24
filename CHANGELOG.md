# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.3.0] - 2026-12-24

### Added

- Product name **SHIRUBAL** (SHIRUBE/bal — "signal guidepost that carries
  the streams") adopted for the About dialog, window/tray title and the
  `.desktop` entry; the command and package name stay `avswitch`
- **Freedesktop theme icons** on buttons and tray actions
  (`view-refresh` / `document-save` / `dialog-ok-apply` / `help-about` /
  `media-playback-start` / `audio-volume-high` / `application-exit` …),
  following the Mint icon theme with graceful fallback

## [0.2.1] - 2026-12-24

### Fixed

- Detected display mode was not reflected on the mode buttons
  (`_set_mode` never synced the checked state) (BUG-009)

## [0.2.0] - 2026-12-24

### Added

- **DE support**: DE detection (`de.py`); Cinnamon backend via
  `org.Cinnamon` D-Bus (workspace listing/activation, best-effort);
  XFCE persistence via `xfconf-query` (`/avswitch` profile)
- **i18n**: JP/EN switching — all UI strings externalized
  (`tr()` + `.ts`/`.qm`), OS-locale detection on first launch,
  manual override persisted and selectable from tray menu
- **Icon**: `avswitch.svg` for tray, window, About and .desktop
- **Hotplug**: auto-refresh on monitor plug/unplug via
  `/sys/class/drm` connector status polling
- **Display**: actual display mode detection on refresh
  (Single / Mirror / Extend inferred from enabled monitors'
  positions and resolutions)
- **Audio tab**: About button added
- **Packaging**: `packaging/build-deb.sh` produces
  `dist/avswitch-x.y.z-amd64.deb` (PySide6 vendored, ~57 MB)

### Fixed

- Black screen after DE-switch login caused by stale
  `monitors.xml` (eDP-1 OFF + HDMI @120Hz modeset failure);
  XFCE `ActiveProfile` now backed by real profile data (BUG-006)
- Raw `<span>` markup shown on audio buttons (BUG-007)
- Startup display mode not matching actual state (BUG-008)

## [0.1.0] - 2026-12-24

First functional release. Tray-resident display & audio output switcher
for Linux Mint-family X11 desktops (Cinnamon / MATE / XFCE).

### Added

- **Display**: per-monitor cards (status, ON/OFF toggle, properties),
  resolution/refresh-rate/rotation/order/primary control,
  display modes (Extend / Mirror / Single) with ON-count validation
- **Display helpers**: auto mode selection by monitor count,
  exclusive primary checkbox, common-resolution selection for mirror mode
- **Audio**: default sink selection, inactive card profile activation
  (e.g. HDMI), volume slider (0-100%), mute toggle,
  synthesized guitar test tone (A major, p-i-m-i-a-i-m-i arpeggio)
- **Profiles**: save & apply combined display + audio configurations
  (JSON under `~/.config/avswitch/profiles/`)
- **General**: system tray with autostart toggle, single-instance
  (re-launch raises window), About dialog, "rescan system" button

### Fixed during development

- `Screen` line in xrandr output misparsed as a monitor
- pactl locale-dependent output (now forced to `LC_ALL=C`)
- Single-mode apply reverted to Extend on refresh, disabling Apply
- HDMI sink not listed when card profile was analog-only
  (resolved via card profile switching UI)
- Profile save silently failing (non-serializable Mode object)
- Startup crash (refresh_btn referenced before creation)

### Known limitations

- Layout position is order-based (free X/Y positioning not yet supported)
- Workspace-per-monitor assignment is Cinnamon-only and not yet implemented
- i18n (JP/EN switch) is prepared via `tr()` but translations not shipped
- `.deb` packaging not yet available
