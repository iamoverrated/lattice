#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

VERSION="$(grep -m1 '^version' desktop/pyproject.toml | cut -d'"' -f2)"
BUNDLE_NAME="lattice-${VERSION}.flatpak"

WHEELS_DIR="$REPO_ROOT/packaging/flatpak/wheels"
KRB5_TAR="$REPO_ROOT/packaging/flatpak/krb5-1.21.3.tar.gz"
mkdir -p "$WHEELS_DIR"

if [ ! -f "$KRB5_TAR" ]; then
    echo "0. Downloading krb5-1.21.3.tar.gz..."
    curl -fL "https://kerberos.org/dist/krb5/1.21/krb5-1.21.3.tar.gz" -o "$KRB5_TAR"
fi

if [ "${1:-}" = "--refresh-wheels" ] || [ -z "$(ls -A "$WHEELS_DIR")" ]; then
    echo "1. Downloading Python wheels inside org.kde.Sdk//6.8..."
    flatpak run --no-documents-portal --share=network --filesystem="$REPO_ROOT" --command=pip3 org.kde.Sdk//6.8 \
        download -d "$WHEELS_DIR" \
        PySide6-Essentials PySide6-Addons fastapi "uvicorn[standard]" rns lxmf setuptools wheel
else
    echo "1. Using cached wheels in packaging/flatpak/wheels (pass --refresh-wheels to re-download)..."
fi

echo "2. Building Flatpak..."
flatpak-builder --force-clean --repo=repo build-dir packaging/flatpak/network.reticulum.Lattice.yml

echo "3. Creating single-file bundle: ${BUNDLE_NAME}..."
flatpak build-bundle repo "$BUNDLE_NAME" network.reticulum.Lattice

echo "Done! Share ${BUNDLE_NAME} with your friend:"
echo "  flatpak install --user ${BUNDLE_NAME}"
echo "  flatpak run network.reticulum.Lattice"
