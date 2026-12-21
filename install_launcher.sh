#!/usr/bin/env bash
# Adds MikuCode to your app launcher, with its icon. Run it again if you move the folder
set -euo pipefail

# the folder this script is in, so it works from anywhere
folder="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
icon="$folder/GUI/images/icon.png"
python="$folder/.venv/bin/python"
target="$HOME/.local/share/applications/mikucode.desktop"

if [ ! -f "$icon" ]; then
    echo "No icon found at $icon, add one first"
    exit 1
fi

if [ ! -x "$python" ]; then
    echo "No virtual environment found at $folder/.venv"
    exit 1
fi

mkdir -p "$(dirname "$target")"
cat > "$target" <<EOF
[Desktop Entry]
Type=Application
Name=MikuCode
Comment=Chat with Miku
Icon=$icon
Path=$folder
Exec="$python" main.py
Terminal=false
Categories=Development;
EOF

# some launchers only notice new apps after this
if command -v update-desktop-database > /dev/null; then
    update-desktop-database "$(dirname "$target")"
fi

echo "MikuCode added to your app launcher"
