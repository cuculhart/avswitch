"""Audio output (sink) control via pactl.

pactl works on both PulseAudio and PipeWire (via pipewire-pulse),
which covers all target Mint editions.
"""
from __future__ import annotations

import os
import re
import subprocess
from dataclasses import dataclass


def _run(*args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, LC_ALL="C")
    return subprocess.run(
        ["pactl", *args], capture_output=True, text=True, timeout=10, env=env
    )


@dataclass
class AudioSink:
    name: str            # pactl sink name, e.g. "alsa_output..."
    description: str     # human readable
    device_type: str     # speaker / hdmi / usb / bluetooth / unknown
    is_default: bool = False
    available: bool = True
    volume: int = 100    # percent
    muted: bool = False


def _classify(description: str, name: str) -> str:
    d = (description + " " + name).lower()
    if "hdmi" in d or "displayport" in d or "dp-" in d:
        return "hdmi"
    if "bluetooth" in d or "bluez" in d:
        return "bluetooth"
    if "usb" in d:
        return "usb"
    if "speaker" in d or "analog" in d or "line-out" in d or "内蔵" in d:
        return "speaker"
    return "unknown"


def type_label(t: str) -> str:
    from PySide6.QtCore import QCoreApplication
    return {
        "speaker": QCoreApplication.translate("AudioDevice", "スピーカー"),
        "hdmi": "HDMI / DisplayPort",
        "usb": QCoreApplication.translate("AudioDevice", "USB オーディオ"),
        "bluetooth": "Bluetooth",
        "unknown": QCoreApplication.translate("AudioDevice", "その他"),
    }.get(t, t)


def list_sinks() -> list[AudioSink]:
    proc = _run("list", "sinks")
    if proc.returncode != 0:
        raise RuntimeError(f"pactl failed: {proc.stderr.strip()}")
    default = get_default_sink()

    sinks: list[AudioSink] = []
    block: dict[str, str] = {}

    def flush() -> None:
        sink = _parse_block(block, default)
        if sink:
            sinks.append(sink)

    for line in proc.stdout.splitlines():
        if line.startswith("Sink #"):
            flush()
            block = {}
        elif ":" in line:
            k, _, v = line.partition(":")
            block[k.strip()] = v.strip()
    flush()
    return sinks


def _parse_block(block: dict[str, str], default: str) -> AudioSink | None:
    name = block.get("Name", "")
    if not name:
        return None
    description = (
        block.get("device.description")
        or block.get("Description", "")
        or name
    )
    # volume: "Volume: front-left: 45875 /  70% / ..."
    vol = 100
    vm = re.search(r"(\d+)%", block.get("Volume", ""))
    if vm:
        vol = int(vm.group(1))
    muted = block.get("Mute", "").lower() == "yes"
    sink = AudioSink(
        name=name,
        description=description,
        device_type=_classify(description, name),
        is_default=(name == default),
        volume=vol,
        muted=muted,
    )
    return sink


def get_default_sink() -> str:
    proc = _run("get-default-sink")
    return proc.stdout.strip() if proc.returncode == 0 else ""


# ---------------------------------------------------------------------
# Card profiles (needed to expose HDMI sinks that are profile-gated)
# ---------------------------------------------------------------------

@dataclass
class CardProfile:
    name: str            # e.g. "output:hdmi-stereo"
    description: str
    sinks: int
    available: bool
    active: bool = False


@dataclass
class AudioCard:
    name: str            # e.g. "alsa_card.pci-0000_00_1f.3"
    active_profile: str = ""
    profiles: list[CardProfile] = None


_PROF_RE = re.compile(
    r"^([a-zA-Z0-9:+\-_]+):\s*(.+?)\s*\(sinks:\s*(\d+),\s*sources:\s*\d+,"
    r"\s*priority:\s*\d+,\s*available:\s*(yes|no|unknown)\)"
)


def list_cards() -> list[AudioCard]:
    proc = _run("list", "cards")
    if proc.returncode != 0:
        return []
    cards: list[AudioCard] = []
    cur: AudioCard | None = None
    in_profiles = False
    for line in proc.stdout.splitlines():
        if line.startswith("Card #"):
            if cur:
                cards.append(cur)
            cur = AudioCard(name="", profiles=[])
            in_profiles = False
            continue
        if cur is None:
            continue
        s = line.strip()
        if s.startswith("Name:") and not cur.name:
            cur.name = s.split(":", 1)[1].strip()
        elif s == "Profiles:":
            in_profiles = True
        elif in_profiles and s.startswith("Active Profile:"):
            cur.active_profile = s.split(":", 1)[1].strip()
            in_profiles = False
        elif in_profiles:
            m = _PROF_RE.match(s)
            if m:
                cur.profiles.append(CardProfile(
                    name=m.group(1),
                    description=m.group(2),
                    sinks=int(m.group(3)),
                    available=m.group(4) == "yes",
                    active=False,
                ))
            elif s and not s.startswith("-") and s.endswith(":"):
                in_profiles = False
    if cur:
        cards.append(cur)
    for c in cards:
        for p in c.profiles:
            if p.name == c.active_profile:
                p.active = True
    return cards


