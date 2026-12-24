"""Desktop-environment detection and capability flags."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class DECapabilities:
    name: str                    # cinnamon / mate / xfce / unknown
    label: str                   # display name
    workspace_listing: bool      # can enumerate workspace names
    workspace_per_monitor: bool  # can assign a workspace to a monitor


def detect_de() -> DECapabilities:
    raw = (os.environ.get("XDG_CURRENT_DESKTOP", "")
           + os.environ.get("DESKTOP_SESSION", "")).lower()
    if "cinnamon" in raw:
        return DECapabilities("cinnamon", "Cinnamon",
                              workspace_listing=True,
                              workspace_per_monitor=True)
    if "mate" in raw:
        return DECapabilities("mate", "MATE",
                              workspace_listing=False,
                              workspace_per_monitor=False)
    if "xfce" in raw or "xubuntu" in raw:
        return DECapabilities("xfce", "XFCE",
                              workspace_listing=False,
                              workspace_per_monitor=False)
    return DECapabilities("unknown", "不明なDE",
                          workspace_listing=False,
                          workspace_per_monitor=False)
