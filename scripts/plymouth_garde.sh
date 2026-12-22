#!/bin/bash
# TICKET-155 — remet le splash Hechicero si une mise à jour l'a remplacé.
#
# Le paquet rpd-plym-splash, à chaque nouvelle version (0.48 en 09/2026, 0.49 en
# 12/2026), remet le thème Plymouth par défaut (`pix`). Notre thème `hechicero`
# reste installé, il n'est plus actif : on ne le voit qu'au redémarrage suivant.
#
# Appelé par apt après CHAQUE opération dpkg (crochet DPkg::Post-Invoke, installé
# par scripts/install_plymouth_garde.sh), y compris les mises à jour faites par
# PackageKit. Ne fait rien si le thème actif est déjà le bon : coût négligeable.
#
# Ne doit JAMAIS faire échouer apt : toute sortie est 0.

THEME="hechicero"
DOSSIER="/usr/share/plymouth/themes/$THEME"
log() { logger -t hechicero-plymouth "$*" 2>/dev/null; echo "hechicero-plymouth: $*"; }

command -v plymouth-set-default-theme >/dev/null 2>&1 || exit 0

actif=$(timeout 20 plymouth-set-default-theme 2>/dev/null)
[ "$actif" = "$THEME" ] && exit 0

if [ ! -f "$DOSSIER/$THEME.plymouth" ]; then
    log "thème actif « ${actif:-?} », mais le thème $THEME n'est plus installé — rien fait (relancer scripts/install_plymouth.sh)"
    exit 0
fi

log "thème actif « ${actif:-?} » (remis par une mise à jour) — retour à $THEME, reconstruction de l'initramfs"
if timeout 900 plymouth-set-default-theme -R "$THEME" >/dev/null 2>&1; then
    log "splash $THEME rétabli"
else
    log "ÉCHEC du retour à $THEME — à la main : sudo plymouth-set-default-theme -R $THEME"
fi
exit 0
