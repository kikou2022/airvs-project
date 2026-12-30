#!/usr/bin/env bash
# A executer UNE FOIS sur le serveur AzuraCast, puis a chaque mise a jour du generateur :
#   sudo bash installer_serveur.sh "ssh-ed25519 AAAA... airvs-publication"
# La cle publiee ne permet QUE la publication du planning (ni shell, ni autre commande).
set -euo pipefail
CLE="${1:-}"
[ "$(id -u)" = 0 ] && [ -n "${SUDO_USER:-}" ] || { echo "A lancer avec sudo depuis votre compte."; exit 1; }
[[ "$CLE" =~ ^ssh-ed25519\ [A-Za-z0-9+/=]+(\ [A-Za-z0-9@._-]+)?$ ]] || { echo "Cle publique ed25519 attendue entre guillemets."; exit 1; }
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST=/opt/airvs_planning
MAISON="$(getent passwd "$SUDO_USER" | cut -d: -f6)"
CMD="/usr/bin/python3 $DEST/generateur_planning.py --publication"
/usr/bin/python3 -c "import requests" || { echo "Installez d'abord : sudo apt install python3-requests"; exit 1; }

install -d -o root -g root -m 755 "$DEST"
install -o root -g root -m 755 "$SRC/generateur_planning.py" "$DEST/"
if [ ! -f "$DEST/.env" ]; then
  [ -f "$SRC/.env" ] || { echo ".env introuvable dans $SRC"; exit 1; }
  install -o root -g root -m 600 "$SRC/.env" "$DEST/.env"
fi

T="$(mktemp)"
echo "$SUDO_USER ALL=(root) NOPASSWD: $CMD" > "$T"
visudo -cf "$T" >/dev/null
install -o root -g root -m 440 "$T" /etc/sudoers.d/airvs-planning
rm -f "$T"

AK="$MAISON/.ssh/authorized_keys"
install -d -o "$SUDO_USER" -m 700 "$MAISON/.ssh"
touch "$AK"
CORPS="$(echo "$CLE" | cut -d' ' -f2)"
if grep -qF "$CORPS" "$AK"; then
  grep -F "$CORPS" "$AK" | grep -q '^restrict,command=' || { echo "Cette cle existe deja SANS restriction dans $AK : retirez-la puis relancez."; exit 1; }
else
  [ -z "$(tail -c1 "$AK")" ] || echo >> "$AK"
  echo "restrict,command=\"sudo -n $CMD\" $CLE" >> "$AK"
fi
chown "$SUDO_USER" "$AK"; chmod 600 "$AK"
echo "OK : generateur installe dans $DEST, cle de publication autorisee pour $SUDO_USER."
