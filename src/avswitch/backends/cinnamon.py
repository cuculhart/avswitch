"""Cinnamon-specific helpers via org.Cinnamon D-Bus Eval and gsettings.

Workspace-per-monitor assignment is attempted best-effort: Cinnamon's
muffin has had varying support for binding workspaces to monitors.
Every call is guarded; failures return falsy values so the UI can
fall back to "not available on this DE".
"""
from __future__ import annotations

import ast
import re
import subprocess


def _eval(js: str) -> str | None:
    """Run JS in Cinnamon Shell via org.Cinnamon.Eval. Returns result string."""
    proc = subprocess.run(
        [
            "dbus-send", "--session", "--print-reply=literal",
            "--dest=org.Cinnamon", "/org/Cinnamon",
            "org.Cinnamon.Eval", f'string:{js}',
        ],
        capture_output=True, text=True, timeout=10,
    )
    if proc.returncode != 0:
        return None
    out = proc.stdout.strip()
    # reply looks like: true\n  string "..."   or   false\n  string "..."
    m = re.search(r'string\s+"?(.*?)"?\s*$', out, re.S)
    return m.group(1) if m else None


def is_available() -> bool:
    return _eval("global.toString()") is not None


def list_workspace_names() -> list[str]:
    """Workspace names from gsettings (org.cinnamon wm preferences)."""
    proc = subprocess.run(
        ["gsettings", "get", "org.cinnamon.desktop.wm.preferences",
         "workspace-names"],
        capture_output=True, text=True, timeout=10,
    )
    if proc.returncode != 0:
        return []
    text = proc.stdout.strip()
    try:
        names = ast.literal_eval(text)
        return [str(n) for n in names]
    except (ValueError, SyntaxError):
        return []


def workspace_count() -> int:
    r = _eval("global.workspace_manager ? "
              "global.workspace_manager.n_workspaces : 1")
    try:
        return max(1, int(r))
    except (TypeError, ValueError):
        return 1


def activate_workspace(index: int, monitor_index: int | None = None) -> bool:
    """Activate workspace; try per-monitor activation when possible."""
    base = (
        f"var wm = global.workspace_manager;"
        f"var ws = wm.get_workspace_by_index({index});"
    )
    if monitor_index is not None:
        js = (
            base
            + f"if (ws.activate_on_monitor) "
            f"{{ ws.activate_on_monitor({monitor_index}, "
            f"global.get_current_time()); 'ok'; }}"
            f"else {{ ws.activate(global.get_current_time()); 'fallback'; }}"
        )
    else:
        js = base + "ws.activate(global.get_current_time()); 'ok';"
    return _eval(js) is not None
