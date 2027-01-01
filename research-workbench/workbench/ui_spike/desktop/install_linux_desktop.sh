#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Install PackScope and Hemiscope UI prototype entries into the user's Linux
# freedesktop application menu (~/.local/share/applications).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SPIKE_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
INSTALL_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/packscope-workbench"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps"
PYTHON_BIN="$(command -v python3)"

if [[ ! -d "$SPIKE_DIR/dist" ]]; then
  echo "Building UI spike bundle first..."
  npm --prefix "$SPIKE_DIR" run build
fi

mkdir -p "$INSTALL_DIR/dist" "$INSTALL_DIR/src" "$APPS_DIR" "$ICONS_DIR"
rm -rf "$INSTALL_DIR/dist" "$INSTALL_DIR/src"
mkdir -p "$INSTALL_DIR/dist" "$INSTALL_DIR/src"
cp -r "$SPIKE_DIR/dist/." "$INSTALL_DIR/dist/"
for project in packscope hemiscope workbench; do
  cp -r "$SPIKE_DIR/../../$project/src/." "$INSTALL_DIR/src/"
done
cp "$SCRIPT_DIR/launch.py" "$INSTALL_DIR/launch.py"
chmod +x "$INSTALL_DIR/launch.py"
cp "$SCRIPT_DIR/packscope.svg" "$ICONS_DIR/packscope.svg"
cp "$SCRIPT_DIR/hemiscope.svg" "$ICONS_DIR/hemiscope.svg"

cat > "$APPS_DIR/packscope.desktop" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=PackScope
GenericName=Visual & Sensory Research Workbench
Comment=PackScope interactive UI prototype (synthetic data) for packaging, gaze, ROI, and EEG research
Exec=$PYTHON_BIN $INSTALL_DIR/launch.py packscope
Icon=packscope
Terminal=false
Categories=Science;
Keywords=packaging;gaze;eyetracking;eeg;roi;research;
StartupNotify=true
StartupWMClass=org.packscope.workbench
EOF

cat > "$APPS_DIR/hemiscope.desktop" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Hemiscope
GenericName=Auditory & EEG Research Workbench
Comment=Hemiscope interactive UI prototype (synthetic data) for auditory stimulation, N-of-1 protocols, and EEG research
Exec=$PYTHON_BIN $INSTALL_DIR/launch.py hemiscope
Icon=hemiscope
Terminal=false
Categories=Science;
Keywords=audio;binaural;eeg;neuroscience;research;nof1;
StartupNotify=true
StartupWMClass=org.hemiscope.workbench
EOF

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$APPS_DIR"
fi
echo "Installed PackScope and Hemiscope menu entries to $APPS_DIR."
