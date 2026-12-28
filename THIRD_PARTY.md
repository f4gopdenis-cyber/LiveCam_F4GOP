# Logiciels tiers utilisés par LiveCam F4GOP

| Logiciel | Licence | Rôle |
|---|---|---|
| [Hamlib](https://github.com/Hamlib/Hamlib) 4.7.2 (rigctld et ses DLL, dans le dossier du programme) | LGPL 2.1 | commande CAT des postes non gérés en direct |
| [PySide6 / Qt](https://www.qt.io/qt-for-python) | LGPL 3 | fenêtres |
| [OpenCV](https://opencv.org) | Apache 2.0 | caméras, composition de l'image |
| [NumPy](https://numpy.org) | BSD | calculs d'image et de son |
| [mss](https://github.com/BoboTiG/python-mss) | MIT | capture de l'écran |
| [sounddevice](https://python-sounddevice.readthedocs.io) / [PortAudio](https://github.com/PortAudio/portaudio) 19.7 (fabriqué sans WDM-KS) | MIT | capture du son |
| [pySerial](https://github.com/pyserial/pyserial) | BSD | ports COM |
| [WebView2 Loader](https://www.nuget.org/packages/Microsoft.Web.WebView2) 1.0.4370.26 (`WebView2Loader.dll`, licence à côté) | BSD (Microsoft) | retour Twitch : affiche le lecteur de Twitch avec le moteur d'Edge de Windows |
| [certifi](https://github.com/certifi/python-certifi) | MPL 2.0 | certificats HTTPS (mise à jour, météo) |
| [Open-Meteo](https://open-meteo.com) | CC BY 4.0 (données) | météo |
| [FFmpeg](https://ffmpeg.org) (build « essentials » de [Gyan](https://www.gyan.dev/ffmpeg/builds/), `ffmpeg.exe` dans `_internal`, versions Windows) | GPL 3 | encodage et envoi vers Twitch |

FFmpeg est un programme séparé, lancé par LiveCam ; il est fourni tel quel, sans modification. Son code source est disponible sur https://ffmpeg.org et https://github.com/GyanD/codexffmpeg (lien vers les sources de chaque version).
Le code source de Hamlib est disponible sur https://github.com/Hamlib/Hamlib.