def set_card_profile(card: str, profile: str) -> bool:
    return _run("set-card-profile", card, profile).returncode == 0


def candidate_profiles(card: AudioCard) -> list[CardProfile]:
    """Output profiles worth offering in the UI.

    - stereo output profiles only (skip surround/pro-audio/off)
    - available == yes
    - prefer variants that keep analog input (+input:analog-stereo)
    - deduplicated by the output part of the profile name
    """
    best: dict[str, CardProfile] = {}
    for p in card.profiles:
        if not p.name.startswith("output:") or p.sinks < 1:
            continue
        if not p.available:
            continue
        out_part = p.name.split("+")[0]            # "output:hdmi-stereo"
        if not out_part.endswith("-stereo"):
            continue
        prev = best.get(out_part)
        # prefer variants that keep the analog input source
        if prev is None or (
            "+input:analog-stereo" in p.name
            and "+input:analog-stereo" not in prev.name
        ):
            best[out_part] = p
    return list(best.values())


def profile_kind(name: str) -> str:
    """Rough device kind for a profile name."""
    if "hdmi" in name:
        return "hdmi"
    if "analog" in name:
        return "speaker"
    if "usb" in name:
        return "usb"
    if "bt" in name or "bluez" in name:
        return "bluetooth"
    return "unknown"


def profile_sink_hint(profile_name: str) -> str:
    """Substring to look for in sink names created by this profile."""
    out = profile_name.split("+")[0]  # "output:hdmi-stereo"
    if "hdmi" in out:
        return "hdmi"
    if "analog" in out:
        return "analog"
    return ""


def set_default_sink(name: str) -> bool:
    return _run("set-default-sink", name).returncode == 0


def set_volume(name: str, percent: int) -> bool:
    percent = max(0, min(150, percent))
    return _run("set-sink-volume", name, f"{percent}%").returncode == 0


def set_mute(name: str, muted: bool) -> bool:
    return _run("set-sink-mute", name, "1" if muted else "0").returncode == 0


def test_tone() -> bool:
    """Play an A-major guitar chord in a p-i-m-i-a arpeggio via paplay.

    The notes are synthesized (plucked-string-like decaying harmonics);
    no audio asset is needed.
    """
    import math
    import os
    import shutil
    import struct
    import wave

    if not shutil.which("paplay"):
        return False

    # A major open chord (X02220), p-i-m-i-a-i-m-i fingerpicking:
    # p: A2 (bass) -> i: E3 -> m: C#4 -> i: E3
    #              -> a: E4 -> i: E3 -> m: C#4 -> i: E3
    NOTES = [110.00, 164.81, 277.18, 164.81, 329.63, 164.81, 277.18, 164.81]
    rate = 44100
    gap = 0.42          # seconds between picks
    note_len = 1.6      # each note rings this long
    total = gap * (len(NOTES) - 1) + note_len
    n_samples = int(rate * total)
    samples = [0.0] * n_samples

    for note_idx, freq in enumerate(NOTES):
        start = int(note_idx * gap * rate)
        dur = int(note_len * rate)
        for i in range(dur):
            t = i / rate
            # plucked-string-like timbre: harmonics with fast decay,
            # higher harmonics decay faster
            v = 0.0
            for k in range(1, 6):
                v += (1.0 / (k ** 1.4)) * math.exp(-t * (1.2 + k * 1.4)) \
                    * math.sin(2 * math.pi * freq * k * t)
            # slight attack smoothing to avoid click
            v *= min(1.0, t * 200.0)
            if start + i < n_samples:
                samples[start + i] += v

    # normalize + write wav
    peak = max(1e-9, max(abs(x) for x in samples))
    amp = int(20000 / peak)
    path = "/tmp/avswitch-test.wav"
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(
            b"".join(
                struct.pack("<h", int(s * amp)) for s in samples
            )
        )
    proc = subprocess.run(["paplay", path], capture_output=True, timeout=10)
    try:
        os.remove(path)
    except OSError:
        pass
    return proc.returncode == 0
