# Historique des versions — Station Live F4GOP

## Version 0.2.0 — première version publique, mise à jour automatique (F4GOP)

- **Publication sur GitHub** et **mise à jour automatique**, avec le même système que TxPix. Au démarrage, Station Live regarde s'il existe une nouvelle version, puis la propose dans un bandeau (Nouveautés, Mettre à jour, Ignorer cette version, Plus tard). La mise à jour se télécharge, son empreinte SHA-256 est vérifiée, puis un petit script attend la fermeture de Station Live, remplace le dossier du programme et le relance. **Jamais pendant un direct** : la mise à jour attend la fin.
- Réglages → Station : case « Vérifier les mises à jour au démarrage » et bouton « Vérifier maintenant ».
- **Programme Windows comme TxPix** : le dossier StationLive_F4GOP (StationLive_F4GOP.exe et _internal) est publié dans **StationLive_F4GOP_Windows.zip**. Il démarre vite, et **Hamlib 4.7.2** (rigctld) est intégré.
- **PortAudio sans WDM-KS**, comme TxPix, pour éviter un plantage au démarrage avec certains pilotes audio (FlexRadio DAX). Un autre `portaudio.dll` laissé dans le PATH par un autre programme est ignoré.
- Autotest et essais (postes de toutes marques, mise à jour) avant chaque publication.

## Version 0.1.17 — tous les postes Hamlib, comme TxPix

- Liste des **308 postes de Hamlib 4.7.2** (71 fabricants), la même que TxPix.
- Méthode directe pour Kenwood, Elecraft, Flex, Yaesu, Icom et Xiegu. Pour tous les autres postes, **rigctld est lancé automatiquement**. Case « Passer par Hamlib » pour forcer Hamlib.

## Version 0.1.16 — CAT toutes marques

- Lecture CAT Elecraft, FlexRadio, Yaesu (récents et FT-817/857/897), Icom et Xiegu (CI-V), Hamlib et flrig.

## Version 0.1.15 — liste complète des ports COM

- Ports présents en tête (✓ avec description), puis COM1 à COM99. Bouton « Actualiser ».

## Version 0.1.14 — couleurs de l'indicatif et du locator

## Version 0.1.13 — diaporama en plein écran quand les caméras sont désactivées (avec fondu)

## Version 0.1.12 — météo et images placées à la souris dans l'aperçu (molette : taille)

## Version 0.1.11 — météo (Open-Meteo), image fixe, diaporama, écran de pause

## Version 0.1.10 — thème « Système » fidèle aux couleurs de Windows

## Version 0.1.9 — deux caméras en même temps (côte à côte, incrustation, inverser)

## Version 0.1.8 — boutons des caméras, réglages par défaut de la station F4GOP

## Version 0.1.7 — textes toujours lisibles quel que soit le fond

## Version 0.1.6 — onglet Apparence (thèmes, néon style TxPix, couleur de la fréquence)

## Version 0.1.5 — vumètre multi-échelles style Kenwood (S, PO, SWR, COMP, ALC)

## Version 0.1.4 — vumètre à aiguille dans la case Postes

## Version 0.1.3 — redémarrage propre après les réglages, journal de plantage crash.log

## Version 0.1.2 — compatible FFmpeg 9, essai à blanc avant chaque direct

## Version 0.1.1 — FFmpeg trouvé automatiquement (winget)

## Version 0.1.0 — première version : diffusion vers Twitch sans OBS
