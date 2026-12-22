<p align="center"><img src="docs/logo.png" width="260" alt="LiveCam F4GOP"></p>

# LiveCam F4GOP

*[Version française](README.md)*

## ⬇️ Download the latest version

[![Latest version](https://img.shields.io/github/v/release/f4gopdenis-cyber/LiveCam_F4GOP?label=latest%20version&color=2ea44f)](https://github.com/f4gopdenis-cyber/LiveCam_F4GOP/releases/latest)

| Your PC | Direct link (always the latest version) |
|---|---|
| **Windows 10 / 11** (64-bit) | **[LiveCam_F4GOP_Windows.zip](https://github.com/f4gopdenis-cyber/LiveCam_F4GOP/releases/latest/download/LiveCam_F4GOP_Windows.zip)** |
| **Windows 7 / 8 / 8.1** (64-bit) | **[LiveCam_F4GOP_Win7.zip](https://github.com/f4gopdenis-cyber/LiveCam_F4GOP/releases/latest/download/LiveCam_F4GOP_Win7.zip)** |
| **Linux** (64-bit) | **[LiveCam_F4GOP_Linux.tar.gz](https://github.com/f4gopdenis-cyber/LiveCam_F4GOP/releases/latest/download/LiveCam_F4GOP_Linux.tar.gz)** |

FFmpeg and Hamlib are included: unzip, run **LiveCam_F4GOP.exe**, that's all. Afterwards LiveCam updates itself (orange banner at startup). What's new? → [CHANGELOG](CHANGELOG.md) · all versions: [Releases](https://github.com/f4gopdenis-cyber/LiveCam_F4GOP/releases)

Live streaming of your radio station to **Twitch**, **without OBS**, in a single program:

- cameras of every kind: USB webcam, capture card, IP/Wi-Fi camera (RTSP or HTTP), virtual camera; two cameras at once (side by side or picture-in-picture, movable with the mouse)
- PC screen capture, whole or an area (WSJT-X or SDR waterfall…)
- banner with **1 to 3 radios** read by CAT (frequency, mode, S-meter, **ON AIR**): **Kenwood, Elecraft, FlexRadio, Yaesu (recent and FT-817/857/897), Icom, Xiegu**, and all the others through **Hamlib (rigctld)** or **flrig**
- radio audio (USB sound card) and microphone, with level meter, volume and mute
- local weather, still image, slideshow and pause screen, all placeable with the mouse
- your own QSL card (QSL button) from the camera image or an imported picture, saved as an image or a printable PDF
- **scrolling text banner**: up to 5 messages, each in its own colour (background, opacity, size and speed adjustable)
- **animated reactions**: one click sends an animated emoticon up the picture (smile, laugh, wink, heart, thumbs up, star, 73)
- **Morse (CW) decoder**: the Morse code received by a radio is written on the video automatically
- automatic encoder choice: NVENC, AMF, QuickSync, or x264 on the processor
- automatic reconnection, automatic updates
- **languages: Français, English, Deutsch, Español, Italiano** (Settings → Station → Language; the system language by default)

Author: Denis F4GOP — f4gop.denis@gmail.com — MIT licence

📘 **[Installation guide (PDF)](docs/LiveCam_F4GOP_Installation_EN.pdf)** — also shipped with the program (**Guide (PDF)** button).

## Screenshots

**Full-screen camera, second camera as picture-in-picture, QSL image, weather and the banner with both radios read by CAT:**

![LiveCam: full-screen camera with picture-in-picture](docs/images/principal_incrustation.jpg)

**Morse (CW) decoder** — the **CW** button decodes the Morse code received by a radio and writes the text on the video, so viewers can read the QSO live. Pitch and speed are found automatically, and an adjustable squelch prevents letters on noise.

As a **full-width strip**, with the spectrum above the text and the speed in words per minute (WPM):

![LiveCam: decoded Morse text in a strip on the video, with the spectrum](docs/images/presentation_morse_bande.jpg)

Or with **the decoder window itself** on the video (radio, pitch, filter, spectrum, signal, squelch and text):

![LiveCam: Morse decoder window on the video](docs/images/presentation_morse_fenetre.jpg)

**My QSL card** — the **QSL** button makes a 14 x 9 cm card from the camera image or an imported picture. The date, UTC time, frequency and mode come from the radio; the card is saved as an image or a printable PDF:

![LiveCam: "My QSL card" window with an imported picture](docs/images/en_qsl_importee.jpg)

**PC screen and cameras side by side** (for example HFImage, TxPix or WSJT-X):

![LiveCam: screen and cameras side by side](docs/images/principal_cote_a_cote.jpg)

**Both cameras side by side:**

![LiveCam: two cameras side by side](docs/images/principal_deux_cameras.jpg)

**Settings** — radios of every brand (Hamlib list), and Twitch login in one click:

| Radios | Twitch |
|---|---|
| ![Radio settings](docs/images/en_reglages_postes.png) | ![Twitch settings](docs/images/en_reglages_twitch.png) |

![Log in to Twitch](docs/images/en_twitch_cle.png)

## Installation

Download from the [latest release](https://github.com/f4gopdenis-cyber/LiveCam_F4GOP/releases/latest):

| File | For |
|---|---|
| **LiveCam_F4GOP_Windows.zip** | Windows 10 and 11 (64-bit) |
| **LiveCam_F4GOP_Win7.zip** | Windows 7, 8 and 8.1 (64-bit) |
| **LiveCam_F4GOP_Linux.tar.gz** | Linux 64-bit (Ubuntu 22.04+, Debian 12, Linux Mint 21+) |

**Windows 10/11:** unzip (for example into Documents) and run **LiveCam_F4GOP.exe** in the LiveCam_F4GOP folder. Keep the whole folder, with `_internal`. **FFmpeg and Hamlib are included**: nothing else to install. If Windows shows "Windows protected your PC": *More info* → *Run anyway*.

**Windows 7/8:** same as above; FFmpeg is already in the zip. On an old PC, prefer a modest resolution and bitrate (720p, 2500 kb/s).

**Linux:** `sudo apt install ffmpeg libhamlib-utils libportaudio2 libxcb-cursor0`, unpack, run **LiveCam_F4GOP**. `./installer_raccourci.sh` adds it to the applications menu and the desktop. For CAT: `sudo usermod -aG dialout $USER`, then log out and back in. Ports are named `/dev/ttyUSB0`, `/dev/ttyACM0`… Screen capture works under X11 (under Wayland it may stay black).

**Updates:** at startup LiveCam offers new versions in an orange banner (*Update* downloads, checks and replaces the program, then restarts it). Never during a live stream.

## Twitch settings

Stream key: in Settings → Twitch, click **Log in to Twitch** (the Twitch page opens: log in if asked, click "Copy" next to the key, and LiveCam fills it in by itself), or copy it by hand from Twitch → Creator Dashboard → Settings → Stream. Without a recognised graphics card: 1280×720, 30 fps, 4500 kbps, veryfast. With NVENC / AMF / QuickSync: 1920×1080 is possible at 6000 kbps.

## Translations

Each language is one file in `stationlive/lang/` (`en.json`, `de.json`, `es.json`, `it.json`): the French text and its translation. Corrections by native speakers are welcome — send them to F4GOP.
