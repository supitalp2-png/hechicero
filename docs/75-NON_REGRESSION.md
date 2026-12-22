# Non-régression — Registre des zones à risque

> Dernière mise à jour : 2026-08-05 — création du registre.

Ce document est la **mémoire des pannes** du projet. Il existe parce que sur Hechicero,
les bugs ne reviennent pas par hasard : ils reviennent toujours **aux mêmes endroits**.

Règle fondatrice :

> **Toute panne constatée doit repartir avec un test de garde.**
> Un bug corrigé sans test ajouté n'est pas corrigé, il est en sursis.

L'exécutable de ce document, c'est `scripts/smoke_test.sh`. Ce fichier-ci en est la
carte : il dit *pourquoi* chaque test existe, et *quelles zones ne sont pas encore
couvertes*.

---

## 1. Les trois moments

### 🔸 1.1 Avant une modification — évaluer le risque

Avant d'écrire la moindre ligne, on regarde si le changement touche une zone du §3.
Si oui : **on annonce le risque, on nomme le bug historique correspondant, et on
attend une validation explicite.** Pas de « je pense que ça passe ».

Le format d'alerte attendu :

```
⚠️ RISQUE DE RÉGRESSION — Zone Z2 (services durcis)
   Historique  : TICKET-011 → TICKET-120, boutons physiques morts 2 semaines sans alerte
   Ce qui peut casser : le service ne pourra plus écrire son tube dans scripts/
   Vérification après : test 5 du smoke test + retrait manuel du fichier de travail
   → Tu valides ce risque ?
```

### 🔸 1.2 Après une modification — vérifier que ça marche encore

Le minimum non négociable : **la radio joue toujours**. Le smoke test le prouve.
Voir §4 pour le bloc de commandes.

Aucune livraison n'est déclarée saine tant que le smoke test n'est pas passé au vert
(ou que ses avertissements ne sont pas expliqués un par un).

### 🔸 1.3 Après un bug — apprendre

Dès qu'une panne est comprise, avant même de la corriger :

1. Ajouter ou compléter une zone au §3 (le piège, pas seulement le symptôme).
2. Écrire le test de garde dans `scripts/smoke_test.sh`.
3. Vérifier que **le nouveau test échoue sur le code d'avant le correctif**. Un test
   de garde qui n'aurait pas attrapé le bug d'origine ne sert à rien.
4. Mettre à jour le §5 si la zone passait de « non couverte » à « couverte ».

---

## 2. Ce qui compte comme « la radio fonctionne »

Par ordre de gravité. Les trois premiers sont bloquants : si l'un tombe, l'objet est
mort pour l'enfant, et aucune fonctionnalité ne justifie de les casser.

| # | Fonction vitale | Preuve |
|---|-----------------|--------|
| V1 | MPD répond et peut jouer | sonde socket Unix sous `timeout` (jamais `mpc`) |
| V2 | L'écran s'allume et l'IHM répond au toucher | `screen_dpms.sh status` + rendu kiosque |
| V3 | Le catalogue se charge (`data.json` valide) | endpoint `data_version` + rechargement observé |
| V4 | Les boutons physiques répondent | `buttons_daemon` vivant **et** tube lgpio recréable |
| V5 | Lecture d'un podcast **local**, réseau coupé | invariant §1.1 de `15-INVARIANTS.md` |
| V6 | Webradio, réseau présent | dépend du réseau, donc jamais bloquant |

---

## 3. Registre des zones à risque

### 🔴 Z1 — MPD : démon, socket, flux réseau

**Le piège** : MPD se fige **sans crasher et sans rien journaliser**. `systemctl status`
affiche `active (running)` pendant que plus rien ne joue. Quand un flux HTTP meurt sans
`FIN` ni `RST` (partage de connexion qui disparaît), la socket devient un trou noir, le
thread `io` reste parqué en tenant le verrou du flux, et tout le démon s'empile derrière.

**Le piège dans le piège** : `mpc` **n'échoue pas** face à un MPD figé — il attend. Tout
test qui passe par `mpc` se fige avec lui et ne rapporte jamais rien. C'est ce qui a permis
à un MPD bloqué de passer 24 h inaperçu.

**Fichiers** : `/etc/mpd.conf`, `scripts/mpd_watchdog.py`, `web/radio.php`, `web/lecteur/radio.php`

**Historique** : TICKET-122 (figeage réseau) · TICKET-030 (incident `mpd.socket` via alsaequal,
procédure de récupération en §6.4.1) · reprise auto au boot (`restore_paused` absent de `mpd.conf`)

**Test de garde** : smoke test §5 — sonde `/run/mpd/socket` via `mpd_watchdog.py --probe`
sous `timeout 10`, + vérification que `mpd_watchdog` tourne.

**Troisième piège — croire MPD mort alors qu'il va bien (2026-08-26, TICKET-149)** :
`clic_confirmation.py` attendait la sous-chaîne `OK\n` dans le tampon de la socket. Or la
bannière d'accueil vaut `OK MPD 0.24.0\n`, qui ne la contient pas. Le client attendait
donc une réponse **déjà reçue**, jusqu'au délai de garde, et rapportait « socket
injoignable » sur un MPD en pleine forme.

> Le protocole MPD est délimité **par des lignes**. Une réponse se termine par une ligne
> valant exactement `OK`, ou commençant par `ACK `. On lit avec `makefile()` et
> `readline()` — jamais en cherchant un motif dans un tampon d'octets.

⚠️ **Un faux négatif sur la santé de MPD est aussi grave qu'un faux positif.** C'est le
symptôme exact du TICKET-122 : recopié dans un chien de garde, ce défaut déclencherait un
SIGKILL sur un démon sain, en boucle.

Et la vraie leçon est ailleurs : **`mpd_watchdog.py` lisait déjà correctement**, trois
fichiers plus loin, avec échéance et lecture ligne à ligne. Le tort a été d'écrire une
version naïve plutôt que de réutiliser une implémentation éprouvée. Avant d'ouvrir une
socket MPD, regarder ce qui existe.

**Règles à ne jamais enfreindre** :
- Jamais de `mpc` dans un script de test ou de surveillance.
- Toute sonde MPD porte un délai de garde.
- Lecture **ligne à ligne**, bannière comprise ; jamais de recherche de sous-chaîne.
- Ordre impératif de récupération : `stop mpd.service` → `reset-failed` → `start mpd.socket`.

---

### 🔴 Z2 — Services systemd durcis

**Le piège** : depuis le durcissement, `ProtectSystem=strict` rend le dépôt non
inscriptible. Un service qui a besoin d'écrire un fichier de travail dans `scripts/`
**ne tombe pas au moment du durcissement** — il continue de tourner tant qu'un fichier
créé *avant* traîne encore. La panne se déclare des semaines plus tard, sur une action
sans rapport, ou immédiatement sur une image SD fraîchement restaurée.

C'est le pire type de bug du projet : latent, invisible, et **non couvert par la sauvegarde**.

**Fichiers** : les 8 `scripts/*.service`

**Historique** : TICKET-011 (durcissement) → TICKET-120 (boutons physiques morts 2 semaines
plus tard, découvert par hasard) → TICKET-121 (audit des 7 autres, **ouvert**)

**Deuxième piège de la même zone, confirmé le 2026-08-05 (TICKET-122)** : `Requires=`
ne fait pas qu'ordonner le démarrage, il **propage l'arrêt**. `buttons_daemon`,
`play_tracker` et `audio_eq_apply` le portaient sur `mpd.service` : réparer MPD — ou
simplement le redémarrer — éteignait les boutons physiques et arrêtait le suivi
d'écoute. Pour `play_tracker` c'est silencieux : on perdrait des semaines de
statistiques sans rien voir. Les trois sont passés en `Wants=`.

Ces deux pièges ont la même origine : le durcissement de juillet a été appliqué **en
recopiant un modèle d'unité d'un service à l'autre**, sans vérifier ce que chaque
directive impliquait pour ce service précis. L'audit doit donc porter sur **toutes** les
directives, pas seulement `ReadWritePaths`.

