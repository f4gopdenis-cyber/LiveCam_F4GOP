#!/bin/sh
# LiveCam F4GOP : ajoute LiveCam au menu des applications (et sur le bureau s'il existe).
# A lancer une fois depuis le dossier LiveCam_F4GOP :  ./installer_raccourci.sh
D="$(cd "$(dirname "$0")" && pwd)"
APPS="$HOME/.local/share/applications"
mkdir -p "$APPS"
F="$APPS/livecam-f4gop.desktop"
cat > "$F" <<FIN
[Desktop Entry]
Type=Application
Name=LiveCam F4GOP
Comment=Diffusion en direct de la station radio vers Twitch
Exec="$D/LiveCam_F4GOP"
Path=$D
Icon=$D/_internal/stationlive/assets/logo_livecam.png
Terminal=false
Categories=AudioVideo;HamRadio;
FIN
chmod 755 "$F" "$D/LiveCam_F4GOP"
for B in "$(xdg-user-dir DESKTOP 2>/dev/null)" "$HOME/Bureau" "$HOME/Desktop"; do
  if [ -n "$B" ] && [ -d "$B" ]; then
    cp "$F" "$B/" && chmod 755 "$B/livecam-f4gop.desktop"
    gio set "$B/livecam-f4gop.desktop" metadata::trusted true 2>/dev/null
    break
  fi
done
echo "LiveCam F4GOP est dans le menu des applications."
# acces aux ports serie (CAT) : groupe dialout
if ! id -nG | grep -qw dialout; then
  echo
  echo "Pour le CAT des postes, ajoutez-vous au groupe dialout (une seule fois), puis redemarrez la session :"
  echo "  sudo usermod -aG dialout $USER"
fi
