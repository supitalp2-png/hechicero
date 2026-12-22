# Backlog Hechicero

> `TICKET-### — [type] — Titre (date)` · `[ ]` à faire · `[x]` clos ou annulé
> ⚠️ **Pas d'état « en cours »** : quatre tickets y ont dormi, invisibles à la fois des
> ouverts et des clos. Ce qui avance se suit dans l'état des lieux, pas dans une case.
> Un ticket clos ou annulé descend **immédiatement** dans « Terminé ».

## 📌 État des lieux

*2026-09-16 — 7 ouverts, 146 clos*

### À faire

| # | Sujet | État |
|---|---|---|
| 154 | 🔴 Sortie éteinte ne se rallume plus (maj 16/09) | contourné : veille désactivée |
| 153 | Chemin bouton : rebond tué en plein milieu | correctifs posés, non testables tant que 154 dure |
| 149 | Écran noir : la dalle ne re-verrouille pas le HDMI | cause matérielle établie, signalement au bouton |
| 148 | Le Pi tient 80 °C en régime permanent dans le boîtier | **constat invalidé** par le 152, à remesurer |
| 140 | Arrêt de charge nocturne, alimentation présente | instrumenté 23/08, attend une nuit branché |
| 122 | Récupération du chien de garde MPD | logique testée, action non éprouvée |
| 058 | Série podcast « Décisions Prises » | 2 épisodes écrits |

### À observer

*Livré et testé, mais rien ne remplace l'usage.*

| # | À vérifier |
|---|---|
| 127 | Le prochain gel réel du kiosque — plus rien à coder |
| 119 | Retour auto à la radio après 10 min |
| 146 | Le graphique par langue après redressement de la base |
| 138 | Plus d'écran noir sur dalle allumée après un `wtype -k F5` |
| 141 | Cadence plancher, et purge au-delà de 30 jours |
| 151 | Le traitement du son à l'usage, et après la pose des boîtes étanches |

✅ **137 · 139 · 142 confirmés par l'usage (2026-08-23).** Deux décharges complètes
sous le nouveau code : 24 à 34 min par tranche de 10 %, pour 27-28 min attendus d'une
jauge linéaire. Le cycle du 2026-08-21 04:48, resté sur l'ancien code, montre à
l'inverse 200 min bloquées entre 90 et 99 % — le défaut d'origine, dans la même
journée. Autonomie mesurée : **4 h 15** de la pleine charge à l'arrêt.

---

# 📋 Détail des tickets ouverts

- [x] TICKET-147 — instrumentation — Le guetteur de gel comptait un saut d'horloge comme un silence (2026-08-23)
      - Les **deux seules** alertes depuis la mise en service tombaient à moins de 15 s
        d'une resynchronisation NTP :
        ```
        22/08 09:28:32  timesyncd: Initial clock synchronization
        22/08 09:28:44  GEL DÉTECTÉ — battement silencieux depuis 77 s
        23/08 11:39:23  timesyncd: Initial clock synchronization
        23/08 11:39:35  GEL DÉTECTÉ — battement silencieux depuis 516 s
        ```
      - Le Pi démarre sans réseau : son horloge repart de la dernière date connue, puis
        **bondit** quand le NTP répond. `age` comparait deux heures murales — le dernier
        battement, écrit avant le bond, et `time.time()` d'après. L'écart mesuré n'était
        pas un silence, c'était la taille du saut. La page n'avait jamais cessé de
        tourner : « battement REVENU » arrive 21 s plus tard, avec un âge de 4 à 5 s.
      - ⚠️ **Ce n'était pas cosmétique** : 2 alertes sur 2 étaient fausses. Un guetteur
        qui crie au loup rend invisible le gel qu'il est censé attraper — toute
        l'instrumentation du 127 ne valait plus rien.
      - **Correctif**, deux protections indépendantes :
        1. surveiller la dérive entre horloge murale et horloge monotone. Elle est
           constante sauf quand le système repositionne l'heure ; un écart brusque
           (> 2 s) fait jeter l'évaluation du tour. `time.monotonic()` seul ne suffisait
           pas : le battement est horodaté par le navigateur, dans un autre processus.
        2. exiger deux tours consécutifs de silence. Un vrai gel dure, un artefact non.
           Coût : 20 s de retard sur l'instantané, sans effet sur sa valeur.
      - La décision est sortie dans une classe `DetecteurGel`, testable sans Pi, sans
        Chromium et sans attendre une panne.
      - **Garde** : `scripts/test_kiosk_freeze.py`, 16 décisions. Il rejoue les deux
        fausses alertes avec leurs vrais chiffres, **et** vérifie qu'un vrai gel reste
        détecté — à force de filtrer le bruit on rend un détecteur aveugle. Éprouvé sur
        l'ancienne logique (`saut_max_s=inf, confirmations=1`) : elle produit bien les
        deux fausses alertes, la nouvelle les filtre, et les deux attrapent le vrai gel.

- [x] TICKET-138 — écran — L'overlay de veille partait à 60 s alors que la dalle s'éteignait à 600 s (2026-08-23, 2e passe)
      - **Le correctif d'août était juste, et sans effet.** `applySleepConfig()` calculait
        bien `screen_off_delay ?? sleep_delay ?? 600`, et `config.json` contenait bien
        `screen_off_delay: 600`. Et la page journalisait `delay_ms=60000`.
      - **Cause** : la page ne lit pas `config.json`. Elle reçoit sa configuration de
        `radio.php?action=parental_status`, **qui recopie une liste fixe de clés** —
        `screen_off_delay` n'en faisait pas partie. À l'exécution la clé valait
        `undefined`, le repli `sleep_delay` (60 s) s'appliquait, et swayidle continuait
        d'éteindre à 600 s. Traces DPMS à l'appui : dalle éteinte 607 s après le réveil.
      - 🎯 **La leçon** : on a corrigé le consommateur sans jamais vérifier que le
        producteur envoyait la donnée. Les deux fichiers étaient justes séparément ;
        c'est le contrat entre eux qui était rompu. Un `??` sur une clé absente ne
        proteste pas — il produit une valeur plausible et fausse. Même mécanisme
        exactement que le TICKET-146 le même jour (Z13).
      - **Correctif** : `screen_off_delay` ajouté à la charge utile de `parental_status`.
      - **Garde** : le smoke test extrait les clés `cfg.X` réellement lues par
        `applySleepConfig()` et vérifie que **chacune** est émise par l'endpoint.
        Éprouvé dans les deux sens : il échoue si on retire la clé, et il échoue aussi
        si la fonction ou le bloc devient introuvable.
      - ⚠️ **Nécessite un `wtype -k F5`** pour que le kiosque recharge la page.
      - ❌ **TROISIÈME PASSE (2026-08-26) — ce correctif était une erreur, et il en a
        causé une vraie.** Signalé par Thomas : « l'écran s'est éteint mais on n'est pas
        passé par l'écran de veille ». Trace sans appel :
        ```
        09:50:15  activate_sleep already_active=false      ← l'overlay s'affiche
        09:50:15  [sh<-swayidle] off — extinction demandée  ← la dalle s'éteint
        ```
        Les deux délais devenus égaux, l'overlay apparaissait **à la seconde** où la
        dalle s'éteignait : l'écran de veille rétro était devenu **invisible**.
      - 🎯 **Ce que j'avais mal compris.** J'attribuais les « écrans noirs sur dalle
        allumée » au désaccord 60 s / 600 s. Le TICKET-149 a établi depuis que ces écrans
        noirs venaient du **récepteur HDMI de la dalle**. J'ai donc corrigé un problème
        qui n'existait pas, en cassant une fonctionnalité voulue. L'écran de veille rétro
        n'est pas un effet de bord : c'est ce qu'on regarde avant que la dalle s'éteigne.
      - ✅ **Correctif retenu** : l'overlay repart de `sleep_delay`, **borné** pour tenir
        l'invariant qui compte — *l'overlay doit apparaître strictement avant
        l'extinction physique*, sinon il ne peut jamais être vu.
        `overlay = min(sleep_delay, max(5, screen_off_delay − 30))`. Deux réglages laissés
        libres dans l'admin se désaccorderont ; on les borne plutôt que d'espérer.
      - **Garde refait** : l'ancien cherchait l'expression dans le source — il aurait
        laissé passer **les deux** régressions, chacune étant une expression valide. Le
        nouveau lit ce que la page a *réellement calculé* (`delay_ms` dans
        `sleep_debug.log`) et le compare à `screen_off_delay`. Il échoue tant que la page
        n'a pas été rechargée, ce qui est le comportement voulu.
      - 🐛 **Trouvé au passage** : `duree_extinction()` dans `screen_dpms.sh` utilisait
        `grep` sans `-a`. Le journal contient des octets NUL, grep basculait en mode
        binaire et renvoyait « binary file matches » au lieu de la ligne. Le champ
        `extinction=` restait donc **toujours** vide — et comme le rapport du TICKET-149
        filtre justement sur lui, il n'aurait plus jamais compté un seul réveil. Un
        silence parfaitement crédible, et faux.

