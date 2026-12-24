# cuculhart AV Output Switcher for X11 「SHIRUBAL」

[日本語版 README はこちら](README.ja.md)

A tray-resident utility for Linux Mint–family desktops
(**Cinnamon / MATE / XFCE**, X11) that lets you switch **display and audio
outputs** from a GUI — no command line required.

## Features

### Video output

- Per-monitor cards showing connection status, ON/OFF toggle, and properties
- Enable/disable each monitor (`xrandr --output ... --off`)
- Resolution, refresh rate, rotation, layout order, primary display
- Display modes: **Extend / Mirror / Single**
  - Auto mode selection (single display → Single mode)
  - Exclusive primary selection
  - Mirror mode automatically picks a resolution supported by all monitors
- Validation: Single requires ≥1 monitor ON, Extend/Mirror requires ≥2

### Audio output

- Select the default output (internal speakers / HDMI / USB / Bluetooth)
- Inactive but available card profiles (e.g. HDMI) shown as selectable entries
- Volume slider + mute toggle
- Guitar test tone (A-major p-i-m-i-a-i-m-i arpeggio, synthesized)

### General

- Profiles: save and restore display + audio configurations
- Autostart on login (tray menu toggle)
- Single instance — re-launch raises the existing window
- About dialog (version, https://cuculhart.com)
- Refresh button rescans the system configuration
- Japanese / English UI (tray menu; applied on next launch)

## Requirements

- Linux Mint (Cinnamon / MATE) or Mint XFCE / Xubuntu — **X11 session**
- Python 3.10+, PySide6
- `xrandr` (x11-xserver-utils)
- `pactl` (PulseAudio or PipeWire via pipewire-pulse)
- `libxcb-cursor0` (required by Qt xcb platform plugin)
- `paplay` (optional, for the test tone)

## Install & run

### From source

```bash
python3 -m pip install --user PySide6
python3 -m pip install --user -e .
avswitch
```

### .deb package

Download `avswitch-0.3.0-amd64.deb` from the
[Releases](https://github.com/cuculhart/avswitch/releases) page, then:

```bash
sudo dpkg -i avswitch-0.3.0-amd64.deb
```

## License

MIT — see [LICENSE.txt](LICENSE.txt)
