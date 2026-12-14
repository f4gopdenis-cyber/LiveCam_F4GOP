# Logiciels tiers utilisés par Station Live F4GOP

| Logiciel | Licence | Rôle |
|---|---|---|
| [Hamlib](https://github.com/Hamlib/Hamlib) 4.7.2 (rigctld et ses DLL, intégrés à l'exe) | LGPL 2.1 | commande CAT des postes non gérés en direct |
| [PySide6 / Qt](https://www.qt.io/qt-for-python) | LGPL 3 | fenêtres |
| [OpenCV](https://opencv.org) | Apache 2.0 | caméras, composition de l'image |
| [NumPy](https://numpy.org) | BSD | calculs d'image et de son |
| [mss](https://github.com/BoboTiG/python-mss) | MIT | capture de l'écran |
| [sounddevice / PortAudio](https://python-sounddevice.readthedocs.io) | MIT | capture du son |
| [pySerial](https://github.com/pyserial/pyserial) | BSD | ports COM |
| [certifi](https://github.com/certifi/python-certifi) | MPL 2.0 | certificats HTTPS (mise à jour, météo) |
| [Open-Meteo](https://open-meteo.com) | CC BY 4.0 (données) | météo |

**FFmpeg n'est pas fourni** avec Station Live (licence GPL) : installez-le avec `winget install Gyan.FFmpeg`.
Le code source de Hamlib est disponible sur https://github.com/Hamlib/Hamlib.
