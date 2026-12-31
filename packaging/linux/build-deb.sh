#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

if [ ! -d "dist/lattice" ]; then
    echo "Error: dist/lattice not found. Run 'pyinstaller packaging/lattice.spec' first." >&2
    exit 1
fi

VERSION="$(grep -m1 '^version' desktop/pyproject.toml | cut -d'"' -f2)"
ARCH="$(dpkg --print-architecture 2>/dev/null || echo amd64)"
STAGE="$REPO_ROOT/build/deb"
OUT_DEB="$REPO_ROOT/lattice-linux-x64.deb"

rm -rf "$STAGE"
mkdir -p \
    "$STAGE/DEBIAN" \
    "$STAGE/opt/lattice" \
    "$STAGE/usr/bin" \
    "$STAGE/usr/share/applications" \
    "$STAGE/usr/share/icons/hicolor/scalable/apps"

cp -a dist/lattice/. "$STAGE/opt/lattice/"

cat > "$STAGE/usr/bin/lattice" <<'EOF'
#!/usr/bin/env bash
exec /opt/lattice/lattice "$@"
EOF
chmod 0755 "$STAGE/usr/bin/lattice"

sed -e 's|^Exec=.*|Exec=/usr/bin/lattice|' \
    -e 's|^Icon=.*|Icon=network.reticulum.Lattice|' \
    packaging/linux/network.reticulum.Lattice.desktop \
    > "$STAGE/usr/share/applications/network.reticulum.Lattice.desktop"

cp packaging/linux/network.reticulum.Lattice.svg \
    "$STAGE/usr/share/icons/hicolor/scalable/apps/network.reticulum.Lattice.svg"

cat > "$STAGE/DEBIAN/control" <<EOF
Package: lattice
Version: ${VERSION}
Section: net
Priority: optional
Architecture: ${ARCH}
Maintainer: Reticulum Network
Depends: libegl1, libgl1, libxkbcommon0, libdbus-1-3
Description: Standalone Qt 6 / QML desktop client for Reticulum (RNS), NomadNet, and LXMF
 Browse NomadNet Micron (.mu) pages, discover Reticulum nodes, transfer files,
 and chat over LXMF with an embedded or remote Reticulum backend.
EOF

dpkg-deb --build --root-owner-group "$STAGE" "$OUT_DEB"
echo "Built $OUT_DEB"
