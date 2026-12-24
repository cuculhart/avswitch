"""XFCE persistence helpers via xfconf-query.

XFCE's xfsettingsd stores display configuration in the `displays`
xfconf channel. Writing our applied layout there keeps the DE's own
settings UI consistent and makes the layout survive session restarts.
All calls are best-effort and silently ignored if xfconf is absent.
"""
from __future__ import annotations

import shutil
import subprocess


def _xconf(*args: str) -> subprocess.CompletedProcess | None:
    if not shutil.which("xfconf-query"):
        return None
    return subprocess.run(
        ["xfconf-query", "-c", "displays", *args],
        capture_output=True, text=True, timeout=10,
    )


PROFILE = "avswitch"


def persist_layout(monitors: list[dict]) -> None:
    """Write the applied layout under /<PROFILE>/<Output>/ in xfconf and
    set ActiveProfile so xfsettingsd restores a consistent state.

    `monitors` entries come from MonitorCard.values():
    {name, enabled, mode:{width,height,refresh_rate}|None,
     rotation, order, primary, mirror_of}
    """
    if not shutil.which("xfconf-query"):
        return
    enabled = [m for m in monitors if m.get("enabled")]
    sizes = {((m.get("mode") or {}).get("width"),
              (m.get("mode") or {}).get("height")) for m in enabled}
    mirror = len(enabled) > 1 and len(sizes) == 1

    x = 0
    for m in sorted(monitors, key=lambda m: m.get("order") or 99):
        base = f"/{PROFILE}/{m['name']}"
        on = bool(m.get("enabled"))
        _xconf("-p", f"{base}/Active",
               "-s", "true" if on else "false", "-t", "bool", "--create")
        mode = m.get("mode") or {}
        if on and mode:
            _xconf("-p", f"{base}/Resolution",
                   "-s", f"{mode['width']}x{mode['height']}",
                   "-t", "string", "--create")
            _xconf("-p", f"{base}/RefreshRate",
                   "-s", str(mode.get("refresh_rate") or 60.0),
                   "-t", "double", "--create")
            _xconf("-p", f"{base}/Position/X",
                   "-s", "0" if mirror else str(x), "-t", "int",
                   "--create")
            _xconf("-p", f"{base}/Position/Y", "-s", "0",
                   "-t", "int", "--create")
            if not mirror:
                x += int(mode.get("width") or 0)
        _xconf("-p", f"{base}/Primary",
               "-s", "true" if m.get("primary") else "false",
               "-t", "bool", "--create")

    notify_active_profile(PROFILE)


def notify_active_profile(name: str = PROFILE) -> None:
    """Record which profile is active so xfsettingsd keeps our layout."""
    _xconf("-p", "/ActiveProfile", "-s", name, "-t", "string", "--create")