- [x] TICKET-151 — audio — Traitement du son des haut-parleurs (2026-08-26)
      - **Demande de Thomas** après le TICKET-150 : « le son manque de profondeur ».
        Attendu, et ce n'est pas un défaut : à plat, des membranes de 38 mm en baffle
        ouvert ne produisent rien sous ~200 Hz.
      - 🎯 **Ce qui donne de la profondeur sur de petits drivers**, dans l'ordre :
        1. **génération d'harmoniques** — on synthétise les harmoniques des fondamentales
           graves ; l'oreille reconstruit une fondamentale qui n'est jamais émise. Aucune
           excursion supplémentaire. C'est le tour de force de Bose sur ses petites
           enceintes ;
        2. **passe-haut** — retirer ce que la membrane ne sait pas produire rend au médium
           la marge que l'excursion lui volait. Contre-intuitif : un petit haut-parleur
           sonne **plus plein** quand on lui retire le grave ;
        3. **limiteur** — les crêtes ne peuvent plus écrêter, quelle que soit la source.
      - **Chaîne livrée** (`scripts/asound.conf`, périphérique `eqhp_dsp`) :
        `harmonicGen (1220)` → `butthigh_iir (1904) 140 Hz` → `fastLookaheadLimiter (1913)`.
        Paquet requis : `swh-plugins`.
      - ⚠️ **L'ORDRE EST LE MÉCANISME.** Un vrai MaxxBass sépare la bande grave, lui
        génère des harmoniques, puis remélange — `asound.conf` ne sait pas dériver en
        parallèle. On obtient l'équivalent en série : générer les harmoniques **avant** de
        couper, si bien qu'il ne reste que les harmoniques quand la fondamentale
        disparaît. Inverser les deux étages supprime tout l'effet.
      - 🔴 **DÉCOUVERTE STRUCTURANTE — `alsaequal` et LADSPA ne se combinent pas.**
        Quatre variantes essayées, toutes en échec sur
        `snd1_pcm_hw_param_get_min: Assertion !snd_interval_empty(i) failed` : LADSPA
        au-dessus de l'égaliseur, égaliseur au-dessus de LADSPA, un seul greffon mono,
        la chaîne complète. LADSPA branché **directement sur le matériel** fonctionne.
        `alsaequal` négocie mal les formats : il faut choisir l'un ou l'autre.
        📌 Conséquence assumée : sur la voie traitée, les réglages d'égaliseur de l'admin
        ne s'appliquent pas. C'est écrit dans l'interface — sans quoi on tournerait les
        curseurs sans rien entendre changer.
      - **Interrupteur** dans Admin → Égaliseur audio. Il bascule entre la sortie MPD 0
        (directe) et 2 (traitée), sans redémarrer MPD ni couper la lecture. Basculer
        pendant une écoute au casque mémorise le choix sans rien changer, et le dit.
      - 🛡️ **Filet de sécurité structurel** : la sortie 0 reste toujours déclarée. Si la
        chaîne DSP défaille ou qu'un greffon disparaît, décocher la case suffit. Aucune
        procédure à retenir.
      - 🐛 **Piège trouvé au premier démarrage** : MPD **active par défaut** toute sortie
        qu'il découvre — les sorties 0 et 2 se sont retrouvées actives ensemble sur le
        même matériel. Ça se reproduira à chaque perte de son fichier d'état
        (réinstallation, restauration d'image). Garde ajoutée au smoke test §8 : elle
        échoue si deux sorties haut-parleurs sont actives, si aucune ne l'est, ou si
        l'état réel contredit `dsp_hp_enabled`.
      - ⚠️ **Mes deux tests étaient biaisés, et Thomas l'a relevé les deux fois** :
        `aplay` joue à pleine échelle sans passer par le volume de MPD, alors que la
        radio est plafonnée à 66 %. « Ça sature » ne voulait donc rien dire. Un test doit
        reproduire les conditions du symptôme, pas des conditions commodes.
      - **Réglage final** : harmoniques 0,24 / 0,18 (montées après « meilleur mais manque
        de basses »), coupure 140 Hz, limiteur à −1,5 dB avec −6 dB de gain d'entrée pour
        égaliser les niveaux entre les deux voies — sans quoi la voie la plus forte paraît
        toujours meilleure.
      - **Verdict de Thomas** : « le son est bien meilleur, c'est plus rond, plus agréable ».
      - 🔭 **Suite, si besoin après la boîte étanche** : renfort réel vers 200–250 Hz avec
        `mbeq (1197)`, dont les bandes utiles sont `156Hz`, `220Hz`, `311Hz` (ports
        relevés le 2026-08-26). À placer **après** le passe-haut et **avant** le limiteur.
        Mais aucun traitement ne fabriquera ce qu'une membrane en baffle ouvert ne peut
        pas produire — le vrai palier reste mécanique.

- [x] TICKET-150 — audio — Craquements à fort volume : l'égaliseur volait la marge (2026-08-26)
      - **Signalé par Thomas** : « quand le son est un peu élevé, il y a des craquements,
        le son devient de très mauvaise qualité et ça craque dans les HP ». Présent
        « depuis le début ».
      - 🎯 **Cause** : le profil haut-parleurs montait `+4 +4 +3 +1 0 0 0 +2 +2 0` dB.
        Aucune bande négative — **un égaliseur qui ne fait qu'amplifier ne peut
        fonctionner qu'en volant de la marge**. +4 dB, c'est une amplitude ×1,6 : sur les
        passages qui ont du grave, la crête sort du plafond et se fait raboter. Et à
        volume maximum il ne reste aucune marge par définition, donc toute bande positive
        écrête **à coup sûr**.
      - Ça explique aussi le caractère intermittent : le boost ne coûte ses 4 dB que
        quand le programme a de l'énergie à 31-125 Hz. Une voix seule passe, une musique
        avec des basses non.
      - ✅ **Preuve par l'expérience** : profil remis à plat, musique avec basses à fond
        — plus un seul craquement. **Ni l'ampli ni les drivers n'étaient en cause.**
      - ❌ **Deux hypothèses à moi, écartées** :
        - *Butée d'excursion des membranes de 38 mm.* `test_limite_hp.py` a relevé le
          même seuil (~75 %) de 60 Hz à 1 kHz : un seuil indépendant de la fréquence
          désigne l'écrêtage électrique, pas la mécanique.
        - *Drivers de qualité insuffisante.* Thomas a corrigé : ils viennent d'une
          enceinte Bose. Ils encaissent bien — chez Bose derrière un DSP qui coupe le
          grave et limite les crêtes, protection qui leur manque ici. Leur qualité
          n'était pas le sujet.
      - 🐛 **Trois défauts de mon propre test, trouvés au premier usage** :
        - les frappes faites **pendant** la lecture étaient mises en tampon par le
          terminal et lues au palier suivant : seuils décalés d'un cran, en silence.
          `termios.tcflush` avant chaque question ;
        - la colonne « courant » mesurait la **batterie**, pas l'ampli. Sur secteur elle
          ne montrait que le va-et-vient du chargeur (3 mA à 66 %, 1213 mA à 75 %). Elle
          n'est plus affichée quand l'appareil n'est pas en décharge ;
        - le verdict prenait `max(graves)` en l'appelant « seuil le plus bas », ce qui
          inversait le signe de l'écart.
      - ⚠️ **Et surtout — j'ai testé la mauvaise chaîne.** Le test a tourné égaliseur à
        plat, alors que Thomas entendait le défaut avec le boost actif. Il concluait donc
        « propre à 66 % » sur une configuration qui n'était pas celle du symptôme.
        C'est Thomas qui l'a relevé : « et si tu prenais en compte qu'il y avait un
        égaliseur quand j'ai entendu les derniers craquements ».
      - 📌 **Règle retenue** : pour entendre une bande davantage, **baisser les autres**.
        Même relief, même timbre, plafond intact. La courbe d'origine sans un décibel
        ajouté : `[0, 0, -1, -3, -4, -4, -4, -2, -2, -4]`.
      - **Garde** : le smoke test §8 signale toute bande positive dans un profil, en
        nommant le profil et le dépassement. Il alerte aujourd'hui sur le profil casque,
        resté à +4 dB.
      - 🔭 Le chantier « traitement type Bose » (passe-haut + limiteur) reste possible
        mais n'a plus rien d'urgent : la cause est traitée. Un limiteur resterait utile
        parce qu'un programme réel a 10 à 15 dB de facteur de crête là où une sinusoïde
        en a 3 — un test à la sinusoïde surestime donc toujours le plafond utilisable.

- [ ] TICKET-162 — IHM — La lecture depuis Nouveautés n'enchaîne pas dans la liste (2026-12-22)
      - **Besoin** (Thomas) : lancé depuis Nouveautés/Novedades, un épisode doit être suivi
        du suivant **de la liste**, pas de celui du podcast.
      - **Cause** : l'enchaînement en fin d'épisode est fait par la page (`refreshStatus`)
        et prend toujours le suivant dans le podcast. Constat au passage : c'est **aussi
        le cas des Favoris** — suivant/précédent suivent leur liste, la fin d'épisode non.
      - **Décisions** (validées) : liste **figée au clic** (une sortie à 80 % ne fait rien
        sauter) ; **arrêt en fin de liste** ; retour → écran Nouveautés ; une liste par
        langue ; « précédent » retrouve l'épisode d'avant même sorti de la liste.
      - **Réalisation** : même mécanisme que les favoris — `nav_context.json` accepte le
        mode `nouveautes` (`radio.php`, `NAV_MODES_LISTE`), donc les **boutons physiques**
        suivant/précédent naviguent dans la même liste. Règle de fin d'épisode isolée dans
        `suiteEnFinEpisode()` ; `LISTES_QUI_ENCHAINENT = ['nouveautes']`.
      - ❓ **Favoris** : laissés au comportement d'origine en fin d'épisode, en attente de
        décision. Ajouter `'favoris'` à `LISTES_QUI_ENCHAINENT` suffit (le test s'adapte).
      - **Garde** : `scripts/test_enchainement.js` (10 cas, exécute la fonction extraite de
        la page ; l'ancien comportement en fait tomber 4), lancé par le smoke §3 si `node`
        est installé. L'enchaînement réel reste manuel (dette de test, Z15).
      - ⏳ À valider sur la radio : 2 fins d'épisode depuis Nouveautés (suivant de la
        liste, puis arrêt après le dernier), boutons physiques, retour ; une fin d'épisode
        depuis un podcast (inchangée).

- [x] TICKET-161 — IHM — Écran distant presque inutilisable, et mode distant (2026-12-12)
      - **Besoin** (Thomas) : utiliser l'IHM depuis un PC ou un téléphone, en réseau
        local ou par le VPN Free (jamais depuis Internet), pour la **montrer** et pour
        **tester et piloter** la radio sans VNC. **Sans aucune régression sur la radio.**
      - **Mesure** : la radio fait ~23 requêtes/s (`::1`, 1 372/min) ; le PC n'en faisait
        aboutir que 9/s (532/min) ; le Pi répond en 1 à 4 ms. Cause : deux suivis à
        100 ms (`syncAudioMode`, `syncPlaybackState`) partent sans attendre la réponse
        précédente ; à distance l'aller-retour (~0,6 s) remplit la file du navigateur
        (6 connexions par serveur) et chaque appui attend derrière. En plus : 1,3 Mo de
        catalogue rechargé sans cache à chaque entrée dans les podcasts.
      - **Mode distant** (validé par Thomas sur maquette), actif seulement hors de la
        radio (`location.hostname` ≠ localhost ; `?distant=1/0` force) :
        - la page bascule dans `web/lecteur/distant.html` : barre d'outils + cadre
          (iframe) qui contient le lecteur — vw/vh, position:fixed et canvas des skins
          s'y calculent sur le cadre, sans toucher au code de rendu ;
        - affichage **Remplir** (tester la navigation) ou **Proportions Hechicero**
          (1024 × 600 mis à l'échelle, pour l'esthétique), retenu par appareil ;
          changer d'affichage recharge le lecteur (retour à l'accueil) ;
        - boutons **Antenne** (écran Chambre), **Favoris**, **Technique** dans la barre ;
          les écrans ouverts par les boutons physiques ne sont pas suivis ;
        - suivi séquentiel à 1 s (favoris toutes les 3 s), catalogue en cache
          (rafraîchi par `pollCatalogVersion`), **skins affichés**, ni veille, ni son de
          démarrage, **ni battement de cœur** (la surveillance des gels ne doit voir
          que la radio), badge « DISTANT » ;
        - statistiques d'écoute et contrôle parental **inchangés** (décision de Thomas) :
          une écoute lancée à distance compte, une plage bloquée bloque aussi à distance.
      - Retours de Thomas (2026-12-12, en test) :
        - boutons « Lecteur » de l'admin → directement `distant.html` ; ouverte sur la
          radio (`localhost`), `distant.html` renvoie au lecteur normal ;
        - menu **Skin** dans la barre : par défaut rien n'est forcé et le libellé dit le
          skin de la radio (`skinDeLaRadio()`) ; Aucun / Noël / Anniversaire recharge le
          cadre avec `?noel`/`?anniv` — cet écran seulement ;
        - **mini-lecteur absent** quand la page est ouverte pendant une lecture : le
          lecteur n'apprenait l'épisode en cours que par `refreshStatus()`, lancé par sa
          propre lecture. Le suivi distant appelle `syncNowPlaying()` +
          `updateMiniPlayer()` toutes les 3 s, et met à jour progression et volume
          (`suiviLectureDistant`, sans l'enchaînement d'épisode, qui reste à la radio) ;
        - **téléphone** : la barre passe sur deux lignes sous 760 px.
      - ⚠️ Dans l'écran technique ouvert à distance, « Quitter le kiosque » ferme le
        Chromium **de la radio**.
      - **Garde** : le risque est que la radio se croie distante ; elle cesserait alors
        de battre, et le contrôle de fraîcheur du battement (smoke §5) échouerait. Smoke
        §3 vérifie que `distant.html` est servi.
      - ✅ Validé par Thomas le 2026-12-12 : PC et téléphone, mini-lecteur, menu Skin ;
        radio inchangée.

- [ ] TICKET-160 — sauvegarde — Le ghost échouait sans le dire (2026-12-12)
      - **Symptôme** : impossible de faire une sauvegarde durcie depuis l'admin. Dernière
        réussie le 2026-08-17, **aucune erreur inscrite** depuis.
      - **Preuves** : sur le NAS, `hechicero_durcie_STAGING.img.gz.part` de 49,8 Go
        arrêté à 08:00 ; au journal, `07:54 packagekit`, `07:58 Stopping apache2`,
        `Killing process 111466 (gzip) with signal SIGKILL`. **Une mise à jour de paquets a
        redémarré Apache, et systemd a tué la copie, qui faisait partie d'Apache.** Le
        redémarrage du Pi par Thomas à 08:01 n'y était pour rien.
      - **Trois pièges cumulés** : (1) le ghost, lancé par sudo depuis PHP, appartenait au
        groupe de contrôle d'`apache2.service` ; (2) son journal était dans le `/tmp`
        **privé** d'Apache (PrivateTmp) — invisible en SSH, effacé au redémarrage ; (3) une
        limite fixe de 2 h levait une exception **non rattrapée** : rien dans l'état, NAS
        laissé monté. Et la carte a grossi : 35 Go en 1 h 41 en août, plus de 50 Go
        aujourd'hui (espace libre non compressible).
      - **Correctif** : `validate` relance le travail dans l'unité systemd transitoire
        `hechicero-ghost` et rend la main ; journal et avancement dans `data/` ;
        détection de **blocage** (rien d'écrit 10 min) au lieu d'une durée fixe ; toute
        erreur, même imprévue, inscrite dans l'état ; NAS toujours démonté ; dd et gzip
        tués ensemble. Admin : état « en cours » lu dans systemd, Go écrits affichés.
      - **Garde** : `scripts/test_backup.py` (12 tests de décision en mémoire — copie
        normale, bloquée, NAS absent, erreur imprévue), appelé par le smoke test §5, qui
        avertit aussi si la dernière durcie est en échec. Le test échoue sur l'ancien script.
      - ⏳ À valider : une vraie sauvegarde complète depuis l'admin. Supprimer le `.part`
        de 49,8 Go resté sur le NAS.
      - 🔭 Piste non retenue pour l'instant : réduire l'image (TRIM avant la copie, ou un
        outil qui ne copie que l'espace occupé). À reconsidérer si la durée devient gênante.

- [ ] TICKET-159 — écran — Une extinction échouée était comptée comme une extinction (2026-12-06)
      - **Symptôme** : smoke test en échec, « écran allumé mais 'on' n'a laissé aucune
        trace de no-op ». Le script avait répondu « rétroéclairage rétabli (wlopm) » à un
        `on` sur un écran déjà allumé.
      - **Cause** : `derniere_bascule()` retenait la dernière ligne `off` du journal, soit
        « off — extinction demandée », écrite **avant** la tentative. À 09:12, wlopm a
        refusé l'extinction (« Setting power mode … failed »), l'écran est resté allumé,
        mais le journal disait « off ». Le `on` suivant agissait au lieu de ne rien faire ;
        si wlopm avait aussi refusé le rallumage, il aurait **rebondi** — clignotement à
        l'appui du bouton antenne, la régression du TICKET-115bis par un autre chemin.
      - **Correctif** : seule « off — rétroéclairage coupé » compte comme éteint ; toute
        ligne `on` compte comme allumé. Vérifié sur le vrai journal (→ `on`) et sur trois
        journaux fabriqués ; l'ancienne fonction rend `off` sur le cas de l'échec.
      - **Garde** : smoke test §1, test de décision sur la fonction extraite du script.
      - ⏳ **Reste ouvert** : wlopm refuse par intermittence (08:45 au rallumage, rattrapé
        par le rebond ; 09:12 à l'extinction, écran resté allumé). L'extinction de nuit
        n'est donc pas garantie. Cause inconnue — à instrumenter avant toute hypothèse.

- [ ] TICKET-158 — IHM — Dossier « Nouveautés » / « Novedades » (demande du petit, 2026-12-06)
      - **Besoin affiné et validé par Thomas le 2026-12-06** (inspiré du « derniers
        ajouts » de Merlin). **Développé le 2026-12-06**, pas encore vu sur la dalle.
      - **Livré** : `scripts/nouveautes.py` (index + liste, toutes les règles),
        `scripts/test_nouveautes.py` (52 tests de décision), appel en fin d'ingestion,
        `radio.php?action=nouveautes&langue=fr|es`, tuile + écran `nouveautes` dans
        `index.html` (« ‹ » du lecteur ramène aux Nouveautés quand on en vient), réglages
        `nouveautes_mois` (1/2/3) et `nouveautes_ordre` (`recent`/`ancien`) dans l'admin,
        vue **Podcasts**, entre « Ajouter » et la liste (déplacé là à la demande de
        Thomas, bouton Enregistrer propre au bloc, visible hors mode expert). Zone Z15.
      - **Mise en forme de la vue Podcasts corrigée au passage** : en mode expert, les
        URL de flux (une ligne sans coupure) élargissaient la colonne FR au-delà de la
        page — colonnes FR/ES inégales, liste plus large que « Ajouter », défilement
        horizontal. Grilles passées de `1fr` à `minmax(0,1fr)` : l'URL est tronquée.
      - **Ordre** (ajout de Thomas) : choix admin du plus récent au plus ancien ou
        l'inverse, pour la liste Nouveautés seulement. Le plafond de 20 s'applique dans
        l'ordre choisi : en mode « ancien », ce sont les 20 plus anciens du tampon.
      - ⏳ À faire sur le Pi : `python3 scripts/nouveautes.py indexer` (construction
        initiale depuis les dates de fichier), puis rétro-analyse RSS des Odyssées.
      - 🔄 **Règle corrigée sur données réelles** : la règle « publié > 92 j avant
        l'arrivée = archive » (ajoutée par moi, pas validée par Thomas) aurait caché les
        10 « Enquêtes au pays de l'étrange » arrivées dans *Les Odyssées* le 30 octobre,
        publiées en 2019-2022 mais jamais écoutées. Remplacée par la **règle du bloc** :
        plus de 5 épisodes d'un même podcast arrivés d'un coup → seulement les 3 plus
        récents (garde-fou contre un renommage d'identifiants ou un retéléchargement
        massif, comme les 91 fichiers réécrits le 17 juillet).
      - 🔎 **Rétro-analyse RSS des Odyssées (2026-12-06)** :
        - Le flux officiel *Les Odyssées* n'a **rien publié depuis le 24 juillet 2026**
          (Camille du Gast). Le flux déclare un `itunes:new-feed-url` ; l'ancienne et la
          nouvelle adresse renvoient aujourd'hui le même contenu. Les 7 autres séries
          Odyssées sont des mini-séries closes (2022-2024, Versailles en février 2026).
        - Ce qui est réellement **arrivé récemment sur Hechicero** : les 10 « Enquêtes au
          pays de l'étrange » (30 octobre) et un épisode du Louvre (même jour).
        - Simulation sur les vraies données : fenêtre 1 mois → rien ; 2 ou 3 mois → 3
          « Enquêtes » (règle du bloc). Pour remettre les épisodes de juillet en avant :
          `nouveautes.py marquer --podcast lesodyssees --publie-depuis 2026-07-01`
          → Camille du Gast, Alice, L'Île au trésor, Les Quatre Filles du docteur March,
          Wendy & Peter Pan.
        - 📌 Proposition non appliquée : passer l'URL du flux à la nouvelle adresse
          déclarée, avant que l'ancienne ne disparaisse.
      - **Unité = l'épisode**, pas le podcast. Ce qui arrive seul chaque semaine, ce sont
        les épisodes des séries qu'il suit ; et « disparaît quand il est lu » n'a de sens
        qu'à l'épisode. Un **nouveau podcast** entre par ses **3 épisodes les plus
        récents** (par date de publication), pas par ses épisodes d'archive.
      - **Date qui compte = l'arrivée sur Hechicero** (c'est nouveau *pour lui*). Rétro-
        remplie au premier lancement depuis la date du fichier audio sur le disque, avec
        la même règle des 3 épisodes pour un podcast arrivé d'un bloc dans la fenêtre.
      - **Fenêtre** : réglable dans l'admin, 1 / 2 / 3 mois, 1 mois par défaut.
      - **Sortie de la liste** : épisode écouté à **≥ 80 %** de sa durée (somme des
        `listened_s` de `tracking.db`, ou `completed`). Un appui par erreur ne le retire
        pas ; un épisode commencé reste.
      - **Affichage** : 20 épisodes au maximum, **le plus récent en premier**. C'est une
        limite d'affichage, pas de stock : le tampon garde tout ce qui est nouveau et non
        écouté dans la fenêtre, et les suivants remontent à mesure qu'il écoute.
      - **Tuile** : à côté de Webradio, dans la grille FR (« Nouveautés ») et ES
        (« Novedades »), chaque langue ne listant que ses podcasts (champ `langue` — voir
        Z13). Toujours au même endroit ; pastille = nombre total d'épisodes du tampon ;
        tampon vide → « Rien de nouveau pour l'instant » / « Nada nuevo por ahora ».
      - **Écran** : celui des favoris (TICKET-046) — jaquette, titre de l'épisode, un
        appui lance la lecture.
      - **Données — premier chantier** : le catalogue ne porte aucune date aujourd'hui.
        L'ingestion connaît `published` (`rss_ingest/parser.py`) sans l'écrire.
        Proposition : un index séparé `data/arrivees.json` (épisode → date d'arrivée,
        date de publication), écrit **atomiquement**, plutôt que de modifier le format de
        `data.json` — moins de risque sur Z5 et Z9.
      - **Calcul local**, sans réseau (invariant). Rafraîchi au retour à l'accueil, sans
        boucle qui réarme la veille (Z4).
      - **Gardes à écrire** : tests de décision sans Pi (règle des 3 épisodes, seuil 80 %,
        fenêtre, tri, plafond 20 / tampon complet), et au smoke test : index présent et
        valide, endpoint qui ne renvoie que la langue demandée et aucun épisode écouté.
      - 🔭 Phase 2, hors périmètre : pastille « nouveau » sur la jaquette du podcast dans
        la grille habituelle.

- [ ] TICKET-157 — IHM — Le mode anniversaire ne s'est pas affiché le 20 novembre (2026-11-20)
      - **Cause** : `ANNIV_ACTIVE` et `NOEL_ACTIVE` ne sont évalués qu'**au chargement de
        la page**. Le kiosque tourne des jours sans recharger (TICKET-114 rafraîchit le
        catalogue en place) : chargé avant minuit, il n'a jamais vu le 20. La date elle-même
        était juste (`getMonth() === 10`). Même défaut latent pour Noël au 1er décembre, et
        pour le retrait des deux modes le lendemain.
      - Jamais vu avant parce que les deux modes n'avaient été testés que par l'override
        `?anniv=1` / `?noel=1`, qui recharge la page par construction.
      - **Correctif** : vérification de la date chaque minute, rechargement **uniquement si
        l'état saisonnier change** — quatre rechargements par an. La boucle ne signale
        aucune activité (zone Z4 : ne réarme pas la veille).
      - ⏳ À valider : la bascule réelle à minuit le 21 novembre (retrait), puis le
        1er décembre (Noël).
      - **Banderole** (même jour) : Thomas ne la voyait pas passer. Par construction elle
        était sous `#sleep-overlay` (invisible en veille, donc la plupart du temps) et ne
        passait que toutes les 60-90 s ; le tirage FR/ES était au hasard alors que le
        commentaire promettait une alternance. Désormais : visible aussi en veille, premier
        passage à 5 s, puis toutes les 15-20 s (de départ à départ, demande de Thomas),
        alternance stricte FR/ES.
      - **Traîneau de Noël** (même jour) : mêmes réglages (visible en veille, 5 s puis
        15-20 s), et trajectoire courbe au lieu de la ligne droite : `offset-path` calculé
        en JS à chaque vol, vague montante et looping en alternance, `offset-rotate:auto`
        pour qu'il suive la tangente, poussière d'étoiles semée à l'arrière.
        ⏳ Jamais vu sur la dalle : à valider avec `?noel=1`.
      - **Skin Noël refait « lumières de fête »** (2026-12-06, validé sur maquette par
        Thomas, qui trouvait les ajouts trop enfantins) : fond sombre éclairé rouge/vert,
        lumières floues (bokeh) sous `#app`, cartes en verre dépoli (`backdrop-filter`),
        titre en lettres de glace, gros flocons cristallins sur trois plans (très gros et
        flous devant, nets au milieu, moyens au fond) + neige fine, éclats sur le bord des
        cartes, traîneau redessiné en silhouette d'or (nez rouge du renne de tête seule
        couleur). Bourrelets de neige et confettis posés sur les cartes retirés. Bokeh
        retiré du rendu sous le voile de veille. Densités regroupées dans `NOEL_DENSITE`.
        ⏳ **Coût sur le Pi à mesurer** (comparaison `?noel=0` / `?noel=1`) avant de clore.
      - 🔥 **Mesuré, et inacceptable en CSS** (`scripts/mesure_skin.sh`, 2026-12-06) :
        | essai | CPU Chromium | SoC |
        |---|---|---|
        | sans skin | 15 % | 73,6 °C |
        | skin complet | 171 % | 84,0 °C |
        | sans verre dépoli | 186 % | 85,1 °C |
        | sans lumières | 150 % | 84,5 °C |
        | sans fusion (blend) | 165 % | 84,5 °C |
        | sans filtres | 183 % | 83,4 °C |
        | sans gros flocons | 144 % | 85,6 °C |
        | sans traîneau | 145 % | 84,5 °C |
        Aucune couche coupable seule ; verre, fusion et filtres ne coûtent rien. Chaque
        couche **animée** coûte 20-30 %, de façon additive : une centaine de calques
        composités à 60 images/s. → **Moteur réécrit en canvas** : deux canvas (lumières
        sous l'interface à 15 i/s, ciel au-dessus à 30 i/s), sprites pré-dessinés une
        fois (flous et halos compris), traîneau = le `<svg>` converti en image et posé le
        long d'une trajectoire échantillonnée. Rendu identique vérifié en aperçu.
      - 📉 **2e mesure (canvas, fond à 15 i/s)** : sans skin 15 % · complet 84 % · ciel à
        20 i/s 55 % · sans verre 40 % · sans lumières 79 % · sans flocons 73 % · sans
        traîneau 85 %. Le CSS divisé par deux, et un nouveau coupable que la 1re série
        masquait : le **verre dépoli** (44 points). Le flou sous chaque carte est
        recalculé à chaque image du fond. Les lumières dérivent de quelques pixels par
        seconde : **fond passé à 5 i/s**, pas inférieur au pixel.
      - ✅ **3e mesure, retenue par Thomas** (fin des optimisations) : sans skin 15 % ·
        ciel 30 + fond 5 : 82 % · **ciel 24 + fond 5 : 53 %** · ciel 20 + fond 5 : 67 % ·
        sans verre : 45 % · fond 15 : 94 %. **Réglage final : ciel 24 i/s, fond 5 i/s,
        verre conservé.** Bruit d'environ ±15 points entre essais voisins (20 > 24 !) :
        `scripts/mesure_skin.sh` sert à comparer des écarts nets, pas à l'unité près.
        L'économie réelle, c'est l'interrupteur des skins.
      - Demandes de Thomas du même jour : guirlande retirée, gros flocons divisés par
        deux et répartis en couloirs (ils se regroupaient au milieu).
      - **Guirlande refaite** (2026-12-06) : le petit y tenait, papa la trouvait moche
        (câble tendu, pastilles plates qui clignotaient). Nouvelle version dans le canvas
        du ciel : trois festons en chaînette accrochés par de petits nœuds d'or, fil
        sombre presque invisible, ampoules de verre à l'ancienne (culot bronze, reflet,
        halo coloré) qui « respirent » chacune à leur rythme et scintillent de temps en
        temps — jamais d'extinction franche. Coût : une vingtaine d'images posées par
        image du ciel. Creux limité à 15 px pour ne pas masquer le titre des écrans.
        Visible aussi sur le voile de veille. Coupable par `?noelfx=guirlande`.
      - **Skin anniversaire « soirée dorée »** (TICKET-079bis, 2026-12-06, maquette
        validée par Thomas : « il est parfait ») : nuit violine éclairée de rose et d'or,
        lumières floues aux couleurs de la fête (même canvas de fond, `ANNIV_PALETTE`),
        cartes en verre dépoli, titre en lettres d'or, confettis métallisés sur trois
        plans qui brillent quand ils font face, écriture au fil d'or (« Joyeux
        anniversaire ! » / « ¡Feliz cumpleaños! » en Great Vibes, tracée par une
        étincelle, toutes les 15-20 s, la 1re à 5 s ; repli au bout de 10 s si la police
        ne se charge pas). **Pas de guirlande : réservée à Noël** (Thomas). Chapeaux de
        fête gardés. Remplace les confettis DOM, la banderole et les fanions — supprimés,
        avec l'ancienne guirlande de Noël et la géométrie en chaînette devenues mortes.
        ⏳ Coût à mesurer (`mesure_skin.sh`, essai « anniversaire »).
      - **Interrupteur des skins** (2026-12-06, « je veux pouvoir couper même en
        mobilité ») : clé `skins_enabled` de `config.json` (absente = activés), réglable
        dans l'admin (« Veille & son ») et dans l'écran technique caché (casque +
        antenne 3 s), écriture atomique. Le kiosque la lit dans `parental_status`
        (sondé toutes les 30 s) : aucun skin ne démarre avant de la connaître
        (`demarrerSkins()`), et une bascule recharge la page. `?noel=1` / `?anniv=1`
        passent outre, pour les essais. Le contrôle du contrat page ↔ endpoint du smoke
        test couvre désormais toute clé `parentalCfg.X`, dont celle-ci.
      - **Skins sur les nouveaux écrans** (2026-12-06) : l'écran Nouveautés n'avait pas de
        bonnets — chaque écran ajoutait son chapeau à la main. Factorisé dans
        `skinHatMarkup()` ; bonnets aussi sur les tuiles Webradio et Nouveautés. Ajout :
        neige posée sur le haut de chaque carte en décembre, pluie de confettis le
        20 novembre (pseudo-éléments CSS, ni JS ni animation, classe `skin-noel` /
        `skin-anniv` sur `<body>`). Écran Favoris volontairement laissé sans chapeau : le
        cœur occupe déjà le même coin de chaque jaquette.

- [ ] TICKET-156 — dalle — Le tactile décroche : contact mécanique du câble USB (2026-10-18)
      - **Symptôme** : plus aucune réaction au doigt. Apparu le matin d'une mise à jour de
        82 paquets, d'où une corrélation très convaincante — et fausse.
      - 🎯 **Cause établie** : le contrôleur tactile (`1a86:e2e3`, wch.cn
        `USB2IIC_CTP_CONTROL`) **disparaît du bus USB**. Il n'a jamais été question de
        logiciel.
        - 10 énumérations en 42 s, instances HID de `.0002` à `.000F` ;
        - `device not accepting address 15, error -71` (EPROTO),
          `Device not responding to setup address` ;
        - après un cycle `uhubctl`, le port affiche `power` **sans** `connect`, là où le
          port du DAC audio affiche `power enable connect` : plus de résistance de présence ;
        - **le comportement change quand on manipule le câble.** C'est la preuve.
      - 📊 **Ce qui a réfuté la piste de la mise à jour** — énumérations par démarrage :
        | démarrage | quand | énumérations | déconnexions |
        |---|---|---|---|
        | −3 | 17 oct 11:28 | 12 | 2 |
        | −2 | 17 oct 16:07 | 0 | 0 |
        | −1 | 18 oct 09:19 | 0 | 0 |
        | actuel | 18 oct 09:22 | 10 | 10 |
        La dégradation précède la mise à jour de deux jours. Personne n'avait touché
        l'écran entre-temps : d'où l'illusion d'une rupture nette.
      - ❌ **Hypothèses démenties, dans l'ordre où elles sont tombées** :
        - *mise à jour en cause* → les compteurs ci-dessus ;
        - *Chromium remplacé à chaud* → `libinput` ne voyait aucun périphérique tactile,
          deux étages sous le navigateur ;
        - *rail 5 V marginal du Pi* → `throttled=0x0` et `EXT5V_V = 5,226 V`, rail propre ;
        - *plafond de courant USB 600 mA* → un plafond ne fait pas disparaître le drapeau
          de présence du port. La directive manquait réellement (`usb_max_current_enable=1`
          ajoutée à `config.txt`), mais ce n'est pas le correctif de cette panne.
      - ⚠️ **Erreur de méthode** : premier relevé fait avec `grep … | tail -20`, qui a
        coupé le début de la chronologie et fait conclure à une « arrivée tardive » du
        périphérique — artefact de la commande. Pas de `tail` sur un journal qu'on lit
        pour établir une chronologie.
      - **Correctif** : mécanique. Réasseoir le connecteur, puis **immobiliser le câble**
        (décharge de traction près du connecteur, ou point de colle si le connecteur a du
        jeu sur la carte). Tant que le câble bouge, la panne revient.
      - 🔭 Le contrôleur tactile est sur la **même carte** que le récepteur HDMI de la
        dalle. À garder en tête pour TICKET-149, sans en faire une conclusion.
      - ✅ **Garde ajoutée** : smoke test §1, zone Z14 du registre — présence sur le bus,
        existence du nœud d'entrée, comptage des décrochages depuis le démarrage.

- [x] TICKET-155 — écran — Le splash de démarrage a disparu après la mise à jour (2026-09-16)
      - La mise à jour de `rpd-plym-splash` (0.47 → 0.48) a remis le thème plymouth par
        défaut à `pix`. Le thème `hechicero` était **toujours installé**, et son image
        `/usr/share/plymouth/themes/pix/splash.png` n'avait même pas été écrasée (date du
        01/09) : seul le thème actif avait changé.
      - **Correctif** : `sudo plymouth-set-default-theme -R hechicero` (le `-R`
        reconstruit l'initramfs, une minute).
      - 📌 À reverifier après chaque mise à jour touchant `rpd-plym-splash` ou
        `plymouth` — le paquet repose le thème par défaut sans prévenir.
      - 🔁 **Récidive le 2026-12-21** : `rpd-plym-splash` 0.48 → 0.49 le 2026-12-06,
        thème actif revenu à `pix`, thème `hechicero` intact (fichiers du 25/06). Même
        correctif. Constaté seulement au redémarrage suivant, deux semaines plus tard.
      - **Correctif durable** : crochet apt `DPkg::Post-Invoke`
        (`scripts/install_plymouth_garde.sh`) qui remet `hechicero` après toute
        opération dpkg si le thème a changé — ne fait jamais échouer apt. Smoke §1 :
        `fail` si le thème actif n'est pas `hechicero`, `warn` si le crochet manque ou
        diffère du dépôt. Doc : `20-SETUP_SYSTEME.md` §3.4.
      - ⏳ À observer : la prochaine version de `rpd-plym-splash` doit laisser une ligne
        « splash hechicero rétabli » dans `journalctl -t hechicero-plymouth`.

- [ ] TICKET-154 — 🔴 BLOQUANT — Après mise à jour, une sortie éteinte ne se rallume plus (2026-09-16)
      - **Symptôme** : depuis la mise à jour de Raspberry Pi OS du 2026-09-16 17:17,
        l'écran s'éteint en veille et **ne se rallume jamais**. Systématique, plus
        intermittent.
      - 🎯 **Établi, et c'est sans ambiguïté** : toutes les commandes de rallumage
        échouent, **y compris un simple `--on` sans aucun mode** :
        ```
        wlr-randr --output HDMI-A-1 --on --mode 1280x720@60   → failed to apply configuration, code 1
        wlr-randr --output HDMI-A-1 --mode 1024x600@59.821    → failed to apply configuration, code 1
        wlr-randr --output HDMI-A-1 --on                      → failed to apply configuration, code 1
        ```
        La sortie reste `Enabled: no`. **Ce n'est ni le mode, ni le rebond, ni la dalle :
        le compositeur refuse de réactiver une sortie qu'il a désactivée.**
        `wlr-randr --off` est devenu une porte à sens unique. Seul un redémarrage récupère.
      - **Versions en cause** : labwc 0.20.1 · wlroots 0.20.2 (contre 0.19 avant) ·
        noyau 6.18.50 · `wlr-randr` 0.4.1 inchangé.
      - 🔎 **CAUSE CONFIRMÉE : c'est une régression amont, pas notre code** (analyse du
        2026-09-16 au soir, à la demande de Thomas — « regarde du côté des mises à jour,
        tout fonctionnait parfaitement depuis plusieurs jours »).

        **Le journal d'`apt` contient une ligne qui explique tout** :
        ```
        labwc : 0.9.8-1+rpt1  →  0.20.1-1+rpt1
        ```
        Ce n'est pas une mise à jour de maintenance mais un **bond de dix versions
        majeures** du compositeur, avec `libwlroots-0.19` désinstallé au profit de
        `libwlroots-0.20`. Trois symptômes, une seule cause.

        **Le bug est documenté ailleurs, à l'identique.** Un fil du forum Raspberry Pi
        du 20-21 août 2026, sur **Pi 5 + raspios-trixie fraîchement installé, sans rien
        d'autre**, décrit mot pour mot notre panne : on peut éteindre, on ne peut plus
        rallumer, `failed to apply configuration` pour seul message. Trois détails y
        recoupent nos observations :
        - **« it also creates a headless output called NOOP-1 »** — c'est la **deuxième
          sortie** qu'on a vue apparaître dans `wlr-randr` pendant une extinction, et
          que je n'avais pas su expliquer. Elle explique aussi le `No output found` de
          `wayvnc` : la vraie sortie a disparu, il ne reste qu'une sortie fantôme.
        - **préciser le mode ne change rien** — l'auteur a essayé
          `--on --mode 1920x1080@60Hz`, sans effet. Ça recoupe notre mesure : chez nous
          un `--on` nu échoue aussi.
        - **`off` puis `sleep 5` puis `on` fonctionne** chez lui. Chez nous les deux sont
          séparés de plusieurs minutes, donc ce n'est pas notre variable — mais ça
          confirme qu'on est sur une course d'état interne au compositeur, pas sur un
          problème de matériel ni de mode.

        Côté labwc, l'issue #2576 signale par ailleurs que `wlopm --on` échoue à réveiller
        après un changement de mode par `wlr-randr` — ce qui éclaire l'état incohérent de
        `wlopm` qu'on a constaté en fin de soirée.

        📌 **Conséquence sur nos priorités** : il n'y a rien à corriger dans Hechicero.
        La bonne réponse est celle qu'on a prise — ne plus jamais désactiver la sortie et
        piloter l'alimentation par `wlopm`. Le contournement n'est pas un pis-aller, c'est
        la manière correcte de faire avec ce compositeur.

        Sources : [forum Raspberry Pi t=400252](https://forums.raspberrypi.com/viewtopic.php?t=400252)
        · [labwc discussion #2777](https://github.com/labwc/labwc/discussions/2777)
        · [labwc issue #2576](https://github.com/labwc/labwc/issues/2576)
      - ❌ **`wayvnc` écarté.** Il redémarrait en boucle toutes les 5 s pendant chaque
        extinction (compteur à 411), ce qui en faisait un suspect sérieux. **Le défaut
        s'est reproduit pendant qu'il était arrêté** (20:15:48 → 20:16:34). Sa boucle
        reste un problème en soi, mais elle n'est pas la cause.
      - ⏱️ **Le seuil de récupération s'est effondré.** Le 25/08, une extinction de 60 s
        se réveillait sans problème. Aujourd'hui : 6 s passe, 37 s échoue. Ce n'est
        probablement pas un seuil mais le fait que le rallumage échoue tout court — les
        6 s ayant réussi avant que l'état du compositeur ne se dégrade.
      - 🛡️ **Contournement en place** : `screen_off_enabled = false`. L'écran reste
        allumé en permanence. Coût : les 664 mA mesurés au TICKET-150, et l'usure de la
        dalle. L'objet reste utilisable, ce qui prime.
        📌 Thomas avait pris cette décision seul vers 19h30, avant tout diagnostic.
        C'était la bonne, et la seule qui empêche d'ouvrir cette porte.
      - 🐛 **Défaut de notre côté, corrigé** : `bounce_mode()` ignorait les codes de
        retour de `wlr-randr` et journalisait « terminé » sur un échec. Une soirée entière
        pour établir ce qu'un code de retour affiché aurait dit en trois minutes.
        `executer_wlr()` capture désormais le message et l'écrit au journal, et un rebond
        raté sort en erreur au lieu de se déclarer réussi.
      - ✅ **`wlopm` fonctionne depuis cette mise à jour** — la note de l'en-tête de
        `screen_dpms.sh` qui affirmait le contraire datait d'un an et a fait chercher
        ailleurs toute la soirée. labwc 0.20 expose `zwlr_output_power_management_v1`.
        Vérifié : `wlopm` répond `HDMI-A-1 on`, `--off` coupe réellement le
        rétroéclairage, et pendant l'extinction **`wlr-randr` rapporte toujours
        `Enabled: yes`** — la porte à sens unique ne s'ouvre jamais.
        `screen_dpms.sh` a été réécrit autour : plus aucun `wlr-randr --off`, plus de
        rebond de mode dans le chemin normal, donc plus de `sleep 3` ni de mode
        intermédiaire à laisser en plan (le TICKET-153 perd son objet).
      - 🛡️ **Garde de sûreté, et elle a servi le soir même** : si `wlopm` échoue ou se
        tait, le script **laisse l'écran allumé** au lieu de se rabattre sur `--off`.
        À 20:36:52 `wlopm` est devenu muet et le script a refusé d'éteindre, exactement
        comme prévu. Un écran allumé coûte 664 mA ; un écran qu'on ne peut plus rallumer
        rend l'objet inutilisable pour un enfant de 7 ans.
      - ⚠️ **MAIS deux problèmes restent ouverts, et ils empêchent de réactiver la veille** :
        1. **Un tiers désactive la sortie.** Entre un `wlopm --on` réussi (20:35:11) et
           20:36:52, la sortie est passée à `Enabled: no` — alors que notre script avait
           refusé d'éteindre. Ce n'est donc plus nous. Suspect restant :
           `rpi-connect-wayvnc`, qui redémarrait en boucle toutes les 5 s depuis la mise
           à jour (compteur à 411) et qu'on a vu faire apparaître une seconde sortie.
           **Masqué le 2026-09-16** — une nuit dira s'il était en cause.
        2. **L'état rapporté par `wlopm` n'est pas fiable.** Après un débranchement
           physique du HDMI, il annonce `off` alors que l'écran affiche normalement, et
           `--on` échoue (`Setting power mode failed`). Or `etat_alimentation()` décide
           d'après cette valeur. À revoir avant toute réactivation de la veille.
      - 🔙 **Retour arrière : possible, mais étroit** (évalué le 2026-09-16) :
        | | état |
        |---|---|
        | anciens `.deb` en cache local | **absents**, cette voie est fermée |
        | `libwlroots-0.19` au dépôt | **disponible** (0.19.1-1+rpt5, archive.raspberrypi.com) |
        | `labwc` versions offertes | **0.20.1-1+rpt1** (Raspberry Pi) · **0.8.3-1** (Debian trixie) |

        La version installée avant la mise à jour — `0.9.8-1+rpt1` — **n'est plus servie
        nulle part**. Redescendre signifierait donc aller sur la build **Debian 0.8.3**,
        soit deux versions sous le point de départ **et sans les correctifs Raspberry
        Pi**, ceux-là mêmes qui adaptent le compositeur à la pile d'affichage du Pi.
        S'ajoute la nécessité d'épingler les paquets pour qu'aucune mise à jour ne les
        relève — ce qui gèle tout le socle graphique, correctifs de sécurité compris.
        **Conservé comme repli, pas retenu comme plan.**
      - ✅ **CAUSE AMONT IDENTIFIÉE ET DÉJÀ CORRIGÉE (recherche du 2026-09-27)**.
        Un ticket ouvert la veille chez Raspberry Pi décrit la même panne, avec
        **exactement l'état qu'on avait capturé** : `enabled = disabled`, `dpms = Off`,
        et la sortie fantôme `NOOP-1` qu'on avait vue apparaître sans l'expliquer.

        **Mécanisme** : en 0.20.x, `configure_new_output()` ajoute la sortie à la
        disposition puis valide son activation via `lab_wlr_scene_output_commit()`, qui
        **saute la validation réelle** quand la scène ne signale ni dommage ni
        `needs_frame`. Or au premier passage la sortie fait encore 0×0 : `needs_frame`
        n'est jamais levé, donc **`enabled=true` n'est jamais validé**. En 0.9.8 la
        validation était directe — d'où l'apparition du défaut avec le passage en 0.20.

        **Correctif** : commit `d36348e` — « Force the initial modeset commit to actually
        happen » — publié dans **labwc 0.20.2 le 2026-08-21**, soit un mois avant la mise
        à jour qui nous a touchés. **`archive.raspberrypi.com` livre toujours 0.20.1** au
        2026-09-27 ; le ticket amont demande le passage en 0.20.2 ou le rétroportage.

        ⚠️ **Nuance, pas encore levée** : leur déclencheur est un débranchement HDMI, le
        nôtre une extinction volontaire. Le mécanisme décrit vaut pour une sortie
        *ajoutée* — ça colle si labwc retire et réajoute la sortie quand on l'éteint, ce
        que la présence de `NOOP-1` suggère fortement. Très probable, pas démontré.

        Sources : [trixie-feedback#105](https://github.com/raspberrypi/trixie-feedback/issues/105)
        · [commit d36348e](https://github.com/labwc/labwc/commit/d36348e8fbf78b7b4a874a5162adff5047fb5ae5)
        · [release 0.20.2](https://github.com/labwc/labwc/releases/tag/0.20.2)
      - 🤖 **L'attente est désormais automatique.** Le smoke test §8 compare la version
        installée de `labwc` à 0.20.2 : il **avertit** tant qu'on est en dessous, et
        **passe au vert avec la marche à suivre** dès que le paquet arrive. Plus besoin
        d'y penser ni de vérifier à la main.
      - 🔴 **RÈGLE TANT QUE L'AVERTISSEMENT DURE** : `screen_off_enabled` reste à
        `false`. La veille passe par le voile noir de la page (écran de veille rétro),
        la dalle reste alimentée. Coût assumé : **664 mA**, soit 1 h 17 d'autonomie.
      - 📌 **À SUIVRE : la résolution du fil amont.** Le bug est reproductible sur une
        installation Pi 5 + Trixie vierge, donc il ne nous est pas propre et sera traité
        en amont. Surveiller
        [forum Raspberry Pi t=400252](https://forums.raspberrypi.com/viewtopic.php?t=400252)
        et [labwc #2576](https://github.com/labwc/labwc/issues/2576) — et rouvrir ce
        ticket à la prochaine mise à jour de `labwc` ou `libwlroots` pour retester
        `wlr-randr --off/--on`. Le jour où il est corrigé, deux choses redeviennent
        possibles : le rebond de mode en secours (seule arme connue contre le décrochage
        du récepteur, TICKET-149) et le retour à une mécanique plus simple.
      - 🔭 **Pistes pour la suite, aucune essayée** :
        1. **Ne plus désactiver la sortie du tout.** Remplacer l'extinction par un voile
           noir plein écran : le signal reste vivant, la porte ne s'ouvre jamais. Ne coupe
           pas le rétroéclairage, donc ne rend pas les 664 mA.
        2. **`wlopm`** — il échouait sur l'ancienne version (protocole
           `zwlr_output_power_management_v1` non supporté). labwc 0.20 l'expose
           peut-être. À retester : ce serait la vraie extinction, sans toucher à
           l'activation de la sortie.
        3. Chercher si labwc 0.20 journalise la raison du refus.
        4. Revenir à labwc/wlroots 0.19 si les paquets sont encore disponibles.

- [ ] TICKET-153 — écran — Le chemin bouton tuait le rebond en plein milieu (2026-08-30)
      - **Thomas, depuis des mois** : « je suis presque certain que c'est lié au réveil
        par les boutons ». Je lui opposais une mesure — et cette mesure ne mesurait rien
        (cf. TICKET-149 : la colonne « chemin de réveil » affichait *tactile* pour tout).
      - 🎯 **Mécanisme trouvé en comparant les deux chemins ligne par ligne** :

        | | tactile | bouton |
        |---|---|---|
        | détection | entrée Wayland, vue par swayidle | GPIO, invisible du compositeur |
        | déclencheur | `swayidle resume` → `screen_dpms.sh on` | frappe virtuelle (TICKET-123) → même chose |
        | appel supplémentaire | — | **GPIO23 seulement** : `wake_screen()` → 2ᵉ appel |
        | délai de garde | **aucun** | **`timeout=5`** |

        Le rebond dure `wlr-randr` + **`sleep 3`** + `wlr-randr`, plus le démarrage de
        `runuser` et `env` : **4 à 5 s**. Le délai de garde valait **5 s**. Le chemin
        bouton courait donc contre une échéance qu'il atteignait parfois — et il était
        tué **pendant le sommeil**, c'est-à-dire *entre les deux changements de mode*.
        La dalle restait en `1280x720` quand le compositeur rendait en `1024x600`.
        Écran noir, tous les indicateurs au vert, exactement l'état mesuré le 25/08.
      - **Le chemin tactile n'a pas de délai de garde. Il ne peut pas produire ce défaut.**
        L'intuition de Thomas était juste ; c'est ma mesure qui était fausse.
      - 🛡️ **Trois défenses, indépendantes** :
        1. **`trap` de restauration** dans `bounce_mode()` — le mode natif est reposé même
           sur SIGTERM. C'est celle qui traite le mécanisme : la dalle ne peut plus rester
           au mode intermédiaire, quoi qu'il arrive au script.
        2. **Verrou `flock -w 12`** — deux rebonds ne peuvent plus s'entrelacer. La
           concurrence était réelle : deux invocations à la **même seconde** au journal du
           28/08 à 19:44:32. L'état est **relu après** obtention du verrou, sinon on
           rebondirait une seconde fois sur une dalle déjà réveillée.
        3. **Délai de garde 5 s → 20 s** dans `wake_screen()`.
      - 🔬 **Et la trace qui manquait** : `buttons_daemon` dépose une marque dans
        `screen_dpms.log` **avant** d'envoyer la frappe virtuelle. Un réveil précédé de
        cette marque de moins de 8 s vient d'un bouton ; sans elle, il est tactile.
        `ecran_noir.py rapport` dira enfin `réveil=bouton` ou `réveil=tactile` pour de
        vrai. La fenêtre est courte à dessein : une marque vieille de cinq minutes
        n'explique rien, et contaminerait tous les réveils de la journée.
      - **Garde** : `test_ecran_noir.py`, 48 contrôles — réveil sans marque → tactile,
        marque 1 s avant → bouton, marque 5 min avant → tactile.
      - 🔭 **À observer** : si les écrans noirs cessent, laquelle des trois défenses a
        compté ? Le journal le dira : le filet de sécurité s'y annonce quand il agit
        (« mode natif restauré par le filet de sécurité »).

- [ ] TICKET-149 — matériel/écran — L'écran noir vient de la dalle, pas du logiciel (2026-08-25)
      - **Le bug le plus ancien du projet, cherché au mauvais étage pendant des mois.**
        Symptôme : dalle rétroéclairée, image noire, rien ne la rétablit.
      - 🔬 **Diagnostic pris à chaud, appareil en panne** (25/08 20:05-20:08) :
        | Étage | État constaté | Verdict |
        |---|---|---|
        | Page web | battement de 14 s, `screen=player`, `overlay=False` | ✅ vivante |
        | Chromium | capture `grim` : le lecteur, complet et **animé** (confirmé en VNC) | ✅ peint |
        | Compositeur | `wlr-randr` : `Enabled: yes`, 1024x600 préféré | ✅ sain |
        | Noyau — connecteur | `connected` · `enabled` · `dpms=On` | ✅ sain |
        | Noyau — CRTC | crtc-2 `enable=1 active=1`, mode 1024x600@60, `tmds_char_rate=50250000` | ✅ émet |
        | Noyau — plan | plane-2 fb=682, `crtc-pos=1024x600+0+0`, `src-pos=1024x600` | ✅ concordant |
        | Journal | **aucune erreur DRM ni HDMI depuis le démarrage** | ✅ |
        | Dalle physique | **noire, mais rétroéclairée** | ❌ |
      - ✅ **Preuve décisive** : débrancher puis rebrancher le câble HDMI rétablit l'image
        immédiatement. Un rebond de mode logiciel, lui, ne la rétablit pas — celui de
        20:01:44 avait déjà eu lieu, l'écran est resté noir 7 minutes de plus.
      - 🎯 **Cause** : `wlr-randr --off` désactive le CRTC, donc **coupe l'horloge TMDS**.
        Le récepteur HDMI de la JRP7003 perd le verrouillage et se fige — rétroéclairage
        allumé, image noire, sans même afficher « No Signal ». Le retour du signal ne le
        réveille pas. Seule une déconnexion physique bascule **HPD et le +5 V**, ce qui
        remet le récepteur à zéro. Aucune commande du Pi ne peut simuler ça.
      - 📌 **Ce que ça invalide** : le rebond de mode du TICKET-115 « marchait » sans rien
        réparer ; swayidle (TICKET-123) et le gel du kiosque (TICKET-127) n'ont jamais été
        en cause sur ce symptôme. Toutes les corrections logicielles portaient sur des
        étages sains. **Le battement de cœur prouve que le JS s'exécute — il ne prouve
        pas que la page s'affiche.** C'est la distinction qui manquait, et c'est elle qui
        a fait perdre le plus de temps.
      - 🔧 **Correctifs candidats, aucun choisi** :
        1. **Ne plus jamais couper la sortie.** Garder le CRTC actif et n'afficher qu'une
           image noire (l'overlay de veille existe déjà). La dalle ne perd jamais le
           signal, donc ne se fige jamais. Coût : le rétroéclairage reste allumé — à
           chiffrer en heures d'autonomie perdues, et à juger aussi sur la lueur dans une
           chambre d'enfant la nuit.
        2. **Réveil périodique du lien** : réactiver brièvement la sortie toutes les N
           minutes pour empêcher la dalle de décrocher. Suppose que la panne dépend de la
           durée d'extinction — non vérifié. Et un flash bref dans une chambre sombre est
           probablement pire que le mal.
        3. **Couper le +5 V du HDMI par voie matérielle** (transistor sur la broche 18)
           pour simuler la déconnexion. C'est le correctif qui traite la vraie cause, mais
           il demande du fer à souder et un GPIO de plus.
      - 📏 **Coût de l'option 1, mesuré le 2026-08-25** (INA219, MPD à l'arrêt, sur batterie) :
        | État | Courant | Autonomie sur 8894 mAh |
        |---|---|---|
        | Écran allumé | −2505 mA | 3 h 33 |
        | Écran éteint | −1841 mA | 4 h 50 |

        L'écran coûte **664 mA**, soit 26 % de la consommation totale : ne plus jamais le
        couper retirerait **1 h 17 d'autonomie**. Cher pour un contournement.
      - ⏱️ **La panne dépend de la durée sans signal.** 60 s d'extinction : l'image revient
        seule. 1 h 48 (18:13:35 → 20:01:44) : elle ne revient pas. Le seuil est entre les
        deux, **pas encore encadré**. À faire : une extinction de 15 min, puis 45 selon le
        résultat.
      - ❌ **Piste éliminée le 2026-08-25 — délier/relier le pilote HDMI.** C'était le
        candidat le plus prometteur : un équivalent logiciel du débranchement, gratuit en
        autonomie et sans clignotement. **Impossible à chaud** : `unbind` de `vc4_hdmi`
        retire son périphérique DRM à labwc, qui meurt sur `Segmentation fault` en
        emportant la session. Reste théoriquement jouable en arrêtant proprement le
        compositeur d'abord — mais une récupération qui redémarre toute l'interface n'a
        plus grand intérêt face à un simple redémarrage.
        ⚠️ Ces commandes ne doivent **jamais** être lancées sur un écran qui fonctionne.
      - ⚠️ **CE QU'ON SAIT, ET CE QU'ON NE SAIT PAS** (état au 2026-08-26) — à relire
        avant toute nouvelle hypothèse.

        **Établi, mesuré, reproductible :**
        - Le Pi émet un signal vidéo valide pendant la panne. Les six étages amont —
          page, Chromium, compositeur, connecteur, CRTC, plan — ont été vérifiés un par
          un, chacun avec sa propre preuve. Aucun n'est en faute.
        - La dalle reste **rétroéclairée** et n'affiche aucun « No Signal ».
        - Un **débranchement du câble HDMI** rétablit l'image immédiatement.
        - Un **rebond de mode logiciel ne la rétablit pas** (celui de 20:01:44 avait déjà
          eu lieu, l'écran est resté noir 7 min de plus).
        - Un **redémarrage** rétablit l'image (éprouvé deux fois le 26/08).
        - L'écran coûte **664 mA**, soit 1 h 17 d'autonomie.

        **Non su, et à ne pas combler par une intuition :**
        - **La fréquence.** Aucun décompte fiable n'existe avant le 2026-08-26.
        - **Le déclencheur.** Durée sans signal, température, chemin de réveil : aucune
          de ces pistes n'est étayée par des données recevables.
        - **Si `rescue` ou `echo detect` suffiraient.** Jamais testés pendant une panne,
          et le redémarrage automatique fait qu'on ne le saura plus par accident.
        - **Si le câble a une part.** Peu probable, non exclu.

      - ❌ **Conclusion RETIRÉE (2026-08-26) — « l'hypothèse du seuil de durée est morte ».**
        Je l'avais tirée le 25 au soir de 84 « réveils sans incident » de 0 à 43 h face à
        une panne à 1,80 h, populations qui se recouvrent. **Le raisonnement ne tient
        pas** : avant le bouton de signalement, une panne ne laissait aucune trace. Ces
        84 réveils ne sont pas des succès confirmés, ce sont des réveils *que personne
        n'a signalés comme ratés*. Les compter comme sains, c'est traiter l'absence de
        signalement comme une preuve de bon fonctionnement — sur un phénomène dont on
        sait qu'il passait inaperçu des semaines durant.
        Arrêté par Thomas : « ne cherche pas à utiliser les anciennes données, on prend
        le diag à partir du moment où on a mis en place la nouvelle sonde. »
        **L'hypothèse du seuil n'est donc ni confirmée ni infirmée : elle est ouverte.**
      - 🔄 **Remise à zéro du 2026-08-26.** `data/ecran_noir.log` vidé (copie dans
        `private/`), et le rapport ne retient plus que les réveils portant le champ
        `extinction=`, écrit uniquement par la sonde instrumentée — critère porté par la
        donnée elle-même, sans date en dur. Compteurs à zéro des deux côtés. Le rapport
        restera muet plus longtemps : c'est le prix d'une comparaison honnête, et c'est
        moins cher qu'une fausse piste.
      - 🛠️ **Diagnostic mis en place (2026-08-25)** — parce qu'aucun correctif ne se
        choisit sur un phénomène qu'on ne sait pas compter, et qu'on n'avait *aucun*
        décompte :
        - `screen_dpms.sh` journalise à chaque réveil la **durée d'extinction** qui
          vient de s'écouler et la **température** du SoC. Sans fichier d'état : la
          durée est relue dans le journal lui-même (un service durci ne peut pas écrire
          n'importe où, zone Z2).
        - `scripts/ecran_noir.py signaler` capture tout l'état pendant la panne — étage
          par étage, de la page au registre DRM — **à lancer avant de débrancher**, le
          débranchement détruisant les preuves. La panne étant invisible depuis le Pi,
          seul un humain qui regarde la dalle peut la déclarer.
        - `scripts/ecran_noir.py rapport` croise les pannes avec les réveils réussis et
          dit si les deux populations se séparent. Il **recalcule** les expositions
          depuis le journal historique au lieu de n'utiliser que le champ neuf, ce qui
          le rend exploitable immédiatement : c'est ainsi qu'on a démenti le seuil dès
          le premier lancement.
        - Garde : `scripts/test_ecran_noir.py`, 17 décisions. Défaut trouvé et corrigé
          au passage — l'appariement panne ↔ réveil se faisait à la minute, si bien que
          le réveil fautif du 25/08 (20:01:44, constat à 20:05) était compté **parmi les
          réussites**. Un échec compté comme succès rapproche les deux populations et
          pousse à conclure « la durée n'explique rien » même si elle expliquait tout.
      - 🔘 **Signalement au bouton, sans PC (2026-08-25, demande de Thomas)** :
        « je ne vais pas sortir mon PC à chaque panne, cela va à l'encontre de mon besoin
        d'avoir une radio autonome ». **Volume + et volume − maintenus 5 s** déclenchent,
        dans cet ordre :
        1. **un son** — seul retour possible sur un écran noir. Sans lui Thomas
           appuierait à nouveau, croyant à un raté, et produirait des constats en double ;
        2. **le constat**, écrit et refermé sur le disque ;
        3. **un redémarrage propre** — la récupération que le petit applique déjà de
           lui-même en coupant le courant. L'automatiser lui rend sa radio sans attendre
           un adulte, et évite les extinctions brutales qui abîment la carte SD.
      - ⚠️ **Trois pièges traités dans cette mécanique** :
        - **GPIO5 et GPIO13 sont des boutons à répétition.** Cinq secondes d'appui
          simultané, ce sont cinquante pas de volume. Le remède du TICKET-119 — différer
          l'action de 300 ms — est ici proscrit : Thomas a demandé que les autres boutons
          gardent leur réactivité immédiate, et le volume est celui où la latence se sent
          le plus. On n'inhibe donc **que la répétition**, jamais le premier appui ;
          vol+ et vol− s'annulent à un pas près, et aucune latence n'est ajoutée.
        - **5 s et non 3.** Cette combinaison redémarre l'appareil : un enfant de 7 ans
          tient deux boutons trois secondes par jeu, et la radio s'éteindrait en pleine
          histoire.
        - **Le service tourne en `User=root` avec `NoNewPrivileges=true`**, qui casse
          `sudo` en silence (TICKET-121). D'où `systemctl reboot` sans `sudo`, et une
          lecture directe de `/sys/kernel/debug` avant tout repli sur `sudo`.
      - 🔔 **Le son ne coupe pas l'écoute pour rien** : `clic_confirmation.py` tente
        d'abord `aplay`, sans aucun effet de bord. Si le périphérique est occupé il passe
        par MPD — ce qui interrompt la lecture une seconde — mais rétablit piste,
        position, volume et état, et **ne vide jamais la file**. Jamais `mpc` : sur un MPD
        figé il n'échoue pas, il attend, et le daemon des boutons resterait bloqué
        (zone Z1). Et jamais un fichier de `/tmp` comme le fait `play_chime.py` : le
        service porte `PrivateTmp=true`, MPD ne le verrait pas.
      - ✅ **Éprouvé en conditions réelles le 2026-08-26.** Écran figé, appui long sur les
        deux boutons, constat écrit, radio redémarrée. Thomas : « c'est parfait ».
      - 🔬 **Hypothèse de Thomas (2026-08-26)** : « ça se passe quand on appuie sur les
        boutons et pas quand on appuie sur l'écran ». Testable sans rien ajouter — les
        deux chemins de réveil sont déjà distingués dans le journal depuis le TICKET-123 :
        swayidle observe les entrées Wayland (**tactile**), mais ne voit jamais le GPIO,
        lu par un processus Python (**bouton**). L'appelant tranche.
        Le rapport ventile donc désormais les réveils par chemin. État actuel :
        79 tactiles, 5 boutons, 4 manuels — **sans incident**. Le chemin des pannes n'est
        enregistré que depuis aujourd'hui, donc rien à conclure avant plusieurs occurrences.
        Si l'hypothèse tient, elle désignerait un coupable très différent d'un aléa du
        récepteur : le réveil par bouton ne réarme pas swayidle (TICKET-123), la séquence
        de rallumage n'y est pas la même.
      - 🌡️ **Les deux pannes datées sont à 80,4 et 85,3 °C.** À ne PAS surinterpréter :
        toutes les températures jamais relevées sur cet appareil tournent autour de 80 °C
        (TICKET-148). Ce ne sera discriminant que lorsqu'on aura la température des
        réveils **réussis**, enregistrée depuis aujourd'hui.
      - 🐛 **Deux défauts trouvés au premier usage réel** :
        - `aplay` sans `-D` joue sur `pcm.!default`, qui pointe sur le **DAC casque** —
          Thomas écoutait sur les haut-parleurs et n'a rien entendu, pendant que le script
          se déclarait satisfait. **Juger un son sur un code de retour ne prouve rien** :
          ALSA rend 0 dès qu'il a écrit les échantillons quelque part, pas quand quelqu'un
          les a entendus. On vise maintenant explicitement la sortie active (`eqhp` ou
          `eqcasque`, selon `data/audio_output_state.json`).
        - Deux constats à 43 s d'écart pour un seul incident — sur un écran noir on doute
          d'avoir bien appuyé, et on recommence. Le rapport dédoublonne désormais sur un
          critère de fond : **une extinction ne peut échouer qu'une fois**, donc deux
          constats rattachés au même réveil décrivent le même incident. Sans ça on
          comparerait 6 « pannes » à 84 réveils sains alors qu'il y en a 3.
      - 🔭 **Prochain pas** : accumuler les constats. Ne rien conclure sous 5 pannes —
        on s'est déjà trompé deux fois sur ce projet en tranchant sur un ou deux points.
        Le redémarrage étant désormais automatique, on ne saura plus si `rescue` ou
        `echo detect` auraient suffi ; c'est un renoncement assumé, l'usage passant avant
        la curiosité. À tester à part, un jour de patience.

- [x] TICKET-152 — bug/système — Un scan Wi-Fi bloqué 18 h a brûlé un cœur (2026-08-30)
      - **Trouvé par accident**, en cherchant la cause d'un plateau de charge nocturne.
        `ps` : `99.9 %   18:14:18   root   iw dev wlan0 scan`.
      - Le processus démarre à **00:50:40** ; le relevé batterie voit la charge CPU passer
        de 0,05 à 1,03 au premier échantillon suivant (00:52:53) et y rester **dix heures**.
        La température suit : 59 °C → 80 °C, et `throttled` passe de `0x0` à `0x80000`
        (01:38) puis `0xe0000` (03:04) — le Pi bride sa fréquence.
      - 🎯 **Cause** : `wifi_roam.py` appelait `subprocess.run(["iw","dev",IFACE,"scan"])`
        **sans `timeout=`**. Le scan s'est bloqué, l'appelant attend indéfiniment, et `iw`
        tourne en boucle sur un cœur.
      - ⚠️ **Trois conséquences, dont deux invisibles** :
        - un cœur brûlé en permanence, et le Pi thermiquement bridé ;
        - **`wifi_roam.py` était mort depuis 00:50** — bloqué dans son appel, plus un seul
          roaming en dix-huit heures ;
        - et le service restait `active (running)`. Rien, nulle part, ne le signalait.
      - 🔁 **C'est la leçon du TICKET-122, mot pour mot.** Une commande qui n'échoue pas
        mais **attend** emporte son appelant. On l'avait écrite pour `mpc` et MPD, sans
        jamais la généraliser. Une règle apprise sur un cas et pas érigée en garde
        revient par une autre porte.
      - **Correctif** : helper `lancer()` dans `wifi_roam.py`, tous les appels bornés
        (`iw link` 5 s, `iw scan` 20 s, `nmcli modify` 15 s, `nmcli up` 45 s). Sur
        expiration Python tue l'enfant — le processus ne reste pas derrière.
      - **Garde, et elle a immédiatement payé** : le smoke test §8 cherche tout
        `subprocess.run` / `check_output` sans `timeout=` dans `scripts/*.py`. Il en a
        trouvé **cinq autres** :
        | Fichier | Risque |
        |---|---|
        | `play_chime.py:61` | utilise `mpc`, **au démarrage** — un MPD figé bloquait le boot |
        | `backup_manager.py:176` | ghost de la carte SD : un NAS muet bloquait la sauvegarde et son verrou pour toujours |
        | `audio_eq_apply.py:77,118` | 30 appels `amixer` par profil |
        | `generate_orgue.py:105` | `ffmpeg`, outil ponctuel |

        Tous bornés. Second contrôle : aucun processus `iw` de plus de 60 s.
      - 📌 **Effet de bord sur le TICKET-148** : la ligne de base nocturne, avant ce
        processus, est de **58 à 64 °C**. Les 80 °C attribués au boîtier fermé étaient sa
        conséquence. À remesurer au calme.

- [ ] TICKET-148 — matériel/thermique — Le Pi tient 80 °C en régime permanent dans le boîtier (2026-08-23)
      - ⚠️ **CONSTAT LARGEMENT INVALIDÉ (2026-08-30).** Les 80,4 °C mesurés le 23/08 —
        « régime permanent, appareil au repos » — étaient causés par le scan Wi-Fi bloqué
        du TICKET-152, qui brûlait un cœur en continu. Les relevés nocturnes montrent une
        ligne de base **entre 58 et 64 °C** tant que ce processus ne tourne pas.
        Ma conclusion « le Pi tient 80 °C dans son boîtier » reposait sur une mesure prise
        pendant une panne que je ne connaissais pas encore.
      - 🔭 **À refaire** : une nuit complète après correction du 152, pour connaître la
        vraie ligne de base et le vrai maximum en lecture. Le ticket reste ouvert le temps
        de cette mesure, mais l'idée du ventilateur est suspendue — il n'y a peut-être
        aucun problème thermique à régler.
      - **Découvert par accident**, en instrumentant le TICKET-140 : la première mesure de
        température jamais prise sur cet appareil sort à **80,4 °C**.
      - ✅ **Ce n'est pas un pic de mesure.** Deux relevés identiques à 6 min d'intervalle
        (12:11 et 12:17), longtemps après le smoke test qui aurait pu charger le CPU.
        C'est le régime permanent, appareil au repos, MPD à l'arrêt.
      - `throttled = 0x80000` → **bit 19 : la limite thermique douce a été franchie depuis
        le démarrage**. Les bits d'état courant sont à zéro, donc rien d'actif à l'instant
        de la mesure. Le throttling matériel intervient à 85 °C : il reste ~5 °C de marge.
      - **Contexte** : Pi 5 sous un HAT UPS, dans une carcasse de Grundig fermée, façades
        bois et tissu. Aucune ventilation prévue. La surprise n'est pas la valeur, c'est
        qu'on ne l'ait jamais mesurée en un an.
      - ❓ **Rien n'est établi au-delà de la mesure.** Ce ticket n'existe que pour ne pas
        perdre le constat. Ce qu'il faudrait avant de décider quoi que ce soit :
        - la température sur un cycle de 24 h (elle arrive toute seule, le tracker
          l'enregistre depuis aujourd'hui) — connaître le minimum nocturne et le maximum
          en lecture, pas un point isolé ;
        - de quoi vient la chaleur : le SoC seul, ou le HAT qui charge à 1,2 A juste
          au-dessus.
      - 🛠️ **Charge CPU enregistrée aussi (suggestion de Thomas, 2026-08-23)** : la
        température seule ne dit pas *d'où* vient la chaleur. Un pic thermique **sans**
        charge accuse le HAT, **avec** charge accuse le SoC. `cpu_load` (moyenne 1 min de
        `/proc/loadavg`) est enregistrée à chaque point et tracée sous la température,
        même axe de temps. Sur 4 cœurs, 4,0 vaut saturation.
      - 🕒 **Le rendez-vous à surveiller est 03:00** — l'ingestion RSS (cron de `thomas`,
        `docs/40-BACKEND_RSS.md` §9). Téléchargements et réécriture du catalogue : la
        seule tâche lourde de la journée, et la seule qui tourne quand personne ne
        regarde. Si 80 °C est le régime **au repos**, c'est là qu'on touchera le maximum,
        et c'est précisément le moment jamais mesuré.
      - 🔧 **Piste de correction envisagée** : un ventilateur dans le boîtier. À ne
        décider qu'après la courbe de 24 h — on ne perce pas une carcasse de Grundig sur
        un point de mesure.
      - ⚠️ **Ne pas relier ce ticket au 140 par réflexe.** J'avais d'abord écarté la
        piste thermique pour le 140 en disant qu'elle expliquerait mal un arrêt nocturne,
        « appareil au repos ». **Thomas a fait remarquer que la nuit n'est pas au repos :
        l'ingestion tourne.** L'objection était donc mal fondée. Mais la vérification la
        remplace par un fait : l'ingestion démarre à **03:00**, l'effondrement de charge
        a eu lieu à **00:16**, avec déjà +1 mA à 02:37. La charge avait cessé 2 h 44
        avant que l'ingestion ne commence — **elle n'explique pas cet épisode-là**.
        Les deux tickets se mesurent ensemble ; ils ne se confondent pas.

- [ ] TICKET-140 — matériel/batterie — Le chargeur du HAT termine la charge à ~61 % et ne reprend qu'à la sollicitation (2026-08-19)
      - **Signalé par Thomas** : « je ne comprends pas l'arrêt de recharge entre minuit en gros et 7h30 ». Ses heures, lues sur le tableau de bord, sont exactes : **00:16 → 07:09**.
      - 📊 **Établi par les données** — charge franche de 18:14:48 à 00:12 (2 % → 61 %, 1100-1300 mA), puis :
        ```
        00:12:30   61 %   3,880 V  +1111 mA   charge normale
        00:16:30   54 %   3,820 V     −60 mA   ← effondrement
        02:37:33   52 %   3,808 V      +1 mA
        07:09:39   51 %   3,800 V    −173 mA   webradio démarre
        07:10:39   51 %   3,796 V    −340 mA   la batterie fournit le surplus, la tension plonge
        07:14:39   54 %   3,820 V    +491 mA   ← le chargeur se réveille
        ```
      - ✅ **Ce n'est pas une coupure secteur.** Pendant les 6 h 53, le courant vaut −60 / +1 / −173 mA. Si l'alimentation externe avait disparu, le Pi — allumé, écran actif — aurait tiré **−400 à −900 mA** sur les cellules. Il ne l'a pas fait. L'alimentation était présente et alimentait la charge de travail : **c'est le chargeur qui a cessé de pousser du courant dans les cellules**, à 3,88 V, très loin des 4,2 V d'une cellule pleine.
      - ✅ **La reprise est déclenchée par la sollicitation, pas par l'heure.** Le démarrage de la webradio fait plonger la tension à 3,796 V, et le chargeur repart 5 min après. Comportement classique d'un chargeur **terminé** qui attend un **seuil de reprise**. Sans la radio du matin, il serait probablement resté muet.
      - ❌ **Écarté : notre propre code.** `arm_hat_power_cutoff()` (TICKET-128) n'est appelé que dans le chemin d'arrêt critique, qui n'a pas tourné cette nuit. Le `i2cset 0x2d 0x01 0x55` de `INA219.py` est du code de démonstration Waveshare sous `__main__`, atteignable seulement sous 3,15 V.
      - ❓ **Non établi : pourquoi il termine à 61 %.** `charge_start 18:14:48` → effondrement `00:16:30` = **6 h 02**, ce qui évoque un temporisateur de sécurité. ⚠️ **Une seule occurrence** — l'historique complet ne contient que deux effondrements soutenus : celui-ci et un à ~98 % le 08-18 (terminaison normale, batterie pleine). **Piste, pas conclusion** : c'est exactement le raisonnement à un seul point qui a produit l'erreur du TICKET-139 le matin même.
      - 🔬 **Prédiction falsifiable** : la charge ayant repris à **07:14:39**, un temporisateur de ~6 h l'aurait arrêtée vers **13:14**.
      - ❌ **PRÉDICTION DÉMENTIE (2026-08-19)** : la charge a traversé 13:14 sans broncher et s'est poursuivie jusqu'à **15:17, à 97 % / 4,168 V**. **Il n'y a pas de temporisateur de 6 h**, et **la batterie atteint bien le plein** — contrairement à ce que je supposais le matin. La cause de l'arrêt nocturne à 61 % **redevient entièrement inconnue**.
      - 🔭 **Mais on sait désormais pourquoi on ne peut pas l'observer** : voir TICKET-141. Le courant n'étant pas un critère d'enregistrement, l'effondrement de +1111 à −60 mA n'a laissé que 3 points en 6 h 53. **Corriger l'enregistreur est un préalable** à tout diagnostic de ce ticket.
      - 🔁 **Observé en fin de journée — le HAT cycle en haut de charge** : `17:44 −411 mA` · `17:54 +156` · `17:59 +330` · `18:48 −395`. Une fois plein, le chargeur coupe et laisse le Pi puiser dans les cellules jusqu'au seuil de reprise, puis recharge. Sans danger, mais **consomme des cycles pour rien** et fausse le comptage.
      - ✅ **Instrumenté le 2026-08-23.** Chaque point de données porte désormais deux mesures de plus :
        - `temperature_c` — `/sys/class/thermal/thermal_zone0/temp`, un fichier et non un sous-processus, dans une boucle qui tourne toutes les minutes. ⚠️ **C'est la température du SoC, pas des cellules** : on n'en lira aucun seuil JEITA directement, seulement une **corrélation**. Si les arrêts nocturnes tombent sur les points les plus froids, la piste thermique tient ; s'ils y sont indifférents, elle est morte et on cherche ailleurs. C'est précisément l'arbitrage qu'on ne peut pas faire aujourd'hui.
        - `throttled` — registre `vcgencmd get_throttled`, documenté par la fondation. Il tranche une question que la température ne tranche pas : **l'alimentation a-t-elle décroché ?** Un bit de sous-tension pendant un arrêt de charge signifierait que ce n'est pas le chargeur qui renonce mais l'amont qui ne suit plus — deux pannes opposées, aujourd'hui indiscernables. Registre documenté : on ne devine aucune sémantique, contrairement au registre `0x2d` du HAT (TICKET-128).
      - Visible sur le tableau de bord, troisième cadre sous tension et courant — **même axe de temps**, c'est la superposition qui sert. Pas de double axe : le fichier documente pourquoi (le courant écrase tout).
      - ⚠️ **Ce ticket reste ouvert.** On n'a rien corrigé, on s'est seulement donné les moyens de conclure. Il faut maintenant **une nuit branché** avec un épisode capturé.
      - 🔗 **À croiser avec TICKET-137** : `cycles_recorded: 2` et `model_confidence: "low"`. Cette journée de charge fournit un cycle de plus vers les 3-4 nécessaires à la recalibration de la table. Si le plateau est réel, il change aussi la capacité utile retenue pour le calcul d'autonomie (9 560 mAh envisagés).

- [ ] TICKET-122 — bug/infra — MPD se fige indéfiniment quand le réseau disparaît pendant une webradio (2026-08-05)
      - **Symptôme** : plus aucune lecture possible, ni podcast ni webradio. `mpc status` → `MPD error: Invalid argument`, `radio.php?action=status` → `MPD connection failed: Resource temporarily unavailable`. Pourtant `systemctl status mpd` affiche `active (running)` **depuis plus de 24 h, sans un seul crash au journal**.
      - **Déclencheur** : Thomas est parti plusieurs heures avec son téléphone, alors que le Pi était sur son partage de connexion et jouait une webradio.
      - 🔍 **Diagnostic complet pris pendant la panne** (ne pas refaire les mesures, elles sont ici) :
        - `ps` : `TIME` figé à `00:02:53` sur 10 s → **zéro CPU consommé**, le processus attend, il ne boucle pas.
        - `ss -tnp` : `ESTAB 0 0 10.152.145.165:41772 → 3.175.86.2:443 users:(("mpd",pid=1030,fd=16))` — une socket HTTPS vers le CDN de la webradio, files d'attente vides, toujours `ESTABLISHED`.
        - `ss -tnpo` : **aucun champ `timer:`** → pas de sonde keepalive, pas de retransmission. Le noyau ne détectera jamais le pair mort ; la socket survivrait jusqu'au reboot.
        - `ss -lnp` : `u_str LISTEN 0 0 /run/mpd/socket` (backlog 0) et `tcp LISTEN 1 5 *:6600` — **une connexion terminée attend d'être acceptée, personne ne la ramasse**. D'où le `EAGAIN` côté clients.
        - Piles noyau (`/proc/<pid>/task/*/stack`) : thread principal `mpd` en **`futex_wait`**, thread `io` en **`io_cqring_wait`**, threads `player` / `decoder:faad` / `output:*` tous en `futex_wait`. Seul `rtio` est normalement parqué en `epoll_wait`.
        - `dmesg` : **aucun événement USB depuis le boot** → le DAC KT USB Audio est hors de cause. `/dev/snd/pcmC2D0p` (HiFiBerry) toujours ouvert par MPD. Les deux `.bin` alsaequal font 840 octets — ce n'est **pas** l'incident `mpd.socket` de §6.4.1.
      - **Cause racine** : le partage de connexion a disparu **sans fermeture propre de la liaison TCP** (ni `FIN` ni `RST` — l'autre bout n'a jamais su). La socket devient un trou noir. La lecture io_uring engagée dessus ne se termine jamais, le thread `io` reste parqué **en tenant le verrou du flux**, et tout le démon s'empile derrière lui jusqu'au thread principal, qui n'accepte donc plus aucune connexion.
      - **C'est une limite de MPD, pas du montage** : le plugin d'entrée `curl` n'a de délai de garde que sur la connexion *initiale*, aucun sur un flux qui stagne. Sur un appareil nomade, ça se reproduira.
      - ❌ **Piste écartée — faire mourir la socket au niveau noyau.** Ce serait le correctif le plus propre (MPD verrait une erreur de flux et s'en remettrait seul, sans redémarrage), mais c'est **impossible ici** : MPD ne fait que *lire* ce flux, il n'émet rien, donc il n'y a aucune retransmission à expirer via `tcp_retries2` ; et libcurl n'arme pas `SO_KEEPALIVE` par défaut, MPD n'exposant aucun réglage pour le faire. D'où l'absence de `timer:` dans `ss -tnpo`. Le noyau est aveugle par construction sur une socket purement réceptrice et inactive.
      - 🛠️ **Correctif implémenté le 2026-08-05 — `scripts/mpd_watchdog.py` + `.service`** :
        - **Guérir** : sonde `/run/mpd/socket` (le même transport que `radio.php`, cf. `fsockopen('unix:///run/mpd/socket', …)`) toutes les 30 s avec un délai de garde de 3 s. Sur MPD figé, la sonde échoue en **0,08 s** avec `EAGAIN` — mesuré. Après **3 échecs consécutifs** (~90 s de panne confirmée), déclenche la récupération.
        - ⚠️ **La séquence §6.4.1 telle quelle NE MARCHE PAS sur un MPD figé** (appris en production le 2026-08-05, deux corrections successives) :
          1. `systemctl stop mpd.service` **expire**. systemd envoie `SIGTERM`, mais le thread principal dort sur un futex et ne le traitera jamais ; systemd attend tout son `TimeoutStopSec` (90 s) avant d'escalader. Pire, le job d'arrêt reste en file et **tous les ordres suivants sur l'unité expirent derrière lui** — c'est pour ça que le `start mpd.socket` échouait aussi. ➜ Aller **directement au `systemctl kill --signal=SIGKILL mpd.service`**.
          2. Ne **pas** attendre ensuite que `mpd.service` devienne inactif : il est **activé par socket**, donc systemd le relance à la première connexion. Mesuré : `is-active` répondait déjà `active` 3 s après le `SIGKILL`. Une attente sur l'inactivité échouerait toujours. ➜ **Sonder directement**, c'est le seul juge valable. La remise à zéro du socket (`stop` → `reset-failed` → `start mpd.socket`) n'est tentée qu'en second recours, si le `SIGKILL` n'a pas suffi.
          - Coût accepté du `SIGKILL` : l'état de lecture MPD n'est pas sauvegardé. Sans conséquence ici — `play_tracker.py` est la source de vérité du suivi d'écoute, et `restore_paused` gère la reprise au démarrage.
        - **Prévenir** : si MPD répond, joue un flux `http(s)` **et** qu'il n'y a plus de route par défaut pendant 2 sondes (~60 s), envoie un `stop` propre avant que MPD ne se fige dessus. Un podcast **local n'est jamais interrompu** — Hechicero doit marcher hors réseau.
        - **Garde-fous** (c'est l'enceinte d'un enfant, un chien de garde nerveux ferait plus de mal que la panne) : plafond de **3 récupérations par heure**, au-delà duquel on journalise sans insister — mieux vaut une panne visible qu'une boucle de redémarrages qui masque la cause. Journal dans `data/mpd_watchdog.log` (rotation intégrée).
        - Détection de connectivité par **absence de route par défaut** : instantané, aucune I/O réseau, donc le chien de garde ne peut pas se bloquer lui-même. Limite assumée : un point d'accès présent mais sans Internet garde sa route — non couvert par la prévention, le volet « guérir » reste le filet.
        - Durcissement au modèle TICKET-011 **corrigé par la leçon TICKET-120** : `ReadWritePaths=…/data` uniquement, **aucune écriture dans le dépôt**. Pas de `Requires=mpd.service` — le chien de garde doit survivre à un MPD arrêté, c'est là qu'il sert.
      - 🐛 **Défaut trouvé grâce au chien de garde, avant sa mise en service — `Requires=mpd.service`.** Trois unités le portaient : `buttons_daemon`, `play_tracker` et `audio_eq_apply`. `Requires=` **propage l'arrêt** : chaque fois que le chien de garde aurait tué MPD pour le réparer, systemd aurait éteint les boutons physiques et arrêté définitivement le suivi d'écoute. Constaté en direct (« les boutons ne fonctionnent pas » juste après le premier `SIGKILL` manuel). `play_tracker` était le plus vicieux : sa disparition est silencieuse, on aurait perdu des semaines de statistiques sans rien voir. ➜ Les trois passent en **`Wants=`** (ordonnancement conservé, propagation d'arrêt supprimée). Vérifié : après `systemctl kill -s KILL mpd.service`, les deux services restent `active` et MPD revient seul par activation de socket.
      - 📌 **C'est le deuxième défaut de conception hérité de TICKET-011 en deux jours**, après le tube lgpio de TICKET-120. Le durcissement de juillet a été appliqué en recopiant un modèle d'unité d'un service à l'autre sans vérifier ce que chaque directive impliquait. Ce n'est plus une hypothèse mais un motif confirmé deux fois — voir TICKET-121.
      - 🛠️ **`scripts/smoke_test.sh` corrigé** : son test MPD passait par `mpc`, qui **ne renvoie pas d'erreur quand MPD est figé — il attend**. Le smoke test se serait figé avec lui sans rien rapporter, ce qui explique qu'un MPD bloqué ait pu passer 24 h inaperçu. Il utilise désormais `mpd_watchdog.py --probe` sous `timeout`, et vérifie au passage que le chien de garde tourne.
      - ⏳ **Reste** : installer le service, puis valider en conditions réelles — couper le partage de connexion pendant une webradio et vérifier dans `data/mpd_watchdog.log` que l'arrêt préventif se déclenche avant tout blocage.
      - 🧹 Détail sans rapport relevé dans `dmesg` : `/etc/systemd/system/audio_eq_apply.service is marked executable` → `sudo chmod 644`.

- [ ] TICKET-058 — feature/UX — Série podcast "Décisions Prises" + easter egg
      - Première découverte : 3 taps sur "Hechicero" à l'écran d'accueil → déverrouille + lance l'épisode 0 automatiquement
      - Accès ensuite : menu secret séparé (PAS fusionné au catalogue normal) — geste d'accès plus simple qu'au premier déverrouillage (proposition à valider : simple clic sur "Hechicero")
      - Épisode 0 ne se relance pas auto à chaque entrée dans le menu — devient un épisode normal de la liste après sa 1ère lecture
      - Hints progressifs : hint 1 vague (après X jours), hint 2 explicite (après ~1h si pas trouvé)
      - Hints jamais pendant la lecture, one-shot, disparus après découverte
      - 8 épisodes planifiés (épisode 0 d'ouverture + 7) — scripts en cours dans `docs/55-PODCAST_SERIE_DECISIONS.md`
      - Ton : léger mais sérieux (blagues assumées, sans exclure le sérieux)
      - Production : voix papa + voix IA (Descript/ElevenLabs)

---

# ✔️ Terminé

**136 tickets clos**, du plus récent au plus ancien. Le détail et les post-mortems
sont dans [`91-ARCHIVE-TICKETS.md`](91-ARCHIVE-TICKETS.md) ; les pièges à ne pas rejouer
dans [`75-NON_REGRESSION.md`](75-NON_REGRESSION.md).

| # | Sujet |
|---|---|
| 161 | Mode distant : piloter et montrer l'IHM depuis un PC ou un téléphone |
| 145 | Activer ou désactiver une webradio, comme un podcast |
| 144 | Après l'arrêt de l'OS, rien ne protège les cellules |
| 143 | `recalibrer_table_batterie.py` produit une table absurde |
| 142 | Comptage coulométrique ancré au-dessus du plateau |
| 141 | L'enregistreur devient aveugle pendant les plateaux, et ignore le courant |
| 139 | Charge « arrêtée » à 60 % : signal non lissé, pas un plateau |
| 137 | Table tension→pourcentage mesurée sur les cellules réelles + compensation d'affaissement |
| 138 | Deux minuteries de veille désaccordées : dalle allumée, page noire pendant 9 minutes |
| 136 | Le bandeau batterie affichait 50 jours de données figées |
| 135 | Registre de non-régression + gardien automatique |
| 134 | Test de décharge profonde : jusqu'où descendre avant que le Pi décroche |
| 133 | Détection charge/décharge par le signe du courant, et cycles faussés par l'arrêt d'ur… |
| 132 | `buttons_daemon` journalise un avertissement à chaque appui play/pause |
| 131 | Les épisodes des « Explorateurs de l'Univers » s'affichaient à l'envers |
| 130 | Neuf podcasts ont disparu de la config, en silence, pendant deux semaines |
| 129 | PHP tourne en UTC alors que le reste du projet écrit en heure locale |
| 128 | « Coupure matérielle » du HAT : la fonction faisait l'INVERSE de ce qu'elle annonçait |
| 127 | Écran noir figé : la page cesse d'exécuter du JavaScript |
| 126 | Remise à zéro des mesures batterie après remplacement des cellules |
| 125 | Le périphérique ALSA par défaut est référencé par numéro de carte |
| 124 | Gain général du casque, séparé de la courbe d'égalisation |
| 123 | L'écran ne s'éteint plus après un réveil non tactile |
| 121 | Auditer les 8 services durcis : fichiers de travail hors `ReadWritePaths` |
| 120 | Boutons physiques HS : lgpio ne pouvait plus créer son tube dans `scripts/` |
| 119 | Écran technique caché, ouvert par combinaison de boutons physiques |
| 118 | Remise au propre du dépôt et de la documentation |
| 117 | Nettoyage fichiers morts dans le dépôt (renuméroté depuis TICKET-090 le 2026-08-04, e… |
| 116 | Gain casque trop faible en écoute nomade (voiture) |
| 115 | Écran noir intermittent : réveil fiable de la dalle |
| 114 | Rafraîchissement automatique du catalogue dans le lecteur |
| 113 | Refonte navigation admin en « bureau » d'icônes façon iPhone |
| 112 | Écran « Chambre » : contrôle domotique (Legrand/Netatmo via passerelle VM) depuis l'I… |
| 111 | Ventilateur GPIO/PWM pour dissipation thermique |
| 110 | Roaming automatique multi-AP (box + répéteur Free) |
| 109 | Coupures Wi-Fi récurrentes + signal anormalement faible à 30cm de la Freebox |
| 108 | Clic sur un épisode joue un épisode d'un autre podcast |
| 107 | Ingestion RSS : conserver les épisodes qui sortent du flux (surtout "Les Odyssées") |
| 106 | Objet git corrompu dans `~/hechicero` (`git log`/`git fsck` cassés) |
| 105 | Synchronisation admin en échec : "Permission denied" sur meta.json.tmp, plante toute… |
| 104 | Podcast TINA : images identiques, ordre incohérent, navigation bloquée en fin de saison |
| 103 | Coupure du flux webradio après une pause/reprise |
| 102 | Écran de veille et coupure d'écran cassés après l'intégration hardware finale |
| 101 | Finalisation boutons physiques : mapping GPIO ↔ bouton + service systemd définitif |
| 100 | Radios et podcasts non instantanés sur le lecteur |
| 099 | acast 403 Forbidden : User-Agent manquant dans downloader.py |
| 098 | Screensaver ne s'activait pas sur le kiosk Pi |
| 097 | Extinction écran non fonctionnelle sur Pi 5 + labwc |
| 096 | Hechicero s'éteignait au débranchement du chargeur |
| 095 | Vérifier courant max USB-C à réception |
| 094 | Trancher format switch général batterie (fente 25×8mm) |
| 093 | Trouver LED témoin alimentation ∅6mm |
| 092 | Trouver prise USB-A panel mount clavier de secours |
| 091 | Choisir méthode interface GPIO boutons-poussoirs |
| 090 | 51 micro-cycles factices + autonomie 12h (réelle 1.5–3h) |
| 089a | `battery_watchdog.py` : errno 121 code mort ⚠️ |
| 089b | Écran ne s'éteint pas malgré l'option activée en admin ⚠️ |
| 088a | `play_tracker.py` n'écrivait pas `listened_s` à la fermeture ⚠️ |
| 088b | `listened_s` corrompu → épisodes à 56071 % de complétion ⚠️ |
| 087 | Limiteur d'exposition sonore |
| 086 | Déduplication tracking JS vs play_tracker |
| 085 | Sauvegarde de la carte SD (ghost durci, manuel uniquement) |
| 084 | Modèle d'estimation d'autonomie (affinement progressif) |
| 083 | Arrêt propre sur batterie critique |
| 082 | Affichage autonomie + alertes 30/10 min IHM enfant |
| 081 | Dashboard alimentation parent (`web/admin/battery_dashboard.php`) |
| 080 | Service de collecte batterie (`scripts/battery_tracker.py`) |
| 079 | Mode Noël (décembre uniquement) |
| 079bis | Mode Anniversaire (20 novembre uniquement) |
| 078 | Police Great Vibes cassée (woff2 4.5KB → TTF 445KB) |
| 077 | Écran de veille thémé Great Vibes (retro/modern/classic × horloge) |
| 076 | Écran de démarrage Plymouth personnalisé (Great Vibes or) |
| 075 | (fusionné avec TICKET-076) |
| 074 | Screensaver : refonte complète 6 modes Great Vibes |
| 073 | Chime race condition → déplacé dans `kiosk.sh` |
| 072 | Mini-lecteur affiche radio au lieu du podcast en cours |
| 071 | Contrôle parental : grille horaire + verrou langue |
| 070 | Dashboard enrichi (funnel, heatmap, streak, top épisodes rejoués) |
| 069 | Enchainement automatique des épisodes |
| 068 | Typo ID podcast `bestiolesossiles` (manque le 'f') |
| 067 | Robustesse logs ingest |
| 066 | SSL proxycast.radiofrance.fr |
| 065 | Permissions Pi + cron nocturne |
| 064 | Cover podcast téléchargée automatiquement à l'ingest |
| 063 | Barres de progression synchronisation |
| 062 | Ajout 11 podcasts FR + 3 podcasts ES |
| 061 | Saison 2 Professeur Caillou |
| 060 | Webradio en premier dans la grille |
| 059 | Durée des épisodes via ffprobe |
| 057 | Démarrage rapide de l'IHM enfant |
| 056 | R&D — Exploration client lourd natif (PyQt5/Kivy) — décision projet 2.0 |
| 055 | Statistiques d'écoute + dashboard parent |
| 054 | Jaquettes par épisode dans `data.json` |
| 053 | Grille 2 colonnes + scroll tactile |
| 052 | Barre de statut : heure + batterie |
| 051 | Affichage batterie dans la barre de statut |
| 050 | Refonte visuelle IHM enfant (5 écrans, polish) |
| 049 | Images podcasts téléchargées automatiquement à l'ingest |
| 048 | Script de vérification d'intégrité audio/images/data.json |
| 047 | UX — Défilement automatique (carrousel) arrêtable par l'enfant |
| 046 | Favoris (cœur) accessibles rapidement |
| 045 | Taille des jaquettes ≥ 300×300 px |
| 044 | Flèches épisode suivant / précédent |
| 043 | Reprise automatique de la position de lecture |
| 042 | Barre de progression + scrubbing tactile |
| 041 | Appui sur image = pause/lecture |
| 040 | `app.js` supprimé (code mort) |
| 039 | Démarrage automatique du lecteur (mode kiosque) |
| 038 | Bouton physique RUN pour démarrage du Raspberry Pi 5 |
| 037 | UX — Animations simples (fade/slide) dans l'IHM enfant |
| 036 | Mode "grands boutons" optimisé tactile |
| 035 | Mise à jour des documents essentiels |
| 034 | Activation du volume logiciel MPD |
| 033 | Installation écran tactile + tests IHM |
| 032 | Installation Raspberry Pi OS avec bureau |
| 031 | Sortie casque avec bouton physique de bascule HP/casque |
| 030 | Égaliseur audio paramétrable |
| 029 | Quotas stockage (`max_episodes`) |
| 028 | Nettoyage et finalisation du lecteur |
| 027 | Ingestion nocturne (cron 3h, `umask 002`) |
| 026 | Génération automatique de `data.json` |
| 025 | Ingestion RSS (Radio France) |
| 024 | Lecture Webradio |
| 023 | Son de démarrage (chime) |
| 022 | Lecteur embarqué IHM enfant (`web/lecteur/index.html`) |
| 017 | Export Prometheus (métriques batterie/écoute) |
| 014 | Procédure de mise à jour documentée |
| 012 | Tests unitaires ingestion RSS |
| 011 | Durcir unités systemd (`ProtectSystem`, `NoNewPrivileges`) |
| 010 | Rotation logs |
| 008 | Endpoint `/health` (monitoring externe) |
| 007 | Interface configuration `podcasts.json` (via admin) |
| 005 | Interface d'administration complète (`web/index.php`) |
| 004 | Gestion multi-podcasts FR/ES |
| 003 | HiFiBerry Amp4 + MPD opérationnel |
| 002 | Monitoring batterie (INA219 + service systemd) |
| 001 | Structure projet + liens Apache |

# 🧩 Notes

## Collisions de numéros de ticket

Quatre paires ont partagé un numéro. Les tickets **clos ne sont jamais
renumérotés** — leur numéro vit dans l'historique git — ils sont donc
étiquetés `a`/`b`. Seuls les tickets encore vivants ont été renumérotés :

| Numéro | Sort |
|---|---|
| 090 → 117 | renuméroté le 2026-08-04 |
| 123 → 135 | renuméroté le 2026-08-17 ; le bug d'écran **garde 123**, il est cité dans du code vivant |
| 088a / 088b | étiquetés le 2026-08-21, tous deux clos |
| 089a / 089b | étiquetés le 2026-08-21, tous deux clos |

⚠️ **Collision de numéro résolue le 2026-08-17** : `TICKET-123` désignait **deux**
tickets différents — le bug d'écran (corrigé ce jour) et le registre de
non-régression (clos le 2026-08-05). Le bug d'écran **garde le 123**, parce qu'il
est référencé dans du code vivant (`buttons_daemon.py`, `smoke_test.sh`,
`75-NON_REGRESSION.md`). Le registre devient **TICKET-135**. Même remède que la
collision TICKET-090 → TICKET-117 du 2026-08-04.

<details>
<summary>Historique des mises à jour antérieures</summary>

> **2026-08-05** — TICKET-135 (ex-123) : registre de non-régression, 11 zones à risque + gardien. TICKET-122 : chien de garde MPD implémenté.
> **2026-08-04** — TICKET-120 : boutons physiques réparés (lgpio ne pouvait plus créer son tube depuis le durcissement TICKET-011, panne latente depuis le 2026-07-19). Ouverture de TICKET-121 et TICKET-119. TICKET-114 et TICKET-115 livrés et clos. Remise au propre du dépôt (TICKET-118) : fuite de prénom neutralisée, fichiers morts supprimés, `.gitignore` durci, collision TICKET-090 → TICKET-117.
> **2026-07-24** — TICKET-113 (bureau d'icônes admin) livré et clos ; TICKET-112 domotique validé en production.

</details>

- Repo public : aucun prénom personnel dans les fichiers versionnés (voir `15-INVARIANTS.md` §6.4)
- Prénoms réels autorisés uniquement dans `private/` (exclu du repo)
- Les tickets hardware (031, 038) sont isolés pour éviter les régressions logiciel
