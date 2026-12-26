#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

WHEELS_DIR="$REPO_ROOT/packaging/flatpak/wheels"
KRB5_TAR="$REPO_ROOT/packaging/flatpak/krb5-1.21.3.tar.gz"
mkdir -p "$WHEELS_DIR"

if [ ! -f "$KRB5_TAR" ]; then
    echo "0. Downloading krb5-1.21.3.tar.gz..."
    curl -fL "https://kerberos.org/dist/krb5/1.21/krb5-1.21.3.tar.gz" -o "$KRB5_TAR"
fi

echo "1. Downloading Python wheels inside org.kde.Sdk//6.8..."
flatpak run --share=network --filesystem="$REPO_ROOT" --command=pip3 org.kde.Sdk//6.8 \
    download -d "$WHEELS_DIR" \
    PySide6-Essentials PySide6-Addons fastapi "uvicorn[standard]" rns lxmf setuptools wheel

echo "2. Building Flatpak..."
flatpak-builder --force-clean --repo=repo build-dir packaging/flatpak/network.reticulum.Lattice.yml

echo "3. Creating single-file bundle: lattice-0.1.0.flatpak..."
flatpak build-bundle repo lattice-0.1.0.flatpak network.reticulum.Lattice

echo "Done! Share lattice-0.1.0.flatpak with your friend:"
echo "  flatpak install --user lattice-0.1.0.flatpak"
echo "  flatpak run network.reticulum.Lattice"
