# Lecteur Embarqué — Projet Hechicero

Ce document décrit la brique “Lecteur embarqué”, l’interface principale destinée à l’enfant.
Il reflète l’état actuel du développement et les choix techniques validés.

> Dernière mise à jour : 2026-08-21

---

## 1. Objectif
Fournir une interface tactile simple, robuste et autonome pour écouter :
- des webradios
- des podcasts locaux
- des contenus statiques

Le lecteur doit fonctionner **même sans réseau**, directement sur l’écran tactile du Raspberry Pi.

---

## 2. Principes
- **Simplicité enfant** : grands boutons, navigation claire, zéro texte inutile.
- **Autonomie totale** : aucune dépendance réseau, aucune API externe.
- **Robustesse** : pas d’écriture disque, pas de logique complexe côté client.
- **Séparation stricte** : le lecteur ne dépend pas de l’interface d’administration.
- **Données statiques** : un seul fichier `data.json` comme source de vérité.

---

## 3. Architecture du Lecteur

### 3.1 Structure des fichiers
Le lecteur est localisé dans :
`~/hechicero/web/lecteur/`

Contenu :
- `index.html` : **fichier unique** — HTML + CSS + JS intégrés
- `data.json` : catalogue local (radios + podcasts), généré par le backend
- `images/` : jaquettes podcasts (`{id}.jpg`) et radios (`radio/{id}.jpg`)

> `app.js` et `style.css` étaient du code mort (styles et logique intégrés dans `index.html`, TICKET-040 ✅) — supprimés (TICKET-117 ✅, ex-TICKET-090). Le `index.html.bak` qui traînait a été supprimé le 2026-08-04, et `*.bak` est désormais dans `.gitignore`.

### 3.2 Rôle des fichiers
- **index.html** : contient toute la logique — chargement de `data.json`, rendu des 9 écrans, événements tactiles, commandes MPD, skins saisonniers
- **data.json** : généré automatiquement par le backend (`writer.py`), jamais modifié par le lecteur
- **config.json** : configuration avancée lue au démarrage du lecteur (via `radio.php?action=parental_status`)

