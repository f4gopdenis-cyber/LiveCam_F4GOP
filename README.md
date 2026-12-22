<p align="center"><img src="docs/logo.png" width="260" alt="LiveCam F4GOP"></p>

# LiveCam F4GOP

*[English version](README.en.md)*

## ⬇️ Télécharger la dernière version

[![Dernière version](https://img.shields.io/github/v/release/f4gopdenis-cyber/LiveCam_F4GOP?label=derni%C3%A8re%20version&color=2ea44f)](https://github.com/f4gopdenis-cyber/LiveCam_F4GOP/releases/latest)

| Ton PC | Lien direct (toujours la dernière version) |
|---|---|
| **Windows 10 / 11** (64 bits) | **[LiveCam_F4GOP_Windows.zip](https://github.com/f4gopdenis-cyber/LiveCam_F4GOP/releases/latest/download/LiveCam_F4GOP_Windows.zip)** |
| **Windows 7 / 8 / 8.1** (64 bits) | **[LiveCam_F4GOP_Win7.zip](https://github.com/f4gopdenis-cyber/LiveCam_F4GOP/releases/latest/download/LiveCam_F4GOP_Win7.zip)** |
| **Linux** (64 bits) | **[LiveCam_F4GOP_Linux.tar.gz](https://github.com/f4gopdenis-cyber/LiveCam_F4GOP/releases/latest/download/LiveCam_F4GOP_Linux.tar.gz)** |

FFmpeg et Hamlib sont fournis : décompresse, lance **LiveCam_F4GOP.exe**, c'est tout. Ensuite, LiveCam se met à jour tout seul (bandeau orange au démarrage). Quoi de neuf ? → [CHANGELOG](CHANGELOG.md) · toutes les versions : [Releases](https://github.com/f4gopdenis-cyber/LiveCam_F4GOP/releases)

Diffusion en direct de la station radio vers **Twitch**, **sans OBS**, dans un seul programme :

- caméras de tous types : webcam USB, carte de capture, caméra IP/Wi-Fi (RTSP ou HTTP), caméra virtuelle ; deux caméras à la fois (côte à côte ou en incrustation, déplaçable à la souris)
- capture de l'écran du PC, en entier ou une zone (cascade de WSJT-X ou d'un SDR…)
- bandeau de **1 à 3 postes** lus par CAT (fréquence, mode, S-mètre, **ON AIR**) : **Kenwood, Elecraft, FlexRadio, Yaesu (récents et FT-817/857/897), Icom, Xiegu**, et tous les autres via **Hamlib (rigctld)** ou **flrig**
- son des postes (carte son USB) et micro, avec vumètre, volume et coupure
- **bandeau de texte défilant** : jusqu'à 5 messages, chacun dans sa couleur (fond, opacité, taille, vitesse réglables)
- **réactions animées** : un clic fait monter une émoticône animée sur l'image (sourire, rire, clin d'œil, cœur, pouce, étoile, 73)
- **décodeur morse (CW)** : le morse reçu par un poste s'écrit tout seul sur la vidéo
- encodage automatique : NVENC, AMF, QuickSync, ou x264 sur le processeur
- reconnexion automatique si la connexion est coupée
- **langues : français, English, Deutsch, Español, Italiano** (Réglages → Station → Langue ; par défaut, celle du système)

📘 **[Guide d'installation en PDF](docs/LiveCam_F4GOP_Installation_FR.pdf)** — aussi livré avec le programme (bouton **Guide (PDF)**).

## Présentation en images

**Caméra plein écran, deuxième caméra en incrustation, image QSL, météo et bandeau des deux postes lus par CAT :**

![LiveCam : caméra plein écran avec incrustation](docs/images/principal_incrustation.jpg)

**Décodeur morse (CW)** — le bouton **CW** décode le morse reçu par un poste et écrit le texte sur la vidéo : les spectateurs lisent le QSO en direct. La note et la vitesse sont trouvées toutes seules, et un squelch réglable évite les lettres sur le bruit.

En **bande sur toute la largeur**, avec le spectre au-dessus du texte et la vitesse en mots/minute (WPM) :

![LiveCam : texte morse décodé en bande sur la vidéo, avec le spectre](docs/images/presentation_morse_bande.jpg)

Ou avec **la fenêtre du décodeur elle-même** sur la vidéo (poste écouté, note, filtre, spectre, signal, squelch et texte) :

![LiveCam : fenêtre du décodeur morse sur la vidéo](docs/images/presentation_morse_fenetre.jpg)

**Ma carte QSL** — le bouton **QSL** fabrique une carte de 14 x 9 cm avec l'image de la caméra ou une image importée. La date, l'heure UTC, la fréquence et le mode viennent du poste ; la carte s'enregistre en image ou en PDF à imprimer :

![LiveCam : fenêtre « Ma carte QSL » avec une image importée](docs/images/fr_qsl_importee.jpg)

**Écran du PC et caméras côte à côte** (par exemple la fenêtre de HFImage, TxPix ou WSJT-X) :

![LiveCam : écran et caméras côte à côte](docs/images/principal_cote_a_cote.jpg)

**Les deux caméras côte à côte :**

![LiveCam : deux caméras côte à côte](docs/images/principal_deux_cameras.jpg)

**Les réglages** — postes de toutes marques (liste Hamlib), et connexion à Twitch en un clic :

| Postes | Twitch |
|---|---|
| ![Réglages des postes](docs/images/fr_reglages_postes.png) | ![Réglages Twitch](docs/images/fr_reglages_twitch.png) |

![Se connecter à Twitch](docs/images/fr_twitch_cle.png)

Auteur : Denis F4GOP — f4gop.denis@gmail.com — Licence MIT

---

## 1. Avant tout : le pilote de la carte graphique

Si Windows affiche **« Carte de base Microsoft »** dans le Gestionnaire de périphériques, le pilote graphique n'est pas installé. L'encodage se fait alors uniquement sur le processeur. Installe le pilote (Windows Update → Mises à jour facultatives, ou le site d'Intel, AMD ou NVIDIA). Le programme détecte ensuite tout seul l'encodeur de la carte.

## 2. Installation et mises à jour

1. Télécharge **[LiveCam_F4GOP_Windows.zip](https://github.com/f4gopdenis-cyber/LiveCam_F4GOP/releases/latest/download/LiveCam_F4GOP_Windows.zip)** (la dernière version), décompresse-le (clic droit → *Extraire tout…*, par exemple dans Documents), puis lance **LiveCam_F4GOP.exe** dans le dossier LiveCam_F4GOP. **FFmpeg et Hamlib sont fournis** : rien d'autre à installer. Garde le dossier en entier, avec `_internal`.
2. Si Windows affiche « Windows a protégé votre ordinateur » : *Informations complémentaires* → *Exécuter quand même*.
3. **Mises à jour automatiques** : au démarrage, LiveCam propose les nouvelles versions dans un bandeau orange (*Mettre à jour* télécharge, vérifie, puis remplace le dossier du programme après sa fermeture et le relance, comme TxPix). Jamais pendant un direct. Réglages → Station : *Vérifier les mises à jour au démarrage* et *Vérifier maintenant*.

### Sous Windows 7, 8 ou 8.1 (64 bits)

Télécharge **LiveCam_F4GOP_Win7.zip** (ajouté quelques minutes après les autres fichiers de la version) et fais comme ci-dessus. FFmpeg est fourni dans le zip : rien d'autre à installer. Sur un vieux PC, préfère un débit et une résolution modestes (720p, 2500 kb/s).

### Sous Linux (Ubuntu 22.04 et plus, Debian 12, Linux Mint 21 et plus — PC 64 bits)

1. Installe une fois ce qu'il faut :
   `sudo apt install ffmpeg libhamlib-utils libportaudio2 libxcb-cursor0`
2. Télécharge **LiveCam_F4GOP_Linux.tar.gz**, décompresse-le dans ton dossier personnel, puis lance **LiveCam_F4GOP** dans le dossier LiveCam_F4GOP.
3. Pour l'avoir dans le menu des applications et sur le bureau : `./installer_raccourci.sh` dans ce dossier.
4. Pour le CAT : `sudo usermod -aG dialout $USER`, puis ferme et rouvre la session. Les ports s'appellent `/dev/ttyUSB0`, `/dev/ttyACM0`…
5. Caméras : webcams USB (V4L2), proposées par leur nom. La capture d'écran fonctionne sous X11 ; sous Wayland elle peut rester noire (choisir « Ubuntu sur Xorg » à la connexion).
6. Les mises à jour se font aussi par le bandeau orange.

Depuis les sources : `pip install -r requirements.txt`, puis `python station_live.py`. Pour fabriquer l'exe soi-même : `build_exe.bat`.

## 3. Premier essai sans radio

**Réglages → Station** : coche « Postes simulés ».
**Réglages → Caméras** : mets `test` comme source. Une mire s'affiche dans l'aperçu.

## 4. Réglages

| Onglet | Quoi faire |
|---|---|
| **Postes** | Jusqu'à 3 postes (un onglet chacun). **Marque** et **Modèle** du poste (la vitesse, l'adresse CI-V Icom/Xiegu et l'échelle du S-mètre se remplissent toutes seules), port COM et vitesse : les ports présents sont en tête de liste (✓ avec leur description), puis COM1 à COM99. Décoche un poste inutilisé. |
| **Caméras** | 2 caméras. Choisis la source dans la liste, ou tape l'adresse `rtsp://…` d'une caméra IP : LiveCam retient le nom de chaque webcam et la retrouve même si Windows change les numéros. Dans la fenêtre principale, un bouton **ACTIVÉE / désactivée** par caméra. Les deux peuvent être activées : choisis alors **Côte à côte** ou **Incrustation**, et **Inverser** pour les échanger. |
| **Écran** | L'écran à capturer, et une zone si tu ne veux qu'une fenêtre. |
| **Son** | Le son de chaque poste (« USB Audio CODEC ») et le micro. **Retard du son** : à augmenter si les lèvres bougent après la voix (100 ms par défaut). |
| **Apparence** | Thème du programme (Système, Sombre, Clair, Bleu Kenwood, Néon style TxPix, Personnalisé) couleur de la fréquence (dans la fenêtre et/ou dans le direct), et couleurs de l'indicatif et du locator (bandeau et écran de pause). Les textes sont toujours ajustés pour rester lisibles sur le fond. Aperçu immédiat. |
| **Twitch** | **Se connecter à Twitch** (la page de Twitch s'ouvre : identifiant et mot de passe si besoin, puis « Copier » à côté de la clé, LiveCam la remplit tout seul), ou la **clé de stream** collée à la main (Tableau de bord créateur → Paramètres → Stream) ; la résolution, le débit et l'encodeur. |

**Valeurs conseillées sans carte graphique reconnue** : 1280×720, 30 i/s, 4500 kbps, préréglage veryfast.
**Avec NVENC, AMF ou QuickSync** : 1920×1080, 6000 kbps.

### Postes : toutes les marques (liste Hamlib 4.7.2, comme TxPix)

Dans **Réglages → Postes**, choisis la **Marque** puis le **Modèle** parmi les **308 postes** de Hamlib 4.7.2 (71 fabricants). Le programme choisit tout seul la méthode :

- **Méthode directe** (intégrée et testée) : Kenwood TS-990S, TS-890S, TS-590S/SG, TS-2000, TS-480, TS-870S · Elecraft K3/K3S/K4/KX2/KX3 · FlexRadio 6xxx · Yaesu FTDX-101, FTDX-10, FT-710, FT-991, FT-891, FTDX-3000/5000, FT-817/818/857/897 · Icom IC-7300, IC-7610, IC-705, IC-905, IC-9700, IC-7850/7851 et 12 autres · Xiegu G90, X6100, X5105.
- **Hamlib** pour tous les autres : LiveCam **lance lui-même rigctld** avec le bon numéro de modèle, le port COM et la vitesse, puis le ferme en quittant. La case « Passer par Hamlib » force cette méthode pour n'importe quel poste.
- **Autres (serveur déjà lancé)** : si tu utilises déjà ton propre rigctld ou flrig.

`build_exe.bat` installe `rigctld.exe` (Hamlib 4.7.2) dans le dossier `hamlib` du programme : il le copie d'une installation Hamlib existante, sinon le télécharge depuis le GitHub officiel de Hamlib. Tu peux aussi indiquer son chemin en bas de l'onglet Postes.

Le S-mètre de chaque marque a sa propre échelle : les valeurs « brute S9 » et « brute max » sont pré-remplies, à ajuster si l'aiguille ne correspond pas au S-mètre du poste (voir l'option `--debug`).

## 5. Le direct

1. Coche **« Test de bande passante »** pour un premier essai : Twitch reçoit le flux mais ne le diffuse pas.
2. Clique sur **DÉMARRER LE DIRECT**.
3. Surveille la ligne d'état : **vitesse 1.00x** veut dire que tout va bien. En dessous de 1 pendant plusieurs secondes, le PC n'arrive pas à encoder assez vite ou la connexion ne suit pas : baisse la résolution, le débit ou le préréglage.

## 6. Scènes

- **Caméra plein écran**
- **Écran et caméra côte à côte**

Avec les deux caméras activées : côte à côte ou incrustation en « Caméra plein écran », et les deux caméras l'une au-dessus de l'autre à droite de l'écran en « Écran et caméra côte à côte ».

Tu peux changer de scène pendant le direct.

## 7. Météo et images

**Réglages → Météo et images** :
- **Météo** (Open-Meteo, gratuit, sans inscription) : ta ville (bouton *Rechercher*) ou ton locator, l'emplacement, et les informations à afficher (temps, température, vent, pression, humidité). Mise à jour toutes les 15 minutes.
- **Image fixe** : logo, carte QSL, photo… (PNG transparent possible), emplacement, taille et opacité.
- **Diaporama** : fait défiler les images d'un dossier (par exemple tes cartes QSL), toutes les X secondes. **Quand aucune caméra n'est activée**, le diaporama passe en plein écran (images entières, avec un fondu) ; sans diaporama, c'est l'écran « Je reviens dans quelques minutes ».
- **Écran de pause** : ton image en plein écran, ou l'écran « Je reviens dans quelques minutes ».

**Réglages → Bandeau défilant** : jusqu'à 5 messages (par exemple « QRV 20 m FT8 ce soir », « QSL via eQSL »), chacun avec **sa couleur** et une case pour l'afficher ou non. Ils défilent de droite à gauche, séparés par ◆. Réglages : en bas (au-dessus du bandeau des postes) ou en haut de l'image, couleur et opacité du fond, couleur du séparateur, taille du texte, vitesse, gras. Le bouton **Bandeau** de la fenêtre principale l'affiche ou le retire pendant le direct.

Dans la fenêtre principale, les boutons **Météo**, **Image**, **Diapo** et **Pause** affichent ou retirent chaque élément, même pendant le direct.

**Placer à la souris** : dans l'aperçu, fais glisser la météo, l'image ou le diaporama où tu veux. La **molette** au-dessus d'un élément change sa taille ; un **double-clic** le remet à son coin d'origine.

**Zoom de la caméra** : la **molette** au-dessus de l'image de la caméra l'agrandit (jusqu'à 400 %) ou la réduit (jusqu'à 50 %), autour du point visé ; quand elle est agrandie, fais-la **glisser** pour choisir la partie montrée ; quand elle est réduite, fais-la **glisser** pour la placer où tu veux ; un **double-clic** la remet à 100 %. Pour une caméra en incrustation, c'est **Ctrl + molette** (la molette seule change sa taille). Le zoom est gardé pour chaque caméra.

### Ma carte QSL

Bouton **QSL** : fabrique une carte de 14 x 9 cm avec l'image de la caméra ou une image importée. La date, l'heure UTC, la fréquence et le mode viennent du poste ; tape l'indicatif du correspondant et le RST, puis enregistre la carte en image (JPEG, PNG) ou en PDF à imprimer.

## 8. Prochaines étapes

- **Étape 2** : caméra automatique pendant l'émission, son qui suit le poste actif, Twitch et YouTube en même temps, enregistrement sur le disque.
- **Étape 3** : dernier QSO du log, direction de l'antenne (rotor GS-232A).

## 9. Organisation du code

| Fichier | Rôle |
|---|---|
| `station_live.py` | lancement |
| `stationlive/cat.py` | lecture CAT Kenwood (reprise de Station Overlay v1) |
| `stationlive/rigs.py` | toutes les marques : méthodes directes, Hamlib (rigctld) automatique, flrig |
| `stationlive/riglist.py` | liste des postes Hamlib 4.7.2 (la même que TxPix) |
| `stationlive/sources.py` | caméras, écran, mire |
| `stationlive/overlay.py` | bandeau et ON AIR |
| `stationlive/audio.py` | capture et mixage du son |
| `stationlive/core.py` | composition des scènes |
| `stationlive/weather.py` | météo Open-Meteo |
| `stationlive/extras.py` | encadré météo, image fixe, diaporama, écran de pause |
| `stationlive/encoder.py` | FFmpeg, envoi vers Twitch, reconnexion |
| `stationlive/ui.py` | fenêtres |

## 10. En cas de problème

Si le programme se ferme tout seul, la cause est écrite dans **`crash.log`**, dans le dossier des réglages (`%APPDATA%\LiveCamF4GOP\`). Envoie ce fichier à F4GOP.
