#!/bin/bash
# TICKET-155 — installe le crochet apt qui remet le splash Hechicero après une
# mise à jour de rpd-plym-splash (voir scripts/plymouth_garde.sh).
# Copie le script hors du dépôt (/usr/local/sbin, propriété root) : apt l'exécute
# en root, il ne doit pas dépendre d'un fichier modifiable par l'utilisateur.
# Idempotent : relançable sans risque.
set -e
cd "$(dirname "$0")"

sudo install -o root -g root -m 755 plymouth_garde.sh /usr/local/sbin/hechicero-plymouth-garde

sudo tee /etc/apt/apt.conf.d/99hechicero-plymouth > /dev/null << 'EOF'
// Hechicero (TICKET-155) — rpd-plym-splash remet le thème `pix` à chaque version.
// Après chaque opération dpkg, remet le thème `hechicero` s'il a été remplacé.
// Le script ne renvoie jamais d'erreur : il ne peut pas bloquer une mise à jour.
DPkg::Post-Invoke { "if [ -x /usr/local/sbin/hechicero-plymouth-garde ]; then /usr/local/sbin/hechicero-plymouth-garde || true; fi"; };
EOF

echo "Crochet installé. Essai à blanc :"
sudo /usr/local/sbin/hechicero-plymouth-garde
echo "Thème actif : $(plymouth-set-default-theme)"
