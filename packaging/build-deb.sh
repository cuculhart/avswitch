#!/bin/sh
# Build avswitch_<ver>_<arch>.deb — bundles PySide6 (no apt package
# for PySide6 on Ubuntu 24.04/Mint 22.x, so it is vendored).
set -eu

cd "$(dirname "$0")/.."
VER=$(grep -oP 'version = "\K[^"]+' pyproject.toml)
ARCH=amd64
PKG="avswitch-${VER}-${ARCH}"
ROOT="dist/${PKG}"
LIB="${ROOT}/usr/lib/avswitch"

echo "==> building ${PKG}"

rm -rf "$ROOT"
mkdir -p "$ROOT/DEBIAN" "$LIB" "${ROOT}/usr/bin" \
    "${ROOT}/usr/share/applications" \
    "${ROOT}/usr/share/icons/hicolor/scalable/apps"

# --- app sources ---
cp -r src/avswitch "$LIB/"

# --- vendored PySide6 (Essentials covers QtCore/Gui/Widgets/Network) ---
echo "==> downloading PySide6 wheels (large, one-time per build)"
if [ ! -d dist/wheels ] || [ -z "$(ls -A dist/wheels 2>/dev/null)" ]; then
    pip download --quiet --no-deps -d dist/wheels \
        PySide6-Essentials shiboken6
fi

rm -rf "${LIB}/vendor"
mkdir -p "${LIB}/vendor"
python3 - <<EOF
import glob, zipfile
for whl in glob.glob("dist/wheels/*.whl"):
    zipfile.ZipFile(whl).extractall("${LIB}/vendor")
EOF

# --- launcher ---
cat > "${ROOT}/usr/bin/avswitch" <<'EOF'
#!/bin/sh
PYTHONPATH=/usr/lib/avswitch/vendor:/usr/lib/avswitch \
    exec /usr/bin/python3 -m avswitch "$@"
EOF
chmod 755 "${ROOT}/usr/bin/avswitch"

# --- desktop entry ---
cat > "${ROOT}/usr/share/applications/avswitch.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=SHIRUBAL
GenericName=AV Output Switcher
GenericName[ja]=映像・音声出力切替ツール
Comment=Display and audio output switcher for X11 desktops (Cinnamon/MATE/XFCE)
Comment[ja]=X11系デスクトップ（Cinnamon / MATE / XFCE など）向けの映像・音声出力切替ツール
Exec=/usr/bin/avswitch
Icon=avswitch
Terminal=false
Categories=Settings;HardwareSettings;
StartupNotify=true
EOF
cp src/avswitch/resources/avswitch.svg \
    "${ROOT}/usr/share/icons/hicolor/scalable/apps/avswitch.svg"

# --- control ---
SIZE=$(du -sk "$ROOT" | cut -f1)
cat > "$ROOT/DEBIAN/control" <<EOF
Package: avswitch
Version: ${VER}
Section: utils
Priority: optional
Architecture: ${ARCH}
Installed-Size: ${SIZE}
Maintainer: cuculhart <https://cuculhart.com>
Homepage: https://github.com/cuculhart/avswitch
Depends: python3 (>= 3.10), libxcb-cursor0, x11-xserver-utils, pulseaudio-utils | pipewire-pulse
Description: GUI switcher for video & audio outputs on X11 desktops
 A tray-resident tool to switch monitor layouts (xrandr) and audio
 outputs (pactl) on X11 desktop environments (Cinnamon / MATE / XFCE).
 PySide6 is bundled under /usr/lib/avswitch/vendor.
EOF

find "$ROOT" -type d -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true
find "$ROOT" -type f -exec chmod 644 {} + 2>/dev/null || true
chmod 755 "${ROOT}/usr/bin/avswitch" "$ROOT/DEBIAN" || true
find "${LIB}/vendor" -name '*.so*' -exec chmod 755 {} + 2>/dev/null || true
find "${LIB}/vendor" -type f -name 'pyside6-*' -exec chmod 755 {} + 2>/dev/null || true
find "${LIB}/vendor" -path '*/bin/*' -type f -exec chmod 755 {} + 2>/dev/null || true

dpkg-deb --root-owner-group --build "$ROOT" "dist/${PKG}.deb"
echo "==> dist/${PKG}.deb"
