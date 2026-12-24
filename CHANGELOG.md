# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
