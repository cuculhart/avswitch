"""xrandr backend for X11 sessions."""
from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass

from .base import DisplayBackend, Mode, Monitor

ROTATIONS = ("normal", "left", "right", "inverted")
_GEOM_RE = re.compile(r"(\d+)x(\d+)\+(\d+)\+(\d+)")
_MODE_RE = re.compile(r"^\s+(\d+)x(\d+)\s+(.*)$")
_RATE_RE = re.compile(r"([\d.]+)(\*?)(\+?)")


def _run(*args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, LC_ALL="C")
    return subprocess.run(
        ["xrandr", *args], capture_output=True, text=True, timeout=10, env=env
    )


class XrandrBackend(DisplayBackend):
    def list_monitors(self) -> list[Monitor]:
        proc = _run("--query")
        if proc.returncode != 0:
            raise RuntimeError(f"xrandr failed: {proc.stderr.strip()}")
        return self._parse(proc.stdout)

    def list_modes(self, monitor_name: str) -> list[Mode]:
        for m in self.list_monitors():
            if m.name == monitor_name:
                return m.modes
        return []

    def _parse(self, text: str) -> list[Monitor]:
        monitors: list[Monitor] = []
        current: Monitor | None = None

        for line in text.splitlines():
            if not line.strip():
                continue
            if not line[0].isspace():
                # Output line, e.g.:
                # eDP-1 connected primary 1920x1080+0+0 right (normal left ...) 344mm x 194mm
                # HDMI-2 disconnected (normal left inverted right x axis y axis)
                if line.startswith("Screen "):
                    continue
                parts = line.split()
                name = parts[0]
                state = parts[1] if len(parts) > 1 else ""
                connected = state == "connected"
                current = Monitor(name=name, connected=connected)
                current.primary = "primary" in parts
                current.enabled = connected  # refined below

                geom = next(
                    (t for t in parts if _GEOM_RE.fullmatch(t)), None
                )
                # find rotation: token immediately before the parenthesized group
                paren_idx = next(
                    (i for i, t in enumerate(parts) if t.startswith("(")), len(parts)
                )
                if paren_idx > 0 and parts[paren_idx - 1] in ROTATIONS:
                    current.rotation = parts[paren_idx - 1]

                if geom:
                    m = _GEOM_RE.fullmatch(geom)
                    assert m
                    _, _, x, y = m.groups()
                    current.position = (int(x), int(y))
                    # enabled = has geometry and not off
                    current.enabled = True
                    w, h = int(m.group(1)), int(m.group(2))
                    current.mode = Mode(w, h, 0.0)  # rate filled from mode list '*'
                else:
                    current.enabled = False
                monitors.append(current)
            else:
                # Mode line: "   1920x1080     60.02*+  59.94"
                if current is None:
                    continue
                mm = _MODE_RE.match(line)
                if not mm:
                    continue
                w, h = int(mm.group(1)), int(mm.group(2))
                rates = mm.group(3).split()
                for r in rates:
                    rm = _RATE_RE.match(r)
                    if not rm:
                        continue
                    rate = float(rm.group(1))
                    current_rate = rm.group(2) == "*"
                    current.modes.append(Mode(w, h, rate))
                    if current_rate and current.mode is not None:
                        current.mode.refresh_rate = rate
        return monitors

    # ------------------------------------------------------------------
    # Apply
    # ------------------------------------------------------------------
    def apply(
        self,
        monitors: list[Monitor],
        display_mode: str = "extend",   # extend / mirror / single
        order: list[str] | None = None, # output names, left-to-right
        mirror_of: dict[str, str] | None = None,
        primary: str | None = None,
    ) -> bool:
        """Apply a full display configuration in one xrandr call.

        monitors: all known monitors (with desired mode/rotation set by caller)
        display_mode: 'extend' | 'mirror' | 'single'
        order: enabled output names in layout order (for extend)
        mirror_of: {output: source_output} for mirror mode
        primary: output name to mark --primary
        """
        args: list[str] = []
        by_name = {m.name: m for m in monitors}

        if display_mode == "single":
            # only the primary (or first enabled) stays on
            keep = primary if primary in by_name else None
            if keep is None:
                enabled = [m for m in monitors if m.enabled]
                keep = enabled[0].name if enabled else None
            for m in monitors:
                if m.name == keep and m.connected:
                    args += self._output_args(
                        m, position=(0, 0),
                        primary_flag=(m.name == keep))
                else:
                    args += ["--output", m.name, "--off"]
        elif display_mode == "mirror":
            src = primary or (order[0] if order else None)
            if src is None or src not in by_name:
                return False
            src_m = by_name[src]
            targets = [
                m for m in monitors
                if m.connected and m.enabled and m.name != src
            ]

            # pick a (w,h) supported by ALL enabled monitors.
            # prefer the source's current mode; else the largest common area.
            common = {(mm.width, mm.height) for mm in src_m.modes}
            for t in targets:
                common &= {(mm.width, mm.height) for mm in t.modes}
            want: tuple[int, int] | None = None
            if common:
                if (src_m.mode
                        and (src_m.mode.width, src_m.mode.height) in common):
                    want = (src_m.mode.width, src_m.mode.height)
                else:
                    want = max(common, key=lambda wh: wh[0] * wh[1])

            def pick_rate(m: Monitor, wh: tuple[int, int]) -> float:
                rates = [mm.refresh_rate for mm in m.modes
                         if (mm.width, mm.height) == wh]
                return max(rates) if rates else 0.0

            if want:
                src_m.mode = Mode(want[0], want[1], pick_rate(src_m, want))
            args += self._output_args(
                src_m, position=(0, 0), primary_flag=True)
            for m in monitors:
                if m.name == src or not m.connected:
                    if m.name != src:
                        args += ["--output", m.name, "--off"]
                    continue
                if m.enabled and want:
                    m.mode = Mode(want[0], want[1], pick_rate(m, want))
                    sub_args = [
                        "--output", m.name,
                        "--mode", self._mode_str(m.mode),
                        "--same-as", src,
                    ]
                    if m.mode.refresh_rate:
                        sub_args += ["--rate", f"{m.mode.refresh_rate:.2f}"]
                    args += sub_args
                else:
                    args += ["--output", m.name, "--off"]
        else:  # extend
            order = order or [m.name for m in monitors if m.enabled]
            x_cursor = 0
            positions: dict[str, tuple[int, int]] = {}
            y_max = 0
            for name in order:
                m = by_name.get(name)
                if not m or not m.connected or not m.enabled:
                    continue
                positions[name] = (x_cursor, 0)
                w = m.mode.width if m.mode else 0
                x_cursor += w
                y_max = max(y_max, m.mode.height if m.mode else 0)
            for m in monitors:
                if not m.connected:
                    continue
                if m.name in positions:
                    pos = positions[m.name]
                    args += self._output_args(
                        m,
                        position=pos,
                        primary_flag=(m.name == (primary or order[0])),
                    )
                else:
                    args += ["--output", m.name, "--off"]

        if not args:
            return False
        proc = _run(*args)
        self.last_error = proc.stderr.strip()
        return proc.returncode == 0

    # ------------------------------------------------------------------
    def _mode_str(self, mode: Mode | None) -> str:
        if mode is None:
            return ""
        return f"{mode.width}x{mode.height}"

    def _output_args(
        self,
        m: Monitor,
        position: tuple[int, int] | None = None,
        primary_flag: bool = False,
    ) -> list[str]:
        args = ["--output", m.name]
        if m.mode is not None:
            args += ["--mode", self._mode_str(m.mode)]
            if m.mode.refresh_rate:
                args += ["--rate", f"{m.mode.refresh_rate:.2f}"]
        if m.rotation and m.rotation != "normal":
            args += ["--rotate", m.rotation]
        elif m.rotation == "normal":
            args += ["--rotate", "normal"]
        if position is not None:
            args += ["--pos", f"{position[0]}x{position[1]}"]
        if primary_flag:
            args += ["--primary"]
        return args
