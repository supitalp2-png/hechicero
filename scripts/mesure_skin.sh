#!/bin/bash
# mesure_skin.sh — Coût processeur des skins Noël et anniversaire (TICKET-079/079bis).
#
# Le 2026-12-06, le skin « lumières de fête » en CSS a fait passer Chromium de
# ~15 % à ~160 % de processeur, et le SoC de 72 à 85 °C (seuil de bridage du Pi 5).
# Plutôt que de deviner le coupable, on relance le kiosque avec une couche coupée
# à la fois (?noelfx=…) et on mesure, toujours sur la grille des podcasts français.
# Première série (CSS) : aucune couche coupable seule, chaque couche animée coûtait
# 20-30 % → moteur réécrit en canvas cadencé. 2e série (canvas, fond à 15 i/s) :
# 84 % ; le verre dépoli en prenait 44, recalculé à chaque image du fond → fond
# passé à 5 i/s. 3e série (cadences) : ciel 30 → 82 %, ciel 24 → 53 %, ciel 20 →
# 67 %, sans verre → 45 %, fond 15 → 94 %. Retenu : ciel 24 + fond 5, verre gardé.
# Bruit d'environ ±15 points entre essais : comparer des écarts nets, pas l'unité.
#
# Effets de bord : relance Chromium plusieurs fois (≈ 1 min 15 par essai), puis
# remet le kiosque normal avec restart-kiosk.sh. À lancer quand personne n'écoute.
#
# Usage :  ./scripts/mesure_skin.sh            (tous les essais, ≈ 8 min)
#          ./scripts/mesure_skin.sh verre bokeh (essais choisis seulement)

ROOT="/home/thomas/hechicero"
export WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-wayland-0}"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"

# libellé | paramètres d'URL
ESSAIS=(
  "sans skin|noel=0&noelfx="
  "ciel 24 · fond 5 (défaut)|noel=1&noelfx="
  "ciel 30 · fond 5|noel=1&noelfx=&noelfps=30"
  "ciel 20 · fond 5|noel=1&noelfx=&noelfps=20"
  "défaut sans verre|noel=1&noelfx=verre"
  "ciel 24 · fond 15|noel=1&noelfx=&noelfond=15"
  "anniversaire (défaut)|noel=0&anniv=1&noelfx="
)

lancer() {
    pkill chromium 2>/dev/null; sleep 2
    nohup chromium --ozone-platform=wayland --noerrdialogs --disable-infobars --kiosk \
        "http://localhost/lecteur/?$1" >/tmp/chromium_mesure.log 2>&1 &
}

# Moyenne du %CPU de tous les processus Chromium sur 30 s (6 relevés de 5 s ;
# le premier relevé de top est cumulatif depuis le lancement, on l'écarte).
mesurer() {
    timeout 60 top -b -d 5 -n 7 | awk '
        /^top -/ { if (n++ > 1) { t += s; k++ } s = 0 }
        /chrom/  { s += $9 }
        END      { t += s; k++; printf "%.0f", t / k }'
}

filtre="$*"
printf "%-30s %8s %8s\n" "essai" "CPU %" "temp"
for e in "${ESSAIS[@]}"; do
    nom="${e%%|*}"; url="${e#*|}"
    if [ -n "$filtre" ] && ! echo "$url" | grep -qE "$(echo "$filtre" | tr ' ' '|')|noelfx=$"; then
        continue
    fi
    lancer "$url"
    sleep 40                       # chargement + ouverture de la grille + régime établi
    cpu=$(mesurer)
    temp=$(vcgencmd measure_temp 2>/dev/null | sed 's/temp=//')
    printf "%-30s %8s %8s\n" "$nom" "$cpu" "$temp"
done

"$ROOT/restart-kiosk.sh" >/dev/null 2>&1
echo "kiosque remis en mode normal"