Format de `config.json` (exemple — valeurs réelles réglées via l'admin, voir `docs/15-INVARIANTS.md` §2.3 pour la règle de volume) :
```json
{
  "volume": {
    "speakers_max": 80,
    "headphones_max": 100
  },
  "chime_enabled": true,
  "chime_volume": 20,
  "sleep_enabled": true,
  "sleep_delay": 120,
  "sleep_mode": "retro_clock",
  "screen_off_enabled": true,
  "screen_off_delay": 1200,
  "chime_sound": "boot_orgue.wav",
  "dsp_hp_enabled": true,
  "skins_enabled": true,
  "nouveautes_mois": 1,
  "nouveautes_ordre": "recent"
}
```

| Clé | Rôle | Réglée depuis |
|---|---|---|
| `skins_enabled` | Skins saisonniers (Noël, anniversaire). Absente = activés | admin « Veille & son » **et** écran technique caché |
| `nouveautes_mois` | Mémoire du dossier Nouveautés : 1, 2 ou 3 mois | admin, vue Podcasts |
| `nouveautes_ordre` | `recent` (le plus récent d'abord) ou `ancien` | admin, vue Podcasts |
| `dsp_hp_enabled` | Traitement DSP des haut-parleurs (TICKET-151) | admin audio |

Ce fichier est écrit par `web/index.php` (action `save_config`), `web/admin/technique.php`
(interrupteur des skins) et `radio.php` (DSP), toujours par écriture atomique. Il ne doit
jamais être modifié manuellement. ⚠️ La page ne lit pas `config.json` directement pour la
veille et les skins : elle passe par `radio.php?action=parental_status`, qui recopie une
**liste fixe** de clés — toute nouvelle clé lue par la page doit y être ajoutée (contrat
vérifié par le smoke test).

---

## 4. Fonctionnement sur écran tactile
Le lecteur tourne dans **Chromium**, en mode plein écran.

Décisions récentes :
- utilisation de Raspberry Pi OS **avec bureau**
- affichage direct sur l’écran tactile
- boutons larges et zones cliquables généreuses
- aucune barre d’adresse, aucun élément du navigateur visible

Objectif : une expérience type “Merlin” pour enfant.

---

## 5. Structure de `data.json`
`data.json` est la **source unique** du lecteur.
Il contient :
- la liste des radios
- la liste des podcasts
- les chemins audio locaux
- les images associées

Règles :
- pas d’accents dans les noms de fichiers
- pas d’espaces
- formats autorisés : `.jpg`, `.png`, `.mp3`
- chemins audio des podcasts → `~/hechicero/podcasts/<id>/audio/*.mp3`

---

## 6. Navigation du Lecteur (9 écrans)

Les écrans sont déclarés dans `ALL_SCREENS` (`web/lecteur/index.html`) — **c'est la source
de vérité**, ce tableau la reflète.

```
home  (drapeaux FR / 🇨🇴)
 ├─ podcasts ──────► chapters ──────► player          (fichier local)
 │    ├─ radio-catalog ────────────► radio-player     (streaming live)
 │    └─ nouveautes ───────────────► player           (« ‹ » ramène aux Nouveautés)
 ├─ favoris ───────────────────────► player           (accès direct, GPIO16)
 └─ chambre                                            (domotique, GPIO23)
```

| Écran | Contenu | Comment on y arrive |
|---|---|---|
| `home` | Deux drapeaux, choix de la langue | démarrage, retour |
| `podcasts` | Tuiles **Webradio** et **Nouveautés** en tête, puis les jaquettes en grille | depuis un drapeau |
| `nouveautes` | Épisodes récemment arrivés, pas encore écoutés (voir ci-dessous) | tuile Nouveautés / Novedades |
| `radio-catalog` | Stations : image, nom, indicateur live animé | tuile webradio |
| `chapters` | Épisodes : vignette, titre, durée, scroll tactile | une jaquette |
| `player` | Jaquette (45 %) + titre, progression, ⏯ ⏮⏭, volume (55 %) | un épisode |
| `radio-player` | Idem, sans progression ni épisode suivant | une station |
| `favoris` | Épisodes et radios marqués d'un cœur | maintien sur GPIO16 |
| `chambre` | Lampe et volet de la chambre | GPIO23, ou l'écran |

**Deux surfaces qui ne sont pas des écrans** :

- **L'overlay de veille** (`#sleep-overlay`) se superpose à l'écran courant après
  `screen_off_delay` d'inactivité, en même temps que l'extinction physique de la dalle.
  ⚠️ Les deux étaient autrefois pilotés par **deux délais indépendants** — 60 s pour
  l'overlay, 600 s pour la dalle — d'où 9 minutes de dalle allumée sur page noire, prises
  pour une panne pendant des semaines. Une seule source de vérité désormais : l'overlay
  dérive de `screen_off_delay`.
- **L'écran technique** (`/admin/technique.php`) est une **page distincte**, pas un écran
  du lecteur. Le kiosque y navigue vraiment — la lecture continue, MPD étant côté serveur.
  Ouvert par un appui simultané de 3 s sur casque (GPIO25) **et** antenne (GPIO23). Il
  montre les adresses réseau, la batterie, le gain casque, l'**interrupteur des skins** et
  la sortie du kiosque.
- **Les deux canvas des skins** (`#noel-fond` sous l'interface, `#noel-ciel` au-dessus,
  voile de veille compris) — voir « Skins saisonniers » ci-dessous. `pointer-events: none`
  obligatoire : ils couvrent tout l'écran.

### L'écran distant (TICKET-161)

Ouvrir `http://<ip-du-pi>/lecteur/` depuis un PC ou un téléphone (réseau local, ou VPN
de la box ; jamais depuis Internet) affiche le **mode distant** : une barre jaune
« DISTANT » au-dessus du lecteur, dans `distant.html`.

| Élément | Rôle |
|---|---|
| 📡 Antenne · ♥ Favoris · 🔧 Technique | les écrans que la radio ouvre par ses boutons physiques |
| **Remplir** | le lecteur occupe toute la fenêtre — pour tester la navigation |
| **Proportions Hechicero** | le lecteur en 1024 × 600, comme la dalle, mis à l'échelle — pour l'esthétique |
| Menu **Skin** | par défaut affiche le skin de la radio ; Aucun / Noël / Anniversaire le force sur cet écran seulement |

Les boutons « Lecteur » de l'admin ouvrent directement `distant.html` ; ouverte sur la
radio elle-même, cette page renvoie au lecteur normal. Sur téléphone, la barre passe
sur deux lignes. Le mini-lecteur suit ce qui joue sur la radio (resynchro toutes les 3 s),
même si la page a été ouverte en cours de lecture.

Les commandes (lecture, volume, sortie) **agissent sur la radio**. Différences avec la
radio : suivi une fois par seconde (au lieu de deux suivis à 100 ms qui saturaient le
réseau), catalogue gardé en mémoire, ni veille, ni son de démarrage, ni battement de
cœur ; les skins restent. Statistiques et contrôle parental s'appliquent comme sur la
radio. **Sur la radio (`localhost`), rien ne change** : tout écart est conditionné à
`MODE_DISTANT`.

### Le dossier Nouveautés / Novedades (TICKET-158)

Demandé par le petit, sur le modèle des « derniers ajouts » de Merlin. Une tuile à côté de
Webradio, dans chaque langue, toujours au même endroit ; une pastille donne le nombre
d'épisodes en attente, et un message gentil remplace la liste quand il n'y a rien.

- **Unité : l'épisode.** Un nouveau podcast entre par ses 3 épisodes les plus récents ;
  plus de 5 épisodes d'un même podcast arrivés d'un coup (renommage, retéléchargement,
  sous-série ajoutée d'un bloc) aussi.
- **Date retenue : l'arrivée sur Hechicero**, tenue dans `data/arrivees.json` par
  `scripts/nouveautes.py` en fin d'ingestion (voir `40-BACKEND_RSS.md`).
- **Sortie de la liste** : épisode écouté à 80 % (somme des `listened_s` de `tracking.db`).
- **Écoute enchaînée** (TICKET-162) : un épisode lancé depuis la liste est suivi du
  suivant **de la liste**, figée au moment du clic ; arrêt après le dernier. Suivant /
  précédent, à l'écran comme sur les boutons physiques, naviguent dans la même liste
  (`nav_context.json`, mode `nouveautes`) ; « ‹ » ramène à Nouveautés.
- **20 affichés au plus**, dans l'ordre choisi ; c'est une limite d'affichage, le tampon
  garde tout et les suivants remontent à mesure.
- Toutes les règles sont dans `nouveautes.py` (52 tests de décision) ; `radio.php`
  (`action=nouveautes&langue=fr|es`) ne fait que relayer. Pastille et liste se rafraîchissent
  quand on revient sur la grille ou sur l'écran, sans boucle périodique (pas de risque pour
  la veille).
- Remettre des épisodes en avant à la main :
  `python3 scripts/nouveautes.py marquer --podcast <id> --publie-depuis AAAA-MM-JJ`
  (aperçu, puis `--appliquer`).

### Skins saisonniers (TICKET-079, 079bis)

| Skin | Quand | Ce qu'on voit |
|---|---|---|
| **Noël — « lumières de fête »** | tout décembre | fond sombre éclairé rouge/vert, lumières floues, cartes en verre dépoli, titre en lettres de glace, gros flocons cristallins sur trois plans, traîneau en silhouette d'or (vague ou looping), guirlande d'ampoules de verre en festons, éclats sur les cartes, bonnets |
| **Anniversaire — « soirée dorée »** | le 20 novembre | nuit violine éclairée rose/or, lumières de fête, verre dépoli, titre en lettres d'or, confettis métallisés, « Joyeux anniversaire ! » / « ¡Feliz cumpleaños! » tracés au fil d'or, chapeaux de fête — **pas de guirlande** (réservée à Noël) |

- Tout est dessiné dans **deux canvas cadencés** (fond 5 i/s, ciel 24 i/s) à partir de
  sprites pré-dessinés : la première version en CSS coûtait 171 % de processeur et menait
  le SoC à 85 °C. Réglage final : ~53 % contre 15 % sans skin. Détail et règles : zone Z16
  de `75-NON_REGRESSION.md` ; mesure : `scripts/mesure_skin.sh`.
- **Interrupteur** `skins_enabled` : coupe les deux skins, depuis l'admin ou l'écran
  technique. Lu via `parental_status` (sondé toutes les 30 s) ; aucun décor ne démarre
  avant de le connaître, et une bascule recharge la page (sans toucher à la lecture).
- La date est revérifiée chaque minute : le kiosque tourne des jours sans recharger, et un
  mode saisonnier ne s'allumait jamais si la page avait été chargée la veille (TICKET-157).
- Essais : `?noel=1`, `?anniv=1&noel=0` (passent outre l'interrupteur) ; `?noelfx=…` coupe
  des couches pour la mesure.

### Le canal `request_screen`

Les boutons physiques ne parlent pas au navigateur : `buttons_daemon` (Python) écrit une
demande dans `data/ui_request.json` via `radio.php?action=request_screen`, et la page la
relève par `pollUiRequest()` toutes les secondes. **Générique** : ajouter un écran
déclenché par un bouton ne demande aucun nouveau mécanisme.

---

## 7. Intégration MPD
Le lecteur **ne lit pas directement** les fichiers audio.
Il envoie des commandes à MPD :
- `mpc clear`
- `mpc add <url>`
- `mpc play`
- `mpc pause`
- `mpc stop`

MPD gère :
- les flux web
- les fichiers locaux
- les erreurs
- la file d’attente

### Volume logiciel
Obligatoire pour la HiFiBerry Amp4 :
`mixer_type "software"`

→ permet un contrôle du volume depuis l’IHM enfant  
→ évite les niveaux sonores dangereux  

---

## 8. Fonctionnement hors réseau
Le lecteur doit fonctionner **même sans WiFi**.

Garanties :
- `data.json` est local
- MPD lit les fichiers locaux
- les flux web sont optionnels
- aucune dépendance cloud

---

## 9. Sécurité enfant
Le lecteur doit être **100% safe** pour un enfant, même sans supervision.

Règles :
- aucun lien externe  
- aucune navigation libre  
- aucun texte cliquable non prévu  
- aucun menu caché  
- volume logiciel limité : 80% max sur les haut-parleurs ; 100% assumé côté casque (l'impédance du casque limite elle-même la puissance réelle, décision Thomas 2026-07-17 — voir `docs/15-INVARIANTS.md` §2.3)  
- aucune sortie du lecteur **au doigt**

  ⚠️ *Amendé le 2026-08-21 : une sortie volontaire existe, par combinaison de boutons
  physiques maintenue 3 s (TICKET-119). C'est un outil parent — voir `15-INVARIANTS.md`
  §2.1 pour ce qui protège encore l'enfant.*
- aucune commande système exposée  

Objectif : un environnement **fermé**, **prévisible**, **sans risque**.

---

## 10. Contraintes de performance
Pour garantir une expérience fluide :
- pas d’animations lourdes  
- pas de JS bloquant  
- pas de bibliothèques externes  
- pas de CDN  
- images optimisées (≤ 200 KB)  
- DOM minimal  

Le lecteur doit fonctionner **sans lag** sur un Raspberry Pi 5.

**Exception assumée : les skins saisonniers**, qui animent en continu. Ils sont dessinés en
canvas cadencé (jamais une multiplication d'éléments animés en CSS), mesurés avant adoption
(`scripts/mesure_skin.sh`), et coupables par un interrupteur. Toute nouvelle animation suit
la zone Z16 de `75-NON_REGRESSION.md`.

---

## 11. Critères d’acceptation
- `data.json` chargé sans erreur  
- jaquettes affichées correctement  
- navigation tactile fluide  
- lecture MPD fonctionnelle (flux + fichiers locaux)  
- lecteur utilisable hors réseau  
- volume logiciel opérationnel  
- respect des règles de sécurité enfant  

---

## 12. État réel au 2026-12-06

### Ajouts du 2026-11-20 au 2026-12-06

- **Dossier Nouveautés / Novedades** (TICKET-158) — développé le 2026-12-06, endpoint vérifié
  au smoke test (35 épisodes en attente en français, 33 en espagnol au premier passage) ;
  réglages mémoire et ordre dans l'admin, vue Podcasts.
- **Skins refaits** : Noël « lumières de fête » et anniversaire « soirée dorée », validés
  par Thomas (et la guirlande par le petit) ; moteur canvas, interrupteur des skins
  (TICKET-079, 079bis).
- **Modes saisonniers revérifiés chaque minute** (TICKET-157) : l'anniversaire du
  20 novembre ne s'était pas affiché, la page chargée la veille n'avait jamais revu la date.
- **Bouton « ‹ » du lecteur** : ramène à l'écran d'où l'on vient quand c'est Nouveautés
  (`playerOrigin`), sinon à la liste d'épisodes du podcast.

### Implémenté et validé
- Son de démarrage (chime) : accord grave C2–G2–C3–G3–E4 via Web Audio API, sans fichier audio — `playStartupChime(volume)` (TICKET-023 ✅)
  - Sine pour les basses (C2/G2/C3), triangle pour les aigus (G3/E4) — deux oscillateurs ±3 cents par note (chorus naturel)
  - Reverb profond (delay 0.35 s, feedback 0.42), attaque 0.4 s, queue 6 s — ambiance orgue/carillon
  - Config : `chime_enabled` / `chime_volume` dans `web/lecteur/config.json`
  - Déclenché au premier `touchstart` après le chargement (contourne la politique autoplay de Chromium)
- Fix screensaver : remplacement de `pointermove` par `pointerdown/touchstart/click` — évite les events fantômes sur Pi
- Navigation fonctionnelle bout en bout — 5 écrans à l'origine (TICKET-050 ✅), **9 aujourd'hui** avec favoris, chambre et nouveautés
- Filtre par langue via drapeaux FR/🇨🇴 (champ `langue` dans `data.json`)
- Commandes MPD via `radio.php` (play, pause, playfile, volup, voldown, status, seekcur, seekid, get_output, set_output, next_episode, prev_episode, now_playing)
- Polling MPD conditionnel (actif uniquement sur l'écran lecteur)
- Webradio France Inter + Radio Nacional fonctionnelles
- Mode kiosque Chromium au boot (TICKET-039 ✅)
- Pipeline RSS → téléchargement → MPD opérationnel (18 podcasts, 2 radios)
- Jaquettes podcasts dans `web/lecteur/images/{id}.jpg` (accessible Apache) (TICKET-049 ✅)
- Images épisodes dans liste épisodes avec fallback jaquette podcast (TICKET-054 ✅)
- Grille 2 colonnes pour podcasts et épisodes (TICKET-053 ✅)
- Barre de statut : heure + batterie (`/index.php?action=battery_data` → `battery_stats.json`) + indicateur charge (TICKET-052 ✅)
- Reprise automatique de la position de lecture via `localStorage` (TICKET-043 ✅)
- Barre de progression + scrubbing tactile (TICKET-042 ✅)
- Appui sur la jaquette player = pause/lecture via overlay (TICKET-041 ✅)
- Flèches ⏮⏭ épisode précédent/suivant dans le player (TICKET-044 ✅)
- Barres de progression synchronisation en temps réel dans l'IHM parent (TICKET-063 ✅)
- Volume logiciel MPD depuis l'IHM enfant (TICKET-034 ✅)
- Webradio en premier dans la grille (TICKET-060 ✅)
- Enchainement automatique épisodes : détection transition `play → stop` via `lastMpdState` (TICKET-069 ✅)
- Tracking lecture côté serveur via `play_tracker.py` (MPD idle) — source de vérité unique (TICKET-086 ✅)
- Bug mini-lecteur radio corrigé (TICKET-072 ✅)
- Contrôle parental : grille horaire + verrou langue (TICKET-071 ✅)
- Durées épisodes via ffprobe (TICKET-059 ✅)
- Extinction écran automatique : `hechicero-idle.service` + `idle_screen.sh` (session 10 ✅)
- Alertes batterie 30 min / 10 min, popup branchement (TICKET-082 ✅)
- Radios et podcasts mis à jour en temps réel sans redémarrage kiosque (TICKET-100 ✅)
  - PHP : add/edit/delete radio → `sync_radios_to_data_json()` met `data.json` à jour immédiatement
  - PHP : delete_podcast → retrait immédiat de `data.json`
  - PHP : add_podcast → ingest ciblé `--podcast <id>` déclenché en background
  - Lecteur : `openRadioCatalog()` et `goToPodcasts()` rechargent `data.json` à chaque visite
  - Lecteur : `setInterval` 5 min pour config/parental (contrôle parental, config veille)
- Rafraîchissement **automatique du catalogue affiché** sans rechargement du kiosque — TICKET-114 ✅
  - Le trou que TICKET-100 laissait : `loadData()` était bien rappelé toutes les 5 min, mais **l'écran déjà affiché n'était jamais re-rendu**. `goToPodcasts()` était le seul endroit qui enchaînait chargement puis rendu → tant que l'enfant ne quittait pas la grille pour y revenir, un podcast fraîchement ingéré n'apparaissait jamais
  - `radio.php` : action `data_version` → `{mtime, size}` de `data.json`. Deux `stat()`, assez léger pour un polling à 10 s, au lieu de retransférer les ~700 Ko du catalogue. **mtime ET size** : mtime seul rate une réécriture dans la même seconde, size seule rate un remplacement de même taille
  - `index.html` : `pollCatalogVersion()` toutes les 10 s compare la signature ; au moindre changement, `refreshCatalogInPlace()` recharge `data.json` et re-rend l'écran visible. Le tick 5 min appelle désormais `refreshCatalogInPlace()` au lieu de `loadData()` — c'est ce qui bouche le trou d'origine
  - ⚠️ **Précaution 1** — la position de lecture est ré-ancrée sur le **chemin audio** (`findEpisodeByAudio()`), jamais sur `currentIdx` : l'ingest insère les nouveaux épisodes **en tête** de liste, donc l'index désignerait un autre épisode et `next`/`prev` partiraient sur le mauvais. Même famille de piège que TICKET-108
  - ⚠️ **Précaution 2** — les écrans `player` / `radio-player` ne sont **jamais** re-rendus : la lecture en cours ne doit pas clignoter parce qu'un ingest s'est terminé en arrière-plan
  - ⏳ Le test visuel de bout en bout (nouveaux podcasts apparaissant seuls sur la grille pendant un ingest complet) reste à confirmer
- Écran de veille (overlay JS `#sleep-overlay`, `retro`/`modern`/`classic` ± horloge) — TICKET-102
  - Déclenché par `resetSleepTimer()`/`activateSleep()` côté client, réveil sur `click`/`keydown` réels uniquement (`touchstart`/`pointermove` explicitement exclus — faux positifs du panneau tactile CTP)
  - Config `sleep_enabled`/`sleep_delay`/`sleep_mode` (`web/lecteur/config.json`, admin → Expert)
  - **Bug corrigé le 2026-07-09** : `checkParentalTime()` (vérif horaires parentaux, toutes les 30s) rechargeait la config et resettait le timer de veille à *chaque* appel, même sans rien de changé — si `sleep_delay` dépassait 30s, la veille ne pouvait alors jamais se déclencher naturellement. Fix : `applySleepConfig()` ne reset le timer que si la config a réellement changé (ou 1er chargement)
  - Traceur de debug temporaire (`logSleepEvent()` → action `sleep_log` de `radio.php` → `data/sleep_debug.log`, `tail -f` en SSH) laissé en place, à retirer une fois le fix confirmé stable dans la durée
  - Mécanisme distinct de la coupure d'écran système (`hechicero-idle.service`, voir `docs/70-SERVICES_SYSTEMD.md` §6) — un bug sur l'un ne dit rien sur l'état de l'autre
- Réveil fiable de la dalle après veille — TICKET-115 ✅ (corrigé et confirmé le 2026-08-04)
  - Symptôme : par intermittence l'écran restait noir après une extinction de veille, seul un reboot ramenait l'image. VNC (sortie virtuelle) continuait de fonctionner et masquait le problème
  - Diagnostic pris **pendant** la panne : `wlr-randr` annonçait « Enabled: yes », le bon mode courant, EDID du JRP7003 lu ; `dmesg` sans aucun événement HDMI depuis le boot. Le Pi se croyait en train d'afficher
  - **Cause racine** : `wlr-randr --on --preferred` ne déclenche **aucun modeset** si le connecteur est déjà actif et déjà au mode préféré — reposer le même mode est un no-op, la dalle éteinte n'est jamais réveillée
  - Correctif dans `scripts/screen_dpms.sh` : rebond de mode `1280x720@60` → `sleep 3` → `1024x600@59.821`, seule séquence qui ramène l'image à coup sûr
  - ⚠️ **`on` ne rebondit pas systématiquement** : `buttons_daemon.py` appelle `screen_dpms.sh on` à chaque appui du bouton GPIO23 (écran Chambre). Un rebond inconditionnel faisait clignoter l'écran déjà allumé (régression constatée). Donc `on` = ne rien faire si « Enabled: yes » ; le rebond forcé est isolé dans une action **`rescue`** déclenchée à la main en SSH — le cas « Enabled: yes mais dalle noire » n'étant pas détectable depuis le Pi
  - Actions : `off` · `on` · `rescue` · `status` ; chaque bascule journalisée dans `data/screen_dpms.log`
  - Secours si « Not Support » à l'écran : `export WAYLAND_DISPLAY=wayland-0 XDG_RUNTIME_DIR=/run/user/1000` puis `wlr-randr --output HDMI-A-1 --mode 1024x600@59.821`
- Bascule sortie audio HP/Casque — TICKET-031 ✅
  - DAC USB KT USB Audio + HiFiBerry, sur cartes ALSA dont le numéro **dérive d'un boot à l'autre** (bug 2026-07-03 : card 2/3 inversés vs. setup initial) → `/etc/mpd.conf` doit référencer les cartes par nom (`hw:CARD=sndrpihifiberry,DEV=0` / `hw:CARD=Audio,DEV=0`), jamais par numéro
  - MPD configuré avec 2 sorties : `My ALSA Device` (HiFiBerry, HP) + `Casque USB` (DAC USB, casque)
  - Bouton pill dans la statusbar (icône haut-parleur / casque SVG, surligné cyan en mode casque)
  - `radio.php` : actions `get_output` / `set_output` (enableoutput/disableoutput MPD 0-indexed)
  - Volume mémorisé par mode (localStorage `hechicero_vol_hp` / `hechicero_vol_casque`, IHM 0–100%)
  - `currentVolumeMax()` retourne `VOLUME_MAX_SPEAKERS` ou `VOLUME_MAX_HEADPHONES` selon `audioMode`
  - Séquence bascule : volume réglé AVANT la bascule MPD (évite le pic sonore)
  - **Gain casque (TICKET-116, 2026-08-03, pas encore testé en voiture)** : niveau jugé trop faible en écoute nomade. Chaîne vérifiée de bout en bout, **aucune atténuation cachée** — mixer `Headphone` du DAC KT USB Audio à 100 %/0.00 dB, EQ plat à 50, `headphones_max = 100`, `mpc volume` atteint bien 100. **Le DAC KT USB Audio est le facteur limitant, pas un bridage logiciel.** Appliqué : `volume_normalization "yes"` dans `/etc/mpd.conf` + bandes EQ casque 1/2/4 kHz de 50 → 70 (~+5 dB) via `amixer -D eqcasque` (cf. TICKET-030). Si insuffisant, le levier suivant est matériel
  - Bascule manuelle définitive : IHM (bouton pill) + bouton physique GPIO17 ("source", cf. TICKET-091). La détection automatique du branchement casque (LM393, puis jack switché) a été testée sous deux approches différentes et abandonnée dans les deux cas — le bouton manuel est la solution retenue pour de bon, pas une étape transitoire
- Navigation épisode pilotable par bouton physique GPIO — TICKET-091/101 ✅ définitif
  - `radio.php` : actions `next_episode` / `prev_episode` — retrouvent l'épisode en cours à partir du **fichier réellement joué par MPD** (`mpd_currentsong()`, jamais un état mémorisé, même principe que `get_output`), le comparent à `data.json`, lancent l'épisode voisin. Répondent `ok:false` (`out_of_bounds` / `no_current_episode`) en bout de série, webradio en cours, ou MPD à l'arrêt. Nouvelle action `seek_relative` (`seekcur ±N`) pour le maintien tap-ou-maintien ci-dessous
  - `radio.php` : action `now_playing` (lecture seule) — utilisée par `syncNowPlaying()` (`index.html`, appelée dans `refreshStatus()` toutes les 3s) pour resynchroniser titre/jaquette/badge si la piste a changé via un bouton physique plutôt qu'un tap écran ; ne relance jamais `playfile`
  - `scripts/buttons_daemon.py` + `scripts/buttons_daemon.service` (actif sur le Pi) : daemon GPIO 9 broches (poll unique 10ms, anti-rebond à 3 niveaux), remplace `button_toggle_test.py`/`.service` (bring-up temporaire)
  - ✅ **Mapping GPIO ↔ bouton confirmé (TICKET-101, boîtier réel)** : GPIO25 = source HP/casque, GPIO13 = vol−, GPIO17 = précédent, GPIO12 = play/pause (fusionné, un seul bouton), GPIO27 = suivant, GPIO5 = vol+, GPIO16 = favori (TICKET-046, codé le 2026-07-19 — tap = bascule le favori, maintien = écran favoris), GPIO23 = bouton isolé (emplacement antenne) — écran Chambre domotique (TICKET-112, toggle ouvre/ferme + réveil dalle), GPIO6 = non câblé
  - Suivant/précédent en tap-ou-maintien (`TAP_OR_HOLD`) : tap = épisode suivant/précédent (inchangé), maintien > 0.4s = recherche par pas de 5s dans l'épisode en cours — valeurs pas encore confirmées par Thomas en usage prolongé
  - Montage physique du boîtier (jack casque, DAC USB, câblage bouton source) terminé — confirmé par Thomas le 2026-07-17

### Architecture technique
- `index.html` : fichier unique (HTML + CSS + JS)
- Viewport : 1024×600 px paysage (**JRP7003** 7" IPS — cf. `80-hardware.md`)
- Dark mode, accent cyan `#00c8ff`, accent radio ambre `#c8a050`
- Cover podcasts : `web/lecteur/images/{id}.jpg` (chemin relatif dans `data.json`)
- Audio épisodes : chemin filesystem MPD (`/home/thomas/hechicero/podcasts/{id}/audio/*.mp3`)
- Batterie : `/index.php?action=battery_data` (primaire) → fallback `../status.json` (lecture seule, fichier statique)

### Non implémenté (tickets ouverts)
- Série easter egg « Décisions Prises » (TICKET-058) — EP0 et EP1 écrits, production audio à faire

**C'est le seul reste côté lecteur.** Le gain casque (TICKET-116) a été validé en voiture le
2026-08-17, et le rafraîchissement de catalogue (TICKET-114) est vérifié à chaque smoke test
— §4, qui modifie `data.json` puis observe le rechargement effectif par le kiosque.

> Section revue le 2026-12-06 (Nouveautés, skins, TICKET-157) ; revues précédentes ci-dessous.
>
> Revue du 2026-08-21 ; l'historique de la revue du 2026-08-04 suit.
> **Ajouts du 2026-08-21** : écran technique caché (TICKET-119), webradios activables une par une (TICKET-145), veille unifiée sur un seul délai (TICKET-138).
>
> Revue du 2026-08-04. Trois entrées retirées, les tickets étant déjà `[x]` au backlog : TICKET-023 (chime livré), TICKET-004 (contenu ES livré) et TICKET-117 ex-090 (fichiers morts — `app.js`, `style.css`, `lecture.html` n'existent plus ; les `*.bak` restants ont été supprimés et sont désormais couverts par `.gitignore`).

---

## 13. Modifier le lecteur — à lire avant de toucher au fichier

### ⚠️ Le code servi n'est pas le code qui s'exécute

Le kiosque charge `index.html` **une fois** et le garde en mémoire. Éditer le fichier ne
change rien à l'écran tant qu'on ne recharge pas la page :

```bash
sudo runuser -u thomas -- env WAYLAND_DISPLAY=wayland-0 \
  XDG_RUNTIME_DIR=/run/user/1000 /usr/bin/wtype -k F5
```

**Sans ça, on teste l'ancienne version en croyant tester la nouvelle.** C'est arrivé le
2026-08-21 : le daemon écrivait correctement la demande d'écran, le disque savait la
traiter, et rien ne s'affichait. ⚠️ **Le smoke test ne peut pas voir ce cas** — il compare
la réponse d'Apache au fichier du disque, pas ce que Chromium exécute.

### ⚠️ Toute boucle périodique se vérifie contre le délai de veille

Une boucle plus courte que `screen_off_delay` qui appellerait `resetSleepTimer()`
empêcherait **définitivement** la veille de se déclencher. C'est arrivé : `checkParentalTime`
tournait toutes les 30 s et réarmait le compte à rebours à chaque passage.

Le délai est passé de 60 s à **600 s**, or toutes les boucles de l'IHM tournent entre
100 ms et 60 s : **aucune n'est naturellement à l'abri**. Le garde `changed` de
`applySleepConfig` — qui ne réarme que si la configuration a réellement changé — est
désormais la seule protection. Deux tests du smoke test le verrouillent.

### ⚠️ Un nouvel écran doit recevoir les chapeaux des skins

Chaque écran ajoutait autrefois son bonnet à la main, et l'écran Nouveautés l'avait oublié.
Toute jaquette passe désormais par `skinHatMarkup(petit)`, qui renvoie le bonnet de Noël ou
le chapeau de fête selon le skin actif — l'utiliser dans tout nouveau rendu de jaquettes.

### ⚠️ Les skins ne démarrent qu'une fois l'interrupteur connu

`NOEL_ACTIVE` / `ANNIV_ACTIVE` ne sont plus calculés au chargement : `demarrerSkins()` les
fixe à la première réponse de `parental_status`. Avant ce moment ils valent `false` — ne pas
s'en servir dans du code exécuté au démarrage.

### ⚠️ Ne jamais uniformiser les réponses de `radio.php` en JSON

L'interface enfant lit `action=status` en **texte MPD brut** (`sendRadio('status')` puis
`parseMpd()`). Passer tout en JSON casserait le lecteur. C'est aussi pourquoi `http_get()`
côté boutons distingue « réponse non-JSON » (normal) et « échec de transport » (une vraie
panne, qui doit alerter).

### Ce qui rend ce fichier délicat

`index.html` fait environ 4 000 lignes : structure, style et logique dans un seul fichier.
C'est **assumé** — pas de build, pas de dépendance, un `scp` suffit à déployer, et la page
démarre instantanément sur un Pi. La contrepartie est qu'il faut chercher avant d'ajouter :
beaucoup de mécanismes génériques existent déjà (`request_screen`, `pollCatalogVersion`,
`data_version`) et n'attendent qu'à être réutilisés.

---

## 14. Évolutions prévues

> Liste purgée le 2026-08-04 : elle annonçait encore comme « à venir » des choses livrées depuis longtemps.

- Série easter egg « Décisions Prises » (TICKET-058) — le seul vrai reste côté lecteur

**Retirés parce que livrés** : dossier Nouveautés (TICKET-158, 2026-12-06), skins refaits (TICKET-079/079bis, 2026-12-06), favoris (TICKET-046, clos le 2026-07-19), boutons physiques GPIO (TICKET-091/101), script d'intégrité (TICKET-048), son de démarrage (TICKET-023), limiteur d'exposition sonore (TICKET-087).
**Retirés parce qu'annulés** : carrousel de jaquettes (TICKET-047), animations fade/slide (TICKET-037) — décisions du 2026-07-18, voir `docs/90-BACKLOG.md`.

---

## 15. Référence UX
Les règles UX détaillées sont décrites dans :
- `docs/25-UX_GUIDELINES.md`
- dossier `UX Design/` (vision, personas, parcours, spécifications)

Le lecteur doit rester strictement aligné avec ces documents.
