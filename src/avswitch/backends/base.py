from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class Mode:
    width: int
    height: int
    refresh_rate: float  # Hz

    @property
    def label(self) -> str:
        return f"{self.width}x{self.height} @ {self.refresh_rate:.2f}Hz"


@dataclass
class Monitor:
    name: str                     # xrandr output name, e.g. "HDMI-1"
    connected: bool = False
    enabled: bool = False         # currently on (not --off)
    mode: Mode | None = None      # current mode
    position: tuple[int, int] = (0, 0)
    rotation: str = "normal"      # normal/left/right/inverted
    primary: bool = False
    modes: list[Mode] = field(default_factory=list)

    @property
    def display_name(self) -> str:
        """Human friendly name."""
        kind = "内蔵" if self.name.startswith("eDP") or self.name.startswith("LVDS") else "外部"
        return f"{self.name}（{kind}）"


class DisplayBackend(ABC):
    @abstractmethod
    def list_monitors(self) -> list[Monitor]: ...

    @abstractmethod
    def list_modes(self, monitor_name: str) -> list[Mode]: ...

    @abstractmethod
    def apply(self, monitors: list[Monitor], **kwargs) -> bool: ...