**Test de garde** : smoke test §6 — absence de `Requires=mpd`, **absence de tout
`Requires=`** (généralisé le 2026-08-17 : l'ancien test ne cherchait que `mpd`, c'est
pourquoi `Requires=NetworkManager` dans `wifi_roam.service` était passé), `WorkingDirectory`
sous `/run` avec `RuntimeDirectory=` pour `buttons_daemon`, absence de `PrivateDevices=`, et
**dérive entre le dépôt et `/etc/systemd/system/`** (une unité corrigée mais jamais recopiée
donne l'illusion que le correctif est livré).
Plus, en §5 : absence de `sudo` dans le chemin d'arrêt critique, dépaquetage correct de
`read_level()`, marquage `simulation` du fichier de reprise, alerte si un `battery_critical`
traîne dans `last_session.json`, et détection du HAT. **Les quatre premiers échouent sur le
code d'avant le 2026-08-17** — ce sont donc de vrais tests de garde.
⚠️ **Reste non couvert** : la preuve qu'un service recrée son fichier de travail après
suppression (le faux positif de TICKET-120), et **le test réel d'arrêt critique** — laisser
la batterie descendre sous 15 % en étant présent. Aucun contrôle statique ne prouvera que le
Pi s'éteint vraiment.

**Troisième piège, et le plus coûteux — un durcissement retire un privilège dont le CODE
avait besoin (2026-08-17, TICKET-121)** : `NoNewPrivileges=true` **casse `sudo`**. Or
`battery_watchdog.py` appelait `sudo shutdown -h now`. Le service tournant déjà en
`User=root`, ce `sudo` n'apportait rien — et ne pouvait qu'échouer.

**Pourquoi personne ne l'a vu pendant un mois** : `run_command()` (`battery_common.py`)
avale l'exception **et** le code de retour, il ne renvoie que `stdout`. L'échec était donc
totalement muet. La protection contre la décharge profonde n'a jamais fonctionné depuis le
2026-07-19.

**Et le pire** : `--simulate-critical`, le seul chemin permettant de l'éprouver, était cassé
lui aussi (dépaquetage de deux valeurs sur un tuple de trois). **Les deux défauts se
couvraient l'un l'autre** — le chemin réel muet, et le chemin de vérification inutilisable.
D'où un service resté « le seul non prouvé » pendant un mois sans que ce soit un mystère.

⚠️ **Règle qui en découle** : quand on ajoute une directive de durcissement, **chercher dans
le code les endroits qui utilisaient le privilège retiré** — ne pas se contenter de relire
l'unité. `grep -n "sudo" scripts/*.py` a trouvé en une seconde ce qu'un mois d'usage
apparemment normal avait caché. Les candidats à vérifier : `sudo`, `setuid`, l'écriture hors
`ReadWritePaths`, l'accès à `/dev`, et les sockets d'autres sessions.

⚠️ **Corollaire sur les journaux** : un chemin d'urgence doit **journaliser son échec**. Un
arrêt d'urgence qui rate en silence est pire que pas d'arrêt du tout, puisqu'on se croit
protégé.

⚠️ **Un test ne doit jamais laisser de fausse trace** : `--simulate-critical` écrivait
`last_session.json` avec `shutdown_reason: "battery_critical"`, motif exact sur lequel
`web/index.php::battery_resume_payload()` déclenche la bannière de reprise. Le bureau
d'admin annonçait donc une coupure batterie qui n'avait jamais eu lieu. Le fichier est
toujours écrit — c'est l'objet du test — mais avec le motif `simulation`.

**Résultat de l'audit du 2026-08-17** : les 9 unités passées en revue sur toutes leurs
directives. Trois défauts réels (le `sudo`, le dépaquetage, `Requires=NetworkManager` dans
`wifi_roam.service`), un test menteur, un couplage inutile (`Wants=battery_tracker` dans
`battery_watchdog.service`), et une fausse alerte instructive (`sudo poweroff` dans
`INA219.py`, sous `__main__`, qui a mené à TICKET-128). Les 6 autres unités sont saines.

**Règles** :
- Un service durci **n'écrit jamais dans le dépôt**.
- Répertoire de travail volatil → `RuntimeDirectory=` (systemd le crée et le nettoie).
- État persistant → `data/`, déjà dans `ReadWritePaths`.
- **Jamais `PrivateDevices=`** (casse l'accès GPIO et audio).
- **Jamais `Requires=`** : aucune unité de ce projet n'a de raison d'être arrêtée parce que
  sa dépendance redémarre. `Wants=` + `After=`.
- **Jamais `sudo` dans un script lancé par une unité durcie** — `NoNewPrivileges` le bloque.
  Si le privilège est nécessaire, c'est `User=root` ou `runuser`.
- Validation d'un durcissement = **supprimer le fichier de travail, redémarrer, vérifier
  qu'il se recrée**. Pas « le service est vert ».

---

### 🟠 Z3bis — Combinaisons de boutons : l'effet de bord est la règle, pas l'exception

**Le piège** : sur cet appareil, chaque bouton agit **à l'appui**. Toute combinaison
déclenche donc les actions individuelles de ses membres avant d'être reconnue comme
combinaison. Deux remèdes existent, et **ils ne sont pas interchangeables** :

| Combinaison | Broches | Nature des boutons | Remède |
|---|---|---|---|
| Écran technique (119) | 23 · 25 | action unique | action **différée** de 300 ms |
| Signalement écran noir (149) | 5 · 13 | **à répétition** | **répétition inhibée**, premier appui conservé |

Différer le volume aurait rendu la radio molle — Thomas l'a explicitement refusé pour les
sept boutons hors combinaison 119. Inversement, se contenter d'inhiber la répétition sur
23/25 ne servirait à rien, ils ne répètent pas. **Le remède dépend du type de bouton, et
recopier l'un sur l'autre casse quelque chose dans les deux sens.**

**Deuxième règle** : une combinaison dont l'effet est irréversible pour l'utilisateur —
ici un redémarrage — doit tenir **plus longtemps** qu'une combinaison anodine. 3 s pour
ouvrir un écran, 5 s pour redémarrer. Un enfant de 7 ans tient deux boutons trois
secondes par jeu.

**Fichiers** : `scripts/buttons_daemon.py` (`EtatCombinaison`, `COMBO_PINS`,
`COMBO_INCIDENT_PINS`)

**Historique** : TICKET-119 · TICKET-149

**Test de garde** : `scripts/test_boutons.py` — vérifie que chaque combinaison déclenche
à **sa** durée et une seule fois, qu'aucune broche n'est partagée entre les deux, que les
broches de signalement sont bien des broches à répétition, et que le verdict `en_cours`
est renvoyé **sans interruption** pendant tout l'appui (c'est lui qui inhibe la rafale de
volume : s'il se coupait, rien d'autre ne casserait et le défaut passerait inaperçu).

---

### 🟠 Z3 — Boutons physiques GPIO

**Le piège** : `buttons_daemon` peut être `active (running)` tout en étant incapable de
lire un appui (cf. Z2). Le mapping des 9 boutons est confirmé mais fragile : `next`/`prev`
sont tap-ou-maintien (maintien = seek 5 s), GPIO16 = favoris, GPIO23 = réveil écran.

**Fichiers** : `scripts/buttons_daemon.py`, `scripts/buttons_daemon.service`

**Historique** : TICKET-120 · TICKET-046 (favoris) · TICKET-112 (GPIO23)

**Test de garde** : partiel — smoke test §5 (service vivant). **La couverture réelle
manque** : rien ne prouve qu'un appui produit une action.

---

### 🟠 Z4 — Écran, veille et DPMS

**Le piège** : `wlr-randr --on --preferred` est un **no-op silencieux** si la sortie est
déjà dans le bon mode — la dalle reste noire alors que la commande renvoie 0. Il faut un
**rebond de mode** pour la réveiller. Symétriquement, `on` sur un écran déjà allumé ne
doit **rien** faire, sinon le bouton antenne fait clignoter l'écran.

Deuxième piège, plus vicieux : un timer périodique peut **réarmer le timer de veille en
boucle**. `checkParentalTime` (30 s) était plus court que `sleep_delay` : l'écran ne
s'éteignait jamais.

**Cinquième piège, et il annule une partie des quatre autres (2026-08-25, TICKET-149)** :
l'écran noir récurrent **n'a jamais été un problème logiciel**. Diagnostic pris à chaud,
appareil en panne : la page battait depuis 14 s, `grim` capturait le lecteur complet et
animé, `wlr-randr` annonçait `Enabled: yes`, et le noyau confirmait crtc-2 `active=1` en
1024x600 avec `tmds_char_rate=50250000` et un plan parfaitement dimensionné. Aucune erreur
DRM depuis le démarrage. **Le Pi émettait un signal vidéo valide sur une dalle noire mais
rétroéclairée.** Débrancher le câble HDMI a tout rétabli en une seconde.

`wlr-randr --off` coupe l'horloge TMDS. Le récepteur de la JRP7003 perd le verrouillage,
se fige, et **ne se re-verrouille pas** au retour du signal. Seul un cycle physique de HPD
et du +5 V le réinitialise.

> **La règle qui manquait** : un battement de cœur prouve que le JavaScript **s'exécute**.
> Il ne prouve pas que la page **s'affiche**. Ce sont deux étages différents, et pendant
> des mois toute l'instrumentation a mesuré le premier pour diagnostiquer une panne du
> second.

**Méthode à réutiliser telle quelle** — descendre les étages un par un, chacun avec sa
propre preuve, sans jamais déduire l'étage suivant du précédent :
`page (battement)` → `Chromium (grim)` → `compositeur (wlr-randr)` → `noyau (/sys/class/drm)`
→ `matériel (état DRM : CRTC actif ? plan dimensionné ? tmds_char_rate ?)` → `dalle (l'œil)`.
Le premier étage qui ment est la cause. Ici les six premiers disaient vrai.

⚠️ **Conséquence sur les tickets antérieurs** : le rebond de mode du TICKET-115
« fonctionnait » sans rien réparer, et ni swayidle (TICKET-123) ni le gel du kiosque
(TICKET-127) n'ont jamais été en cause sur ce symptôme.

**Sixième piège — corriger un symptôme dont on n'a pas la cause (2026-08-26, TICKET-138)** :
j'ai attribué les « écrans noirs sur dalle allumée » au désaccord entre l'overlay de
veille (60 s) et l'extinction physique (600 s), et j'ai aligné les deux. Le TICKET-149 a
établi ensuite que ces écrans noirs venaient du **récepteur HDMI de la dalle**. Le
correctif ne réparait donc rien — et il a cassé une fonctionnalité voulue : les deux
délais devenus égaux, l'écran de veille rétro s'affichait à la seconde où la dalle
s'éteignait, donc n'était plus jamais visible.

> **Deux règles, apprises au prix de trois passes sur le même ticket.**
> 1. Un correctif fondé sur une cause supposée doit être **réexaminé** quand la vraie
>    cause est trouvée ailleurs. Il ne devient pas inoffensif parce qu'il est en place.
> 2. Quand deux minuteries doivent s'enchaîner, l'invariant à tenir n'est aucune des deux
>    valeurs, c'est leur **ordre**. On le borne dans le code
>    (`min(sleep_delay, screen_off_delay − 30)`) plutôt que d'espérer que deux réglages
>    libres restent cohérents après un passage dans l'admin.

**Et le garde valait aussi peu que le correctif** : il cherchait l'expression
`Number(cfg.screen_off_delay ?? cfg.sleep_delay` dans le source. Il aurait laissé passer
**les deux** régressions, chacune étant une expression parfaitement valide. Le garde
actuel lit ce que la page a *réellement calculé* — `delay_ms` dans `sleep_debug.log` — et
le compare au délai d'extinction. Encore un cas de « vérifier un comportement, pas un
texte ».

⚠️ **Corollaire opérationnel** : `grep` sur les journaux du projet doit porter `-a`. Ils
finissent par contenir des octets NUL, et grep bascule alors en mode binaire — il répond
« binary file matches » au lieu de la ligne. `duree_extinction()` en est mort en silence
le 2026-08-26, ce qui aurait vidé le rapport du TICKET-149 sans le moindre message.

**Quatrième piège — l'instrumentation elle-même peut mentir (2026-08-23, TICKET-147)** :
le guetteur de gel `kiosk_freeze_watch.py` datait l'âge du battement en comparant deux
**heures murales**. Le Pi démarre sans réseau ; quand le NTP répond, l'horloge **bondit**,
et le dernier battement — écrit avant le bond — paraît vieux d'exactement la taille du
saut. Les **deux seules** alertes jamais émises étaient fausses, à moins de 15 s d'un
`timesyncd: Initial clock synchronization`.

> Un guetteur qui crie au loup ne guette plus rien. Deux faux positifs sur deux, et toute
> l'instrumentation du TICKET-127 ne valait plus rien — le vrai gel, quand il viendrait,
> se serait perdu dans le bruit.

**Règle** : une durée ne se mesure jamais sur l'heure murale d'un appareil qui peut la
repositionner. Quand les deux horodatages viennent de processus différents (ici la page
et le guetteur), `time.monotonic()` seul ne suffit pas — il faut surveiller la **dérive**
entre horloge murale et horloge monotone, qui ne bouge que sur un pas d'horloge.

Et le corollaire, qui vaut pour tout filtre anti-bruit : **vérifier que le détecteur
détecte encore**. `test_kiosk_freeze.py` teste autant le vrai gel que les faux positifs.

**Fichiers** : `scripts/screen_dpms.sh`, `scripts/idle_screen.sh`, `web/lecteur/index.html`,
`scripts/kiosk_freeze_watch.py`

**Historique** : TICKET-115 (écran noir) · TICKET-102 (veille jamais déclenchée) ·
TICKET-138 (overlay à 60 s, dalle à 600 s — clé absente de l'endpoint, cf. Z13) ·
TICKET-147 (faux gels sur saut d'horloge)

**Test de garde** : smoke test §1 — md5 de conformité, présence des 4 actions
(`off`/`on`/`rescue`/`status`), syntaxe bash, et vérification du no-op anti-clignotement
dans `data/screen_dpms.log`.

**Troisième piège, le plus contre-intuitif (2026-08-05, TICKET-123)** : `swayidle`
n'observe **que les entrées Wayland**. Il ne sait pas si la dalle est allumée, et il ne
voit **jamais** les boutons GPIO, lus par un processus Python. Son cycle est : compter le
délai → lancer `off` → **rester en état « déjà expiré »** jusqu'à une entrée réelle →
lancer `resume` → et seulement alors réarmer.

Donc **réveiller la dalle autrement que par le tactile laisse `swayidle` bloqué**, et
l'écran reste allumé indéfiniment. Prouvé : trois `on` à 18:34, 18:38 et 18:41 n'ont pas
empêché l'extinction programmée de 18:52.

⚠️ **Conséquence pour toute évolution** : appeler `screen_dpms.sh on` **ne remplace pas**
un événement d'entrée. Tout nouveau déclencheur de réveil (bouton, capteur, commande
distante) doit aussi signaler l'activité au compositeur, sinon il fige le cycle de veille.

✅ **Corrigé le 2026-08-17** : `buttons_daemon.signaler_activite()` émet une frappe clavier
virtuelle (`wtype -k Shift_L`, protocole Wayland) à **tout front descendant, sur n'importe
quelle broche**. Le compositeur la compte comme de l'activité, swayidle sort de son état
expiré et réarme.

**Détails qui comptent** :
- Le signal est posé dans la **boucle de polling**, pas dans les handlers : un seul point
  couvre les neuf boutons, y compris les « tap ou maintien » dispatchés à part, et un futur
  bouton en bénéficiera sans qu'on y pense.
- `Shift_L` est une modificatrice **seule** : aucun caractère inséré, aucun clic, donc aucun
  effet possible sur l'IHM enfant. On signale une présence, on ne pilote pas la page.
- **Étranglé à 5 s** : un rebond GPIO ou un bouton maintenu ne doit pas lancer une rafale de
  sous-processus.
- Best-effort en thread détaché, comme `wake_screen()` : ne jamais ralentir la boucle GPIO.
- `wtype` absent → un `warning` une seule fois, et le daemon continue.

**Bénéfice secondaire, au moins aussi important au quotidien** : un enfant qui n'utilise
**que** les boutons physiques voyait son écran s'éteindre au bout de 20 minutes alors qu'il
était en train de s'en servir. Ce n'est plus le cas.

💡 **Méthode de test à réutiliser** — le premier essai a demandé 25 minutes d'attente pour
rien. Il y a beaucoup plus rapide : quand swayidle est **déjà bloqué en état expiré**, le
premier vrai événement d'entrée déclenche son `resume` **immédiatement**, donc une ligne
`[sh<-swayidle] on` dans `data/screen_dpms.log` en une seconde. Cette ligne suffit à prouver
qu'il s'est débloqué — inutile d'attendre l'extinction suivante.

**Test de garde** : smoke test §5 — présence de `signaler_activite()` dans
`buttons_daemon.py` et de l'exécutable `wtype`. Les deux en `fail` : sans l'un ou l'autre, le
cycle de veille se refige silencieusement.

**Quatrième piège — DEUX RÉGLAGES CORRECTS, FAUX UNE FOIS DISSOCIÉS (2026-08-19,
TICKET-138)** : `sleep_delay` (60 s) pilotait l'overlay de veille JS, `screen_off_delay`
(600 s) l'extinction physique par `swayidle`. Deux minuteries indépendantes, sans aucun
lien. Entre les deux : **540 secondes de dalle allumée sur page noire**. En plein jour
l'horloge rétro est illisible, donc l'appareil paraît en panne.

⚠️ **Ce document affirmait que c'était « normal, pas un bug »** — et c'est exactement ce
qui a fait durer le problème des semaines. Signalé plusieurs fois par Thomas, cherché
comme un gel du kiosque (TICKET-127), introuvable : **rien n'était cassé**. Chaque moitié
faisait son travail. Le battement de cœur a innocenté la piste du gel en trente secondes
(2886 battements ininterrompus pendant l'épisode).

> **Cherché comme une panne de composant, un désaccord de configuration est
> introuvable.** Le réflexe « qu'est-ce qui a échoué ? » est aveugle à ce type de bug.

✅ **Corrigé le 2026-08-21** : l'overlay dérive désormais de `screen_off_delay`. Une seule
source de vérité — **aligner les deux nombres n'aurait pas suffi**, deux réglages libres
se désaccordent au premier passage dans l'admin. `sleep_delay` n'est plus qu'un repli.

🔴 **Conséquence à ne pas manquer** : le délai de veille passe de 60 s à **600 s**, alors
que **toutes** les boucles périodiques de l'IHM tournent entre 100 ms et 60 s. Le garde
`changed` de `applySleepConfig` — jusqu'ici une simple optimisation — devient la **seule**
chose qui empêche TICKET-102 de revenir. La marge qui nous protégeait est passée de ×5 à
÷10 en défaveur. Deux tests du smoke test §3 le verrouillent.

**Règle** : toute nouvelle boucle périodique côté IHM doit être vérifiée contre le délai
de veille avant d'être ajoutée — et ce délai vaut maintenant 600 s, donc **aucune** boucle
existante n'est naturellement à l'abri.

**Instrumentation disponible** : depuis TICKET-123, `data/screen_dpms.log` préfixe chaque
ligne de l'appelant sur deux niveaux (`[père<-aïeul]`). Un réveil inexpliqué s'attribue
désormais en une ligne.

**Quatrième piège — un écran noir n'est pas forcément un écran éteint (2026-08-17,
TICKET-127)** : la page peut **cesser d'exécuter du JavaScript** et rester affichée sur sa
dernière image peinte. Si cette image était l'overlay de veille, on obtient un écran noir
que rien ne lève — et **tous les indicateurs habituels restent au vert** : MPD joue, les
boutons GPIO répondent (ils ne passent pas par la page), `wlr-randr` annonce `Enabled: yes`
au mode natif, et `screen_dpms.log` ne contient aucun `off` puisque la dalle n'a jamais été
éteinte. Seul un rechargement de la page rétablit l'image.

⚠️ **Le réflexe de diagnostic à avoir**, dans cet ordre — il évite de repartir sur la
mauvaise piste comme la première fois :

| Observation | Ce que ça veut dire |
|---|---|
| un `off` récent dans `screen_dpms.log` | la dalle a été éteinte → piste DPMS, `screen_dpms.sh rescue` |
| aucun `off`, et `Enabled: yes` | la dalle affiche quelque chose → **c'est la page**, pas l'écran |
| `data/kiosk_heartbeat.json` vieux de plus de 60 s | la page n'exécute plus de JS → TICKET-127 |
| battement frais mais écran noir | overlay de veille bien vivant → chercher côté événements d'entrée |

**Comment on l'a prouvé, et pourquoi c'est solide** : dans `data/sleep_debug.log`, la boucle
de 5 min a écrit `apply_sleep_config` à 07:47:48 puis 07:52:48, et plus jamais. Ce n'était
pas une panne réseau : dans `loadParentalConfig()`, `applySleepConfig()` est appelé **hors
du `try/catch`** — même fetch en échec, la ligne partait quand même. Son silence ne peut
donc venir que de l'arrêt de l'exécution.

**Instrumentation** : la page envoie un battement toutes les 15 s
(`radio.php?action=kiosk_beat`) qui **écrase** `data/kiosk_heartbeat.json` — un état, pas un
journal, donc pas de fichier qui gonfle. `scripts/kiosk_freeze_watch.py` le surveille et,
au-delà de 60 s de silence, écrit **un seul** instantané dans `data/kiosk_freeze.log` :
`vcgencmd get_throttled` (sous-tension — suspect nº 1 depuis le changement de cellules,
TICKET-126), `wlr-randr`, état des processus Chromium (`stat`, `wchan`, RSS), `free -m`,
`dmesg`, `journalctl` des 10 dernières minutes, sonde du socket MPD. **Il observe
uniquement** : aucune relance de Chromium, aucun rebond de mode (décision de Thomas — un
guetteur qui répare masque la panne).

⚠️ **Contrainte sur le battement** : à 15 s il est bien plus rapide que `sleep_delay`
(120 s). Il ne doit donc **jamais** appeler `resetSleepTimer()`, sinon il rejoue le piège de
TICKET-102 en pire. Vérifié automatiquement : le smoke test §3 lit le corps de
`kioskHeartbeat()` et échoue s'il y trouve `resetSleepTimer`, `clearTimeout` ou
`sleepTimer`.

**Test de garde** : smoke test §3 (battement armé + absence d'effet sur le timer de veille)
et §5 (service actif + fraîcheur du battement, `fail` au-delà de 60 s).

⚠️ **TICKET-159 — l'état de l'écran se lit dans les lignes de RÉSULTAT, jamais de
DEMANDE.** `screen_dpms.sh` déduit « éteint / allumé » de son propre journal (wlopm ment,
wlr-randr ne sait pas). Il écrit « off — extinction demandée » avant d'essayer : compter
cette ligne, c'est croire éteint un écran que wlopm a refusé d'éteindre, puis agir — voire
rebondir — à l'appui suivant du bouton antenne. Seule « off — rétroéclairage coupé »
vaut extinction. Règle générale : tout journal qui sert d'état ne doit être lu que sur ses
lignes de résultat. Garde : smoke test §1, test de décision sur `derniere_bascule()`.

---

### 🟠 Z5 — `data.json` et rafraîchissement du catalogue

**Le piège** : `data.json` est la **source unique** du lecteur. Deux régressions typiques :
le tick périodique qui recharge les données **sans jamais re-rendre** (le catalogue neuf
n'apparaît pas), et le re-rendu qui frappe pendant la lecture (l'écran de lecture clignote
et l'enfant perd sa place).

**Fichiers** : `web/lecteur/data.json`, `web/lecteur/index.html`, `web/lecteur/radio.php`

**Historique** : TICKET-114 (catalogue auto)

**Test de garde** : smoke test §2, §3 et §4 — syntaxe PHP, endpoint `data_version`,
présence de `pollCatalogVersion` / `refreshCatalogInPlace` / `findEpisodeByAudio`, polling
armé à 10 s, tick 5 min corrigé, garde-fou `player`/`radio-player`, et preuve indirecte
par le journal Apache que le kiosque recharge réellement après un `touch`.

**Règles** : écriture atomique obligatoire (`write_json_atomic()`), et **jamais écraser un
JSON valide** — en cas d'erreur, on garde l'ancien.

---

### 🟠 Z6bis — `alsaequal` et LADSPA ne se combinent pas

**Le piège** : toute tentative d'empiler un `type ladspa` et l'`alsaequal` existant échoue,
**dans les deux sens**, sur une assertion qui ne dit rien du vrai problème :

```
aplay: pcm_params.c:170: snd1_pcm_hw_param_get_min: Assertion `!snd_interval_empty(i)' failed
```

Quatre variantes essayées le 2026-08-26 — LADSPA au-dessus de l'égaliseur, égaliseur
au-dessus de LADSPA, un seul greffon mono, la chaîne complète : toutes échouent. LADSPA
branché **directement sur `plughw`** fonctionne. `alsaequal` négocie mal les formats.

> **Règle** : sur une même voie, c'est `alsaequal` **ou** une chaîne LADSPA, jamais les
> deux. Une voie traitée contourne donc l'égaliseur — et l'interface doit le dire, sinon
> l'utilisateur tourne des curseurs sans effet.

**Ce que ce piège apprend au-delà du son** : une assertion ALSA ne nomme jamais le greffon
fautif. La seule méthode qui a marché est le **découpage** — quatre périphériques
temporaires, un par variante, pour laisser l'échec désigner sa cause. Essayer des
variantes au hasard aurait pu durer des heures.

**Deuxième piège de la même zone** : **MPD active par défaut toute sortie qu'il
découvre.** Au premier démarrage après l'ajout de la sortie traitée, les sorties 0 et 2
étaient actives **ensemble** sur le même matériel. Ça se reproduira à chaque perte du
fichier d'état de MPD : réinstallation, restauration d'image durcie, ajout d'une sortie.
Deux flux vers la même carte, c'est au mieux un doublon, au pire plus de son du tout.

**Fichiers** : `scripts/asound.conf` (`eqhp_dsp`), `/etc/mpd.conf`, `web/lecteur/radio.php`
(`hp_output_index`, action `set_dsp_hp`)

**Historique** : TICKET-151

**Test de garde** : smoke test §8 — lit les sorties MPD **par la socket, jamais par
`mpc`** (zone Z1), et échoue si deux sorties haut-parleurs sont actives, si aucune ne
l'est, ou si l'état réel contredit `dsp_hp_enabled` dans `config.json`.

⚠️ Les index de sortie sont **référencés en dur** : 0 = haut-parleurs, 1 = casque,
2 = haut-parleurs traités. Ne jamais insérer un `audio_output` avant eux dans
`/etc/mpd.conf`. Et attention en diagnostic : `mpc` numérote à partir de 1 quand le
protocole compte à partir de 0 — la sortie 2 est « Output 3 » pour `mpc`.

---

### 🟠 Z6 — Chaîne audio : ALSA, égaliseur, sorties

**Le piège** : les **numéros de carte ALSA (`hw:N,0`) ne sont pas stables** d'un boot à
l'autre. Toute référence par numéro finit par pointer la mauvaise carte. On référence
**toujours par nom** (`hw:CARD=…`) dans `mpd.conf`.

`alsaequal` écrit des états binaires dans `data/` : deux fichiers de **840 octets** sont
sains ; une taille différente signale l'incident de TICKET-030, dont la récupération passe
par la séquence `mpd.socket` (Z1).

**Fichiers** : `/etc/mpd.conf`, `scripts/audio_eq_apply.py`, `web/admin/audio_eq.php`,
`data/alsaequal_hp.bin`, `data/alsaequal_casque.bin`

**Historique** : bug sortie HP/casque (cartes instables) · TICKET-030 (EQ 10 bandes,
2 profils) · TICKET-116 (gain casque)

**Le gain casque est séparé de la courbe (TICKET-124, 2026-08-05)** : `bands_db` porte la
**forme**, `gain_db` porte le **niveau**. Les mélanger faisait perdre le gain réglé pour la
voiture dès qu'on chargeait un preset. Le gain n'existe **que** sur le profil casque, borné
à 0..6 dB : les haut-parleurs restent tenus par `speakers_max ≤ 80`, et on ne leur ouvre
pas de porte dérobée.

Pourquoi ce gain fonctionne là où monter le volume ne suffisait plus : le boost alsaequal
intervient **après** l'étage de volume de MPD, déjà à 100, et après le mixer du DAC, déjà à
0 dB. C'est la dernière marge disponible dans la chaîne.

Écrêtage assumé : chaque bande est plafonnée indépendamment à +12 dB. Sur un profil déjà
haut, les bandes saturées s'alignent et **la courbe s'aplatit**. L'IHM prévient avant
d'enregistrer, et `audio_eq_apply.py` journalise les bandes écrêtées.

**Où vit réellement la référence matérielle** (constaté le 2026-08-05, contre-intuitif) :
`mpd.conf` ne contient **aucun** `hw:`. Depuis TICKET-030, ses deux sorties pointent vers
les plugins alsaequal `eqhp` / `eqcasque`, et c'est `/etc/asound.conf` qui nomme les
cartes — correctement, par `plughw:CARD=sndrpihifiberry` et `plughw:CARD=Audio`.

⚠️ **Piège résiduel dans `asound.conf`** : le périphérique **par défaut** est encore
numéroté (`slave.pcm "hw:2,0"`, `card 2`). MPD ne l'emprunte pas, mais **tout ce qui ne
précise pas `-D` le fait** : son de démarrage, `aplay`, Chromium. Après une
ré-énumération des cartes, le chime de boot partirait dans le HDMI. Non corrigé à ce jour.

**Test de garde** : smoke test §8 — sorties MPD dirigées vers `eqhp`/`eqcasque` et non
vers du matériel numéroté · `hw:CARD=` présent dans `asound.conf` · avertissement si le
périphérique par défaut reste numéroté · taille des deux `.bin` à 840 octets ·
`speakers_max ≤ 80` · `gain_db` dans 0..6.

**Règle de sécurité enfant** : `speakers_max` ne dépasse jamais 80, et le gain casque ne
dépasse jamais 6 dB. Ce sont des invariants, pas des réglages.

---

### 🟡 Z7 — Réseau Wi-Fi

**Le piège** : les coupures Wi-Fi ne sont pas un bug à corriger, c'est une **condition
d'exploitation**. L'invariant est que tout le reste continue de marcher sans réseau. Une
modif qui rend une fonction locale dépendante du réseau est une régression, même si elle
marche parfaitement à la maison.

**Fichiers** : `scripts/wifi_watch.sh`, `scripts/wifi_roam.py`

**Historique** : TICKET-109 / TICKET-110 (4 épisodes) · déclencheur de TICKET-122

**Test de garde** : ⚠️ **manquant**. Le seul test qui vaudrait : couper le réseau et
vérifier qu'un podcast local joue toujours. Manuel pour l'instant.

---

### 🟡 Z8 — Batterie et cycles

**Le piège** : `level_end` était écrasé pendant la charge, ce qui **invalidait à tort les
vrais cycles profonds**. Un bug de mesure, donc silencieux : rien ne casse, les chiffres
sont juste faux.

**Second piège, celui de l'observabilité (2026-08-19, TICKET-141)** :
`should_record_point()` n'enregistrait un point que sur **changement** — bascule
charge/décharge, changement de mode MPD, variation de niveau ≥ 2 points, statut. Donc
**rien pendant un plateau**. Formulé autrement, et c'est la leçon à retenir :

> **Un échantillonnage déclenché par le changement ne peut pas documenter une
> absence de changement.**

L'enregistreur devenait muet exactement pendant le phénomène qu'on cherchait à étudier.
Pire, le **courant n'était pas un critère du tout** : la nuit du 2026-08-18, il s'est
effondré de +1111 à −60 mA pendant 6 h 53 et cela n'a été capté que par accident, parce
que le niveau bougeait au même moment — **3 points en 6 h 53**. Mesure de l'aveuglement :
sur un plateau de 30 minutes, l'ancien code retenait **0 point**.

**Troisième piège, la contrepartie (TICKET-141)** : `collect_once()` réécrivait
l'historique **entier** toutes les 60 s, qu'un point ait été retenu ou non — 196 ko ×
1440 = **283 Mo d'écriture par jour** sur la carte SD. Il n'existait **aucune purge** :
le fichier grossissait indéfiniment. Ajouter une cadence d'enregistrement sans borner la
rétention transforme une amélioration de diagnostic en **usure de carte SD** — panne
latente typique, invisible six mois durant.

⚠️ **Le piège dans le correctif lui-même** : `should_record_point()` renvoie un tuple dont
le **second élément** pilote `close_discharge()` / `close_charge()` / `new_cycle()`.
Ajouter la cadence plancher ou le courant à ce second élément fabriquerait **un faux cycle
toutes les 5 minutes**. Il doit rester strictement `transition or state_changed`.

**Quatrième piège — la table et sa compensation vont PAR PAIRE (2026-08-21, TICKET-137)** :
`_LIPO_TABLE` contient désormais des tensions **à vide**, mesurées. L'INA219, lui, mesure
sous charge. Retirer `tension_a_vide()` en gardant la table — ou régler
`internal_resistance_ohm` à zéro — rend le niveau **plus faux qu'avec l'ancienne courbe
générique**, et **rien ne plante**. À −2,2 A l'écart vaut 75 mV, soit environ 8 points :
la jauge plongerait dès qu'un podcast démarre, alors que rien n'a été consommé.

C'est le même schéma que le durcissement systemd de la zone Z2 : **deux éléments corrects
séparément, faux une fois dissociés.** Deux tests du smoke test §5 les maintiennent liés.

**Cinquième piège, et la leçon la plus transférable du projet — VALIDER DANS LA
MAUVAISE UNITÉ (2026-08-21, TICKET-142)** : la table mesurée a été validée sur un
**désaccord médian de 6,4 mV** entre deux cycles, annoncé comme une réussite. Personne
n'a converti ces millivolts en **points de pourcentage** — or cette conversion dépend
entièrement de la pente locale :

| bande | largeur | ce que valent 10 mV |
|---|---|---|
| 75-80 % | 5,0 mV | **10 points** |
| 80-85 % | 5,0 mV | **10 points** |
| 90-95 % | 9,0 mV | **5,6 points** |
| 0-70 % | 26-66 mV | 0,8 à 1,9 point |

6 mV d'accord, c'est excellent à 50 % et **sans aucune valeur à 80 %**. Résultat mesuré
sur l'appareil : la table annonçait **86 %** là où l'intégration du courant depuis la
charge pleine donnait **77,9 %**. L'ancienne table générique, elle, tombait juste — par
compensation de deux erreurs opposées (elle sur-évaluait, et l'usage de la tension brute
sous-évaluait d'autant en décharge). **Le correctif avait donc dégradé la partie de la
plage où l'enfant passe le plus clair de son temps.**

> **Une métrique de validation exprimée dans une autre unité que le produit ne valide
> rien.** Convertir dans l'unité de l'utilisateur avant de conclure.

**Remède livré (TICKET-142)** : comptage coulométrique **ancré**. Sous 70 %, la table
fait autorité — la courbe y est franche et se recale d'elle-même. Au-dessus, on intègre
le courant depuis le dernier ancrage. La dérive ne peut s'accumuler que sur **une seule
traversée** de la bande haute avant remise à zéro, ce qui est la seule raison rendant le
mécanisme acceptable. ⚠️ Et il **s'invalide au-delà de 10 min de trou de mesure** : un
compteur qui intègre à travers un trou dérive *sans le dire*, ce qui est le pire défaut
possible pour ce genre de mécanisme. Vérifié sur la journée réelle du 2026-08-21 : **78 %
contre 77,9 % de référence.**

**Sixième piège — le haut de la courbe n'est pas mesurable par la tension** : entre 75 et
95 %, la table mesurée étale 20 points de pourcentage sur **40 mV** (contre 60 mV pour
l'ancienne). C'est le plateau de la chimie Li-ion, pas un défaut. Conséquence pratique :
la nouvelle table est **environ sept fois plus sensible au bruit** dans cette zone. Le
lissage de TICKET-139 en est donc le **préalable**, pas un confort — livrer la table seule
aurait aggravé le sautillement qu'on cherchait à corriger. Un espacement minimal de 5 mV
entre paliers évite de créer une falaise plus fine que le bruit résiduel.

⚠️ **Changement de sens silencieux, à ne pas oublier** : le seuil de coupure s'appelle
toujours « 5 % » mais ne désigne plus la même tension — 3,458 V à vide au lieu de 3,350 V,
soit **108 mV plus tôt** et ~14 min d'autonomie en moins. Décision de Thomas du
2026-08-21 : garder 5 %, parce que ces 14 minutes se situent là où la tension s'effondre
et où les cellules souffrent le plus. **Un seuil dont le nom ne change pas alors que sa
signification physique change est un piège classique** : le vérifier après toute
modification de la table.

**Fichiers** : `scripts/battery_tracker.py`, `scripts/battery_watchdog.py`,
`scripts/battery_common.py`, `data/tracking.db`

**Historique** : bug cycles batterie (réparé 2026-07-06) · TICKET-011 (`battery_watchdog`
est le seul des 8 services durcis dont le comportement d'arrêt n'a **jamais été prouvé**)
· TICKET-141 (enregistreur aveugle aux plateaux, 2026-08-19)

**Test de garde** : `scripts/test_batterie.py` — 44 assertions, dont 14 pour TICKET-141
(plateau, effondrement de courant, franchissement de la bande morte, **non-déclenchement
de transition**, purge et son idempotence). Les 4 assertions clés ont été **vérifiées en
échec sur le code d'avant le correctif**. Smoke test §5 : présence des trois constantes,
appel de `purge_history()`, écriture conditionnelle de l'historique.

---

### 🟡 Z9 — Ingestion RSS et intégrité du catalogue

**Le piège** : la dédup, le tri et les trailers ont été généralisés ; toute modif du
parseur peut réintroduire des doublons ou des épisodes orphelins (fichier audio sans
entrée, ou l'inverse). La synchronisation admin doit rester **résiliente par podcast** :
un flux cassé ne doit jamais faire tomber l'ingestion des autres.

**Fichiers** : `scripts/rss_ingest/`

**Historique** : TICKET-104 / TICKET-105

**Test de garde** : `scripts/rss_ingest/check_integrity.py` (existant, à intégrer au
smoke test).

---

### 🔴 Z13 — Un champ lu sous un nom qui n'existe pas, et un défaut qui vaut zéro

**Le piège** : `podcasts.json` n'emploie pas le même nom de champ selon le type
d'entrée. Les **podcasts** déclarent `language`, les **radios** déclarent `lang`. Le
suivi d'écoute lisait `langue` puis `lang`, avec `or "fr"` en bout de chaîne. Pour les
radios ça marchait ; pour les podcasts le champ était toujours absent, donc **tous les
podcasts, y compris les espagnols, ont été enregistrés en français pendant des mois**.

Deux mécanismes ont rendu ce bug invisible :

1. **Le défaut avait l'air raisonnable.** `or "fr"` ne lève rien, ne journalise rien,
   et produit une valeur plausible. Un défaut silencieux sur un champ toujours absent
   n'est pas un repli, c'est une valeur en dur.
2. **Une moitié du système marchait.** Les radios espagnoles remontaient bien, donc le
   graphique « temps par langue » affichait de l'espagnol. Il en manquait simplement
   9,6 h. Rien ne ressemble plus à un graphique juste qu'un graphique incomplet.

**Corollaire** : l'index des langues était aussi construit **une seule fois au
démarrage** du service. Un podcast ajouté ensuite restait inconnu jusqu'au prochain
redémarrage — et retombait, là encore, sur le défaut.

**Règle** : quand un défaut peut masquer une donnée manquante, il faut soit qu'il soit
impossible (lever), soit qu'il soit visible (journaliser). Et un index construit au
démarrage d'un service qui tourne des semaines doit se relire quand sa source change.

**Fichiers** : `scripts/play_tracker.py` (`lire_langue`, `index_courant`),
`data/podcasts.json`

**Historique** : TICKET-146 (2026-08-23), signalé par Thomas — « le temps d'écoute en
espagnol ne semble pas se cumuler dans le graphique ».

**Test de garde** : `scripts/test_tracking.py`. Il vérifie un **comportement** — la
langue effectivement retenue pour une entrée réalistes des deux formes — et compare en
plus le catalogue réel à la base : si un podcast déclaré espagnol n'a que des
événements français, le test échoue.

**Réparation de l'historique** : `scripts/reparer_langues_tracking.py`
(simulation par défaut, `--appliquer` pour écrire, sauvegarde automatique).

#### La même erreur, le même jour, ailleurs — le contrat producteur / consommateur

Le TICKET-138 s'est rejoué sur le même mécanisme quelques heures plus tard. On avait
corrigé `applySleepConfig()` pour qu'il lise `screen_off_delay` plutôt que `sleep_delay`.
Le code était juste. `config.json` contenait la bonne valeur. Et le symptôme persistait.

La page ne lit pas `config.json` : elle reçoit sa configuration de
`radio.php?action=parental_status`, **qui recopie une liste fixe de clés**. Personne
n'y avait ajouté `screen_off_delay`. À l'exécution la clé valait `undefined`, le `??`
faisait son office, et l'overlay repartait à 60 s pendant que la dalle attendait 600 s.

**On avait corrigé le consommateur sans vérifier que le producteur envoyait la donnée.**
Les deux fichiers, lus séparément, avaient l'air corrects.

> **Règle** : quand une valeur traverse une frontière (endpoint, fichier, service), la
> corriger d'un seul côté ne prouve rien. Vérifier que la donnée **arrive**, pas
> seulement qu'elle est bien lue à l'arrivée. Le journal d'exécution tranche en une
> ligne là où la relecture du code peut tromper pendant des jours.

**Garde** : le smoke test extrait les clés `cfg.X` réellement lues par
`applySleepConfig()` dans `index.html` et vérifie que chacune est émise par le bloc
`parental_status` de `radio.php`. Il échoue si une clé manque, et aussi si la fonction
ou le bloc devient introuvable — sans quoi il deviendrait un garde incapable d'échouer.

---

### 🟡 Z10 — Dépôt public et vie privée

**Le piège** : le dépôt est public. Un prénom réel qui part dans un commit **ne se
rattrape pas** — il reste dans l'historique. Le risque n'est pas théorique : une fuite a
dû être neutralisée en juillet 2026 (TICKET-118).

**Règle** : aucun prénom réel dans les fichiers versionnés — ni docs, ni scripts, ni JSON
de config, ni commentaires, ni messages de commit. On écrit `le petit`, `papa`, `la maman`.
Seul `private/` (exclu par `.gitignore`) accepte les vrais prénoms.

**Test de garde** : `scripts/check_privacy.sh`, intégré au smoke test (§7).
`private/forbidden_names.txt` **existe depuis le 2026-08-05** — la garde est donc active,
et non plus seulement branchée. Ne jamais y ajouter le prénom de l'auteur : il est partout
légitimement (`/home/thomas`, README, unités systemd, auteur des commits) et noierait le
test sous des milliers de faux positifs.

**La difficulté de conception, et sa solution** : un script versionné **ne peut pas
contenir le prénom qu'il cherche** — le filet deviendrait la fuite. Les motifs vivent donc
dans `private/forbidden_names.txt` (hors dépôt), une expression régulière par ligne. Le
script vérifie d'abord que ce fichier est bien ignoré par git : si `private/` cessait
d'être exclu, c'est la liste elle-même qui partirait sur GitHub.

**Écrire les motifs avec des limites de mot** (`\bprenom\b`). Sans elles, un prénom court
se retrouve à cheval sur deux mots dans les identifiants d'épisodes espagnols de
`data.json` (`...microbio` + `ma el` + `universo...`) et le test crie au loup.

Le balayage porte sur `git ls-files`, pas sur le disque : seul ce qui part réellement sur
GitHub compte.

---

### 🟢 Z11 — Domotique chambre et cohérence des deux IHM

**Le piège** : la commande de la lumière existe **en double** — côté admin
(`web/admin/domotique.php`) et côté enfant (`web/lecteur/index.html`). Corriger d'un seul
côté crée une divergence de comportement, qui est une régression UX même si rien ne plante.

**Comportement de référence** : ampoule grise = éteinte, jaune + halo = allumée ; le
curseur règle l'intensité **et** allume ; un tap sur l'ampoule fait on/off.

**Fichiers** : `web/admin/domotique.php`, `web/lecteur/index.html`

**Historique** : TICKET-112 · TICKET-113

**Test de garde** : ⚠️ **manquant**. Une comparaison de la logique entre les deux fichiers.

---

## 4. Lancer la vérification

Bloc à exécuter en SSH sur le Pi après toute livraison :

```bash
cd ~/hechicero && chmod +x scripts/smoke_test.sh && ./scripts/smoke_test.sh
```

Lecture du verdict :

| Sortie | Signification | Suite |
|--------|---------------|-------|
| 🟢 Tout est vert | Livraison saine | On peut committer |
| 🟡 Avertissements | Rien de cassé, mais des points à expliquer **un par un** | Ne pas ignorer en bloc |
| ⛔ Au moins un échec (code 1) | **La livraison n'est pas saine** | On ne commit pas, on corrige |

Si MPD ne répond pas :

```bash
sudo python3 ~/hechicero/scripts/mpd_watchdog.py --recover
```

---

### 🔴 Z12 — Déploiement de l'IHM : le code servi n'est pas toujours le code du disque

**Le piège**, et c'est le plus sournois du projet : **on peut modifier `index.html`, le vérifier
sur le disque, lancer un smoke test tout vert, et voir l'ancien code tourner à l'écran.**
Constaté le 2026-08-17 : deux allers-retours de diagnostic perdus à chercher un bug dans du
code qui n'était pas exécuté. Rien ne le signalait — le fichier était bon, PHP était bon,
Apache répondait 200.

**Deux causes cumulées** :

1. `restart-kiosk.sh` ne lance pas Chromium en `--incognito` (contrairement au `.desktop` du
   mode kiosque), donc son profil et son cache HTTP survivent aux relances.
2. Aucun en-tête anti-cache n'était envoyé sur le HTML du lecteur.

**Pourquoi aucun test ne pouvait le voir** : tous les contrôles regardaient le **fichier**,
jamais la **réponse**. C'est la leçon générale de cette zone — pour tout ce qui traverse un
serveur ou un cache, vérifier ce qui arrive, pas ce qui est stocké.

**Fichiers** : `scripts/apache-hechicero-nocache.conf`, `restart-kiosk.sh`,
`/etc/apache2/conf-enabled/`

**Historique** : TICKET-127

**Correctif** : `mod_headers` + `Cache-Control: no-store` sur `^/lecteur/?$` et
`^/lecteur/.+\.html$` via `<LocationMatch>` (indépendant du `DocumentRoot`, donc reproductible
sur une image SD fraîche). Volontairement limité au HTML : polices, images et sons restent en
cache, ils pèsent et ne changent presque jamais.

⚠️ **La conf est encadrée par `<IfModule headers_module>`** : sans ce garde-fou, un
`mod_headers` absent empêcherait Apache de démarrer et l'IHM de l'enfant serait morte. Mais
cela rend l'échec **silencieux** — d'où l'obligation d'un test qui lit la réponse réelle.

**Test de garde** : smoke test §3 — comparaison du `md5` d'`index.html` sur le disque avec
celui de la page servie (`fail` si différence), et présence de `Cache-Control: no-store` dans
les en-têtes réellement renvoyés (`warn` si absent).

**Dépannage** : si le cache reprend malgré tout,
`pkill chromium; rm -rf ~/.cache/chromium; ./restart-kiosk.sh`.

⚠️ **Le lecteur a deux comportements depuis TICKET-161** : sur la radio (`localhost`) et
à distance (`MODE_DISTANT`, dans `distant.html`). Tout ce qui ne vaut que pour la radio —
suivis à 100 ms, veille, son de démarrage, battement de cœur, écrans ouverts par les
boutons physiques — doit rester conditionné à `!MODE_DISTANT`, et inversement. Une
cadence de suivi, en particulier, se juge **sur le réseau**, pas en local : 20 requêtes/s
sans attendre la réponse sont invisibles sur la radio et paralysent un écran distant.
Le pire scénario est que la radio se croie distante : le contrôle de fraîcheur du
battement (smoke §5) l'attraperait.

---

### 🔴 Z14 — Dalle tactile : prouver la présence avant de chercher une cause

**Le piège** : un écran qui ne réagit plus au doigt ressemble **exactement** à un bug d'IHM,
de compositeur ou de navigateur. Le 2026-10-18, le tactile est tombé le matin d'une mise à
jour de 82 paquets. La corrélation était si belle qu'on a cherché une heure du côté de
Chromium 155, de PipeWire, des greffons `*-ejecter` et d'un éventuel retour arrière de
paquets — alors que le contrôleur **avait purement disparu du bus USB**, et que `lsusb`
le disait en dix secondes.

**La règle** : `libinput` est **deux étages sous labwc**. S'il n'expose pas de périphérique
tactile, aucune hypothèse logicielle au-dessus n'a de sens, et relancer Chromium ou le
compositeur ne peut rien changer. C'est la première chose à établir, avant toute autre.

**Signature du défaut mécanique**, telle qu'on l'a observée :

- énumérations en boucle — 10 en 42 s, les instances HID défilant de `.0002` à `.000F` ;
- `device not accepting address N, error -71` (EPROTO) et
  `Device not responding to setup address` ;
- après un cycle `uhubctl`, le port affiche `power` **sans** `connect` — le périphérique ne
  tire même plus sa résistance de présence, à comparer avec la ligne du DAC audio qui montre
  `power enable connect` ;
- le comportement **change quand on manipule le câble** : c'est la preuve, pas un indice.

**Le piège dans le piège** : la corrélation temporelle avec une mise à jour peut être fausse
et pourtant parfaitement sincère. Ici le compteur d'énumérations par démarrage a tranché —
12 la veille au matin **avant** toute mise à jour, 0 les deux démarrages suivants (dalle
absente), 10 le jour même. La dégradation précédait la mise à jour de deux jours ; personne
n'avait touché l'écran entre-temps, d'où l'illusion d'une rupture nette.

⚠️ **Erreur de méthode à ne pas refaire** : le premier relevé a été fait avec
`grep … | tail -20`, ce qui a **coupé le début de l'histoire** et fait conclure à une
« arrivée tardive » du périphérique qui était un artefact de la commande. Sur un journal
qu'on lit pour établir une chronologie, pas de `tail`.

**Matériel** : contrôleur `1a86:e2e3` (wch.cn `USB2IIC_CTP_CONTROL`) du JRP7003, en USB
full-speed. Il est sur la **même carte** que le récepteur HDMI de la dalle — voir Z4 et
TICKET-149.

**Historique** : TICKET-156

**Correctif** : mécanique. Réasseoir le connecteur, puis **immobiliser le câble** (décharge
de traction près du connecteur). Tant que le câble peut bouger, la panne revient.

**Test de garde** : smoke test §1 — présence du périphérique sur le bus (`fail` si absent,
avec l'ordre explicite de ne chercher aucune cause logicielle), présence du nœud d'entrée
(`fail` si le périphérique USB est là mais pas le nœud : pilote HID en échec), et comptage
des énumérations depuis le démarrage (`fail` au-delà de deux, avec les lignes `error -71`
à l'appui). Aucun effet de bord : lecture du bus et comptage dans le journal.

---

### 🟡 Z15 — Nouveautés : un index à côté du catalogue, des règles à un seul endroit

**Ce qui est en jeu** : le dossier « Nouveautés » / « Novedades » (TICKET-158) dépend de
trois sources — `data.json` (le catalogue), `data/arrivees.json` (date d'arrivée de chaque
épisode, tenue par `scripts/nouveautes.py indexer` en fin d'ingestion) et `tracking.db`
(ce qui a été écouté). Aucune ne suffit seule.

**Les pièges** :

- **Règle réécrite deux fois.** Toutes les règles (3 épisodes pour un nouveau podcast,
  arrivée en bloc au-delà de 5, fenêtre en mois calendaires, 80 % écouté, tri, plafond de 20)
  sont dans `nouveautes.py`. `radio.php` ne fait que relayer. Ne jamais en recopier une en
  PHP ou en JS : c'est la duplication IHM admin / IHM enfant de Z11, en pire.
- **Base illisible = « rien d'écouté ».** Si `www-data` ne peut pas lire `tracking.db`,
  le défaut naturel ferait réapparaître tout ce qu'il a déjà écouté, sans erreur. Le calcul
  renvoie donc `ecoutes_indisponibles: true`, et le smoke test échoue dessus. sqlite3 est
  ouvert en `mode=rw` pour ne jamais créer une base vide si le fichier manque.
- **Langue** : le champ est `langue` dans `data.json`. Voir Z13.
- **Index perdu** : s'il est supprimé, la reconstruction repart des dates de fichier
  audio. Une restauration de sauvegarde qui remet toutes les dates au même jour ferait
  passer chaque podcast pour « arrivé d'un bloc » : seuls ses 3 plus récents
  redeviendraient des nouveautés. Acceptable, mais à savoir.
- **Format de `data.json` inchangé**, volontairement (Z5, Z9). Ne pas y ajouter les dates.
- **L'enchaînement en fin d'épisode est fait par la page, pas par MPD** (une seule piste
  en file). Lancé depuis une liste (Nouveautés, TICKET-162), il doit suivre la liste
  **figée au clic** — pas la liste du moment, d'où sortent les épisodes écoutés à 80 %,
  ce qui ferait sauter un épisode sur deux. Les boutons physiques passent, eux, par
  `nav_context.json` côté serveur : les deux chemins doivent rester d'accord.

**Fichiers** : `scripts/nouveautes.py`, `scripts/rss_ingest/ingest.py` (appel en fin
d'ingestion, jamais bloquant), `web/lecteur/radio.php` (`action=nouveautes`),
`web/lecteur/index.html` (tuile, écran `nouveautes`), `web/index.php` (réglages).

**Test de garde** : smoke test §2 — `test_nouveautes.py` (52 tests de décision ; chaque
règle a été cassée volontairement pour vérifier qu'un test tombe), index lisible, et la
**réponse d'Apache** pour fr et es : `ok`, base de suivi lisible par `www-data`, aucun
podcast de la mauvaise langue, 20 épisodes au plus.

---

### 🟠 Z16 — Skins saisonniers : une animation se mesure avant de s'adopter

**Le piège** : un décor animé peut être superbe en aperçu et ruineux sur le Pi. Le skin
de Noël « lumières de fête », première version en CSS (une centaine d'éléments animés),
a fait passer Chromium de **15 % à 171 % de processeur** et le SoC de 72 à **85 °C**,
seuil de bridage du Pi 5, dans un boîtier en bois, sur batterie.

**Ce que les mesures ont appris** (`scripts/mesure_skin.sh`, une couche coupée à la fois
par `?noelfx=…`) :

- en CSS, **aucune couche n'était coupable seule** : chaque élément animé coûtait, et les
  coûts s'additionnaient (calques composités à 60 i/s). Couper un effet coûteux en
  apparence (flou, fusion, verre) ne changeait rien ;
- une fois tout passé dans **deux canvas cadencés** (sprites pré-dessinés), le coupable
  caché est apparu : le **verre dépoli** (`backdrop-filter`) est recalculé sous chaque
  carte **à chaque image de ce qui bouge derrière**. D'où le fond à 5 i/s ;
- le bruit entre deux essais voisins atteint ±15 points : comparer des écarts nets.

**Règles** :

- toute nouvelle animation de skin passe par le moteur canvas (`noelBoucle`, sprites),
  jamais par une multiplication d'éléments animés en CSS ;
- ce qui est **sous** du verre dépoli bouge lentement et à basse cadence ;
- mesurer avec `mesure_skin.sh` avant d'adopter (cible : sans écart net avec l'existant) ;
- les canvas couvrent tout l'écran, y compris le voile de veille : `pointer-events: none`
  **obligatoire**, sinon plus aucun réveil au doigt (Z4) ;
- l'**interrupteur** `skins_enabled` (admin « Veille & son » + écran technique) doit
  rester lu dans `parental_status` : le smoke test vérifie le contrat page ↔ endpoint pour
  toute clé `parentalCfg.X`.

**Réglage final (2026-12-06)** : ciel 24 i/s, fond 5 i/s, verre conservé — 53 % contre
15 % sans skin. Le skin anniversaire (TICKET-079bis) utilise le même moteur et les mêmes
deux canvas (`#noel-fond`, `#noel-ciel` : un seul skin actif à la fois).
**Historique** : TICKET-079, TICKET-079bis.

---

### 🔴 Z17 — Un long travail lancé depuis Apache vit et meurt avec Apache

**Le piège** : tout processus lancé par PHP (`shell_exec`, même via `sudo`, même avec
`&`) reste dans le **groupe de contrôle d'`apache2.service`**. Au prochain arrêt d'Apache —
une mise à jour de paquets suffit — systemd le tue (`Killing process … with signal
SIGKILL`). Il hérite aussi du `/tmp` **privé** d'Apache (PrivateTmp) : un journal écrit là
est invisible en SSH et effacé au redémarrage, et un montage fait depuis là est invisible
du reste du système.

**Ce que ça a coûté** (TICKET-160, 2026-12-12) : la sauvegarde durcie échouait depuis des
semaines sans rien inscrire ; l'admin affichait celle d'août comme si tout allait bien.

**Règles** :

- un travail de plus de quelques secondes déclenché depuis l'admin part dans une **unité
  systemd transitoire** (`systemd-run --unit=… --collect`), et PHP n'en lit que l'état
  (`systemctl is-active`) ;
- journal et avancement dans `data/`, jamais dans `/tmp` ;
- une erreur, **même imprévue**, s'inscrit dans le fichier d'état : `try/except` large et
  `finally` pour défaire ce qui a été fait (montage) ;
- pas de durée maximale fixe pour un travail dont la durée dépend des données : détecter
  le **blocage** (plus rien ne progresse), pas l'écoulement du temps ;
- tuer un pipeline, c'est tuer son **groupe de processus** (`start_new_session` +
  `killpg`), sinon `dd` et `gzip` survivent à `bash`.

**Test de garde** : `scripts/test_backup.py`, smoke test §5.

---

## 5. Dette de test — zones sans garde automatique

Par ordre d'urgence. C'est la liste de travail de ce document.

| Zone | Ce qui manque | Ticket |
|------|---------------|--------|
| Z2 services durcis | Prouver qu'un service recrée ses fichiers de travail après suppression (les directives d'unité sont désormais couvertes, §6 du smoke test) | TICKET-121 |
| ~~Z6 audio~~ | ✅ **couvert** depuis le 2026-08-05 (smoke test §8) | TICKET-124 |
| ~~Z4 écran — page vivante~~ | ✅ **couvert** depuis le 2026-08-17 : le battement de cœur détecte un kiosque qui n'exécute plus de JS (smoke test §3 et §5) | TICKET-127 |
| Z4 écran — cause du gel | Le battement **date** le gel, il ne l'**explique** pas. La cause reste à établir sur l'instantané du prochain épisode. | TICKET-127 |
| Z3 boutons | Prouver qu'un appui produit une action (pas juste « service actif »). **Partiellement couvert** depuis le 2026-08-17 : le smoke test vérifie que `signaler_activite()` est présent et que `wtype` est installé, mais pas qu'un appui déclenche bien sa commande MPD. | TICKET-132 |
| Z7 hors réseau | Lecture d'un podcast local, réseau coupé | — |
| Z15 enchaînement réel | La **règle** est testée (`test_enchainement.js`, smoke §3), pas l'enchaînement réel : une fin d'épisode jouée jusqu'au bout, puis le bouton physique dans la liste. Le smoke test ne peut pas jouer une piste sans déranger l'écoute. | TICKET-162 |
| ~~Z9 intégrité~~ | ✅ **couvert** depuis le 2026-08-17 : `check_integrity.py` intégré au smoke test §9, sous `timeout 25`. Il existait depuis longtemps mais n'était lancé qu'à la main, donc jamais. ⚠️ **Le tri par gravité est essentiel** : le script classe en `ERR` autant « un épisode du catalogue sans son fichier » (cassé → `fail`) que « des fichiers hors catalogue » (poids mort → `warn`). Sans ce tri, 9 podcasts retirés de la config faisaient passer 359 lignes en `ERR` et la suite entière au rouge, alors que tout fonctionnait. | — |
| Z11 domotique | Cohérence lumière entre `domotique.php` et `lecteur/index.html` | — |
| ~~Z14 dalle tactile~~ | ✅ **couvert** depuis le 2026-10-18 : le smoke test §1 prouve la présence du contrôleur sur le bus, l'existence du nœud d'entrée et compte les décrochages. La garde répond à la question qu'on a mis une heure à se poser. | TICKET-156 |
| ~~Z8 batterie — arrêt d'urgence~~ | ✅ **PROUVÉ EN RÉEL le 2026-08-17** : décharge complète jusqu'à **15 %**, le Pi s'est éteint. Premier exercice réussi du chemin réparé par TICKET-121 (le `shutdown` sans `sudo`). Marge relevée : ≈ 3,49 V sous −2038 mA, contre 3,15 V au seuil constructeur. | TICKET-121 |
| ~~Z8 batterie — cycles~~ | ✅ **couvert** depuis le 2026-08-17 : `scripts/test_batterie.py`, 24 assertions sur les mesures réelles (détection charge/décharge par le signe + bande morte, clôture de cycle interrompue par l'arrêt). Smoke test §5. | TICKET-133 |
| Z8 batterie — modèle d'autonomie | Les estimations reposent sur un seul cycle, lui-même faussé avant le correctif de TICKET-133. À réévaluer après plusieurs cycles complets — c'est aussi à ce moment-là que le seuil de coupure de 15 % pourra être réinterrogé. | TICKET-133 |
| Z8 batterie — coupure HAT | Le registre `0x2d` est détecté et armé avant l'arrêt, mais **rien ne prouve que la coupure soit différée** et non immédiate. `--simulate-critical` s'arrête volontairement avant l'écriture I2C. | TICKET-128 |
| ~~Z8 batterie — observabilité~~ | ✅ **couvert** depuis le 2026-08-19 : cadence plancher de 5 min, courant devenu critère d'enregistrement, purge à 30 j. `test_batterie.py` passe à 44 assertions ; les 4 clés **vérifiées en échec sur le code d'avant** (l'ancien retenait **0 point** sur un plateau de 30 min). | TICKET-141 |
| ~~Z8 batterie — table de conversion~~ | ✅ **couvert** depuis le 2026-08-21 : table mesurée sur **deux décharges profondes indépendantes** (6,4 mV de désaccord médian), compensation d'affaissement (R = 34 mΩ), lissage par médiane sur rafale. **62 assertions** ; 4 des 5 clés **vérifiées en échec sur l'ancienne table**. Smoke test §5 : couplage table/compensation, résistance non nulle, rafale active. | TICKET-137 · TICKET-139 |
| ~~Z8 batterie — haut de courbe (75-95 %)~~ | ✅ **couvert** depuis le 2026-08-21 : comptage coulométrique ancré sous 70 %, invalidé après 10 min de trou. Rejeu de la journée réelle : **78 % contre 77,9 %** de référence, là où la table seule se trompait de 9 points. 84 assertions ; 4 tests du comptage ont d'abord **échoué sur le garde-fou de trou**, ce qui a prouvé qu'il mord. | TICKET-142 |
| Z8 batterie — R mal contraint | R = 34 mΩ est le meilleur accord entre les deux cycles, mais le minimum est **plat entre 20 et 60 mΩ** : le courant de décharge varie trop peu (1540-2170 mA) pour donner du bras de levier. À réévaluer si un cycle à faible courant devient disponible. | TICKET-137 |
| Z8 batterie — arrêt de charge nocturne | Le chargeur s'est arrêté de 00:16 à 07:09 le 2026-08-19 **alimentation présente**, à 61 %. Piste du temporisateur 6 h **démentie** (charge poursuivie jusqu'à 97 % le lendemain). Cause inconnue — **était indiagnosticable avant TICKET-141**, à reprendre sur les données du prochain épisode. | TICKET-140 |

---

### ⚠️ Le piège des tests de garde eux-mêmes — trois fois dans la même journée

Le 2026-08-21, **trois** gardes du smoke test ont crié au loup sans qu'aucun code soit
cassé. Toujours le même mécanisme :

| Garde | Ce qu'il cherchait | Ce qu'il a trouvé |
|---|---|---|
| TICKET-136 | la chaîne `status.json` | le commentaire qui documentait le correctif |
| TICKET-137 | `percent_from_voltage(tension_a_vide(` | rien — le refactor du 142 avait scindé l'expression en deux lignes |
| TICKET-128 | la chaîne `arm_hat_power_cutoff` | la docstring qui expliquait le renommage |

> **Un `grep` qui cherche un nom trouve aussi les textes qui parlent de ce nom.**
> Et un garde qui vérifie une *forme de code* casse au premier remaniement légitime.

### 🔴 Le défaut inverse, et il est bien pire : un garde qui ne peut pas échouer

Les trois cas ci-dessus **criaient au loup**. Deux autres, trouvés le 2026-08-21, faisaient
l'inverse — ils annonçaient une réussite quoi qu'il arrive :

```bash
if reponse=$(timeout 10 python3 scripts/mpd_watchdog.py --probe 2>&1 | tail -1); then
    pass "MPD répond — $reponse"
```

**Le code de retour d'un pipeline est celui de sa DERNIÈRE commande.** Ici `tail`, qui
réussit toujours. Le test était donc vert depuis le 2026-08-05 — il a affiché
`✅ MPD répond — MPD INJOIGNABLE` sans que personne ne le relève, moi compris, trois fois
dans la même journée.

C'était le garde de la **fonction vitale V1** du projet. Le même défaut affectait
`--check-hat` avec `| head -1`.

> **Un test qui échoue à tort se remarque. Un test qui réussit à tort ne se remarque
> jamais.** C'est la panne silencieuse, exactement ce que ce registre existe pour éviter.

**Règle** : jamais de pipe dans une condition dont on teste le résultat. Capturer d'abord,
lire `$?`, tester ensuite.

```bash
sortie=$(commande 2>&1)
code=$?
resume=$(printf '%s' "$sortie" | tail -1)
if [ "$code" -eq 0 ]; then ...
```

### ⚠️ Et corriger cela sans réfléchir aurait cassé autre chose

Rendre la sonde MPD capable d'échouer l'a rendue **capable d'échouer à tort**. Le socket
d'écoute de MPD a un backlog de 0, et le kiosque l'interroge toutes les 100 ms
(`syncAudioMode`, `syncPlaybackState`) : une sonde isolée reçoit parfois `EAGAIN` — file
d'attente saturée — alors que **MPD fonctionne parfaitement**. Thomas l'a signalé
immédiatement : « il y a un souci dans ton test car Hechicero marche normalement ».

Le smoke test fait donc désormais **trois tentatives**, comme le chien de garde qui exige
trois échecs consécutifs avant d'agir. C'est d'ailleurs pour cette raison que le chien de
garde, lui, n'avait rien signalé : sa logique était juste depuis le début.

📌 **Réparer un garde inerte sans reproduire sa tolérance au bruit, c'est échanger une
panne silencieuse contre un test instable** — et un test instable finit par être ignoré,
ce qui ramène au point de départ.

**Trois règles, dans cet ordre de préférence :**

1. **Vérifier un comportement, pas un texte.** Le meilleur garde exécute la fonction et
   regarde ce qu'elle répond (`test_batterie.py` §16 : capteur fictif). C'est la seule
   forme qui survit à un refactor.
2. Si un `grep` est inévitable, **l'ancrer sur du code** — une définition ou un appel en
   début de ligne (`^[[:space:]]*(def )?nom\(`), jamais l'apparition d'une chaîne.
3. **Restreindre la portée** au corps de la fonction concernée (`sed -n '/^def x/,/^def /p'`)
   plutôt qu'au fichier entier.

Le coût de l'erreur n'est pas l'échec lui-même : c'est qu'**un test qui crie au loup sur sa
propre documentation fait douter de tous les autres**. On finit par lire les rouges en
diagonale — et le jour où l'un d'eux est vrai, on le rate.

---

## 6. Ajouter un test de garde

1. **Écrire le test avant le correctif** et vérifier qu'il **échoue** sur le code fautif.
   C'est la seule preuve qu'il couvre vraiment quelque chose.
2. Le ranger dans la section thématique de `scripts/smoke_test.sh`, avec un commentaire
   qui dit **quel bug il surveille** — pas ce qu'il fait, le code le dit déjà.
3. `pass` / `fail` / `warn` : `fail` uniquement si la fonction est réellement cassée. Un
   `fail` qui crie au loup fait ignorer les vrais.
4. Effet de bord : aucun. Le smoke test ne doit **jamais** éteindre l'écran ni interrompre
   une lecture en cours — il tourne pendant que l'enfant écoute.
5. Durée : le smoke test complet reste sous la minute. Au-delà, il ne sera plus lancé.
6. Mettre à jour le §3 (zone) et le §5 (dette) de ce document dans le même commit.

---

## 7. Ce que le smoke test ne saura jamais faire

À vérifier à la main, il n'y a pas de raccourci :

- **Le rendu visuel de l'IHM.** Le test 4 contourne partiellement la limite en observant
  le journal Apache, mais personne ne voit l'écran à sa place.
- **Le son réel.** Qu'un flux joue ne dit rien du niveau, de la distorsion, ni de la sortie
  active (HP ou casque).
- **Le toucher.** Aucun test ne remplace un doigt sur la dalle.
- **L'usage par l'enfant.** La vraie validation de ce projet, c'est qu'il l'allume et que
  ça marche sans que personne n'ait rien à faire.
