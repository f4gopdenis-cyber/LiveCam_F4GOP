"""Guide d'installation de LiveCam F4GOP (PDF), en français et en anglais.

    python docs/make_guide.py 0.7.1   -> docs/LiveCam_F4GOP_Installation_FR.pdf et _EN.pdf

Les PDF sont joints au programme (à côté de LiveCam_F4GOP.exe, bouton « Guide (PDF) »).
Captures : docs/images (principal_*.jpg ; fr_*/en_* = onglets des Réglages).
Polices : DejaVu (apt install fonts-dejavu-core).
"""
import os
import sys

from PIL import Image as PImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

D = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(D, "images")
VERSION = sys.argv[1] if len(sys.argv) > 1 else "0.7.1"
REPO = "github.com/f4gopdenis-cyber/LiveCam_F4GOP"
REL = "https://" + REPO + "/releases/latest"
_LINK = '<link href="https://' + REPO + '/releases/latest/download/{0}" color="#1f6fd0"><u>{0}</u></link>'


class _L:
    def __mod__(self, name):
        return _LINK.format(name)


LINK = _L()


F = next((d for d in ("/usr/share/fonts/truetype/dejavu/", "C:/Windows/Fonts/")
          if os.path.exists(os.path.join(d, "DejaVuSans.ttf"))), None)
if not F:
    raise SystemExit("Polices DejaVu introuvables (apt install fonts-dejavu-core)")
pdfmetrics.registerFont(TTFont("DV", F + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DVB", F + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DVI", F + "DejaVuSans-Oblique.ttf"))
pdfmetrics.registerFont(TTFont("DVM", F + "DejaVuSansMono.ttf"))
registerFontFamily("DV", normal="DV", bold="DVB", italic="DVI", boldItalic="DVB")

NAVY = colors.HexColor("#14263a")
GREEN = colors.HexColor("#1f9d6b")
LIGHT = colors.HexColor("#e9f6f0")
WARN = colors.HexColor("#fff4e0")
GREY = colors.HexColor("#555555")

ST = {
    "body": ParagraphStyle("body", fontName="DV", fontSize=10, leading=14.5, spaceAfter=5),
    "cap": ParagraphStyle("cap", fontName="DVI", fontSize=8.5, leading=11, textColor=GREY, alignment=TA_CENTER,
                          spaceAfter=10),
    "title": ParagraphStyle("title", fontName="DVB", fontSize=26, leading=32, textColor=NAVY, alignment=TA_CENTER),
    "sub": ParagraphStyle("sub", fontName="DV", fontSize=13, leading=18, textColor=GREEN, alignment=TA_CENTER),
    "center": ParagraphStyle("center", fontName="DV", fontSize=10, leading=14, alignment=TA_CENTER),
    "h1": ParagraphStyle("h1", fontName="DVB", fontSize=16, leading=20, textColor=NAVY, spaceBefore=6,
                         spaceAfter=8),
    "h2": ParagraphStyle("h2", fontName="DVB", fontSize=12, leading=16, textColor=GREEN, spaceBefore=8,
                         spaceAfter=4),
    "num": ParagraphStyle("num", fontName="DV", fontSize=10, leading=14, leftIndent=18, bulletIndent=2,
                          spaceAfter=3),
    "bul": ParagraphStyle("bul", fontName="DV", fontSize=10, leading=14, leftIndent=14, bulletIndent=3,
                          spaceAfter=2),
    "cell": ParagraphStyle("cell", fontName="DV", fontSize=9, leading=12),
    "cellb": ParagraphStyle("cellb", fontName="DVB", fontSize=9, leading=12, textColor=colors.white),
    "code": ParagraphStyle("code", fontName="DVM", fontSize=9.5, leading=13, leftIndent=18, spaceAfter=6,
                           textColor=NAVY),
    "box": ParagraphStyle("box", fontName="DV", fontSize=9.5, leading=13.5),
}


def P(t, s="body"):
    return Paragraph(t, ST[s])


def NUM(items):
    return [Paragraph(t, ST["num"], bulletText="%d." % (i + 1)) for i, t in enumerate(items)]


def BUL(items):
    return [Paragraph(t, ST["bul"], bulletText="•") for t in items]


def PIC(name, width_mm, caption=None, raw=False):
    p = os.path.join(IMG, name)
    w, h = PImage.open(p).size
    out = [Image(p, width=width_mm * mm, height=width_mm * mm * h / w)]
    if caption:
        out.append(P(caption, "cap"))
    return out if raw else KeepTogether(out)


def BOX(text, bg=LIGHT, border=GREEN):
    t = Table([[P(text, "box")]], colWidths=[170 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg), ("BOX", (0, 0), (-1, -1), 0.8, border),
                           ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return t


def TAB(head, rows, widths):
    data = [[P(h, "cellb") for h in head]] + [[P(c, "cell") for c in r] for r in rows]
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                           ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return t


# --------------------------------------------------------------------------------------------- textes
TXT = {
    "fr": {
        "file": "LiveCam_F4GOP_Installation_FR.pdf",
        "title": "Guide d'installation",
        "sub": "Diffuser sa station radio en direct sur Twitch, sans OBS",
        "page": "Page",
        "cover_cap": "LiveCam en marche : caméra plein écran, deuxième caméra en incrustation, image QSL, "
                     "météo et bandeau des deux postes lus par CAT.",
        "s1": "1. Ce qu'il faut",
        "need": [
            "Un PC sous <b>Windows 10 ou 11</b> (64 bits), ou Windows 7/8 (64 bits), ou Linux (Ubuntu 22.04 et "
            "plus, Debian 12, Linux Mint 21 et plus).",
            "Le <b>câble USB du poste</b> (CAT et son). Sur les Kenwood, le son arrive par le câble USB "
            "(« USB Audio CODEC »).",
            "Une ou deux <b>caméras</b> : webcam USB, carte de capture, caméra IP/Wi-Fi.",
            "Un <b>compte Twitch</b> et une connexion Internet avec au moins 5 Mb/s en envoi.",
        ],
        "s2": "2. Télécharger LiveCam",
        "dl": "Clique sur le lien de ton PC : il télécharge <b>toujours la dernière version</b>. "
              "Toutes les versions : <b>%s</b>" % REL,
        "dl_head": ["Ton PC", "Lien direct"],
        "dl_rows": [["Windows 10 et 11 (64 bits)", LINK % "LiveCam_F4GOP_Windows.zip"],
                    ["Windows 7, 8 et 8.1 (64 bits)", LINK % "LiveCam_F4GOP_Win7.zip"],
                    ["Linux 64 bits", LINK % "LiveCam_F4GOP_Linux.tar.gz"]],
        "s3": "3. Installer sous Windows 10 et 11",
        "win": [
            "Fais un <b>clic droit</b> sur <b>LiveCam_F4GOP_Windows.zip</b> → <b>Extraire tout…</b>, et choisis "
            "par exemple ton dossier <b>Documents</b>.",
            "Ouvre le dossier <b>LiveCam_F4GOP</b> et double-clique sur <b>LiveCam_F4GOP.exe</b>. "
            "Garde le dossier en entier, avec le sous-dossier <b>_internal</b>.",
            "Si Windows affiche « <b>Windows a protégé votre ordinateur</b> », clique sur "
            "<b>Informations complémentaires</b>, puis sur <b>Exécuter quand même</b>. C'est normal pour un "
            "programme de radioamateur qui n'est pas vendu dans le commerce.",
            "<b>FFmpeg et Hamlib sont fournis</b> avec LiveCam : rien d'autre à installer. (Si FFmpeg manquait "
            "quand même, LiveCam propose de l'installer au démarrage : réponds <b>Oui</b>.)",
        ],
        "ffmpeg": "winget install Gyan.FFmpeg",
        "gpu": "<b>Carte graphique :</b> si le Gestionnaire de périphériques affiche « <b>Carte de base "
               "Microsoft</b> », le pilote graphique n'est pas installé et tout l'encodage se fait sur le "
               "processeur. Installe le pilote (Windows Update → Mises à jour facultatives, ou le site d'Intel, "
               "AMD ou NVIDIA). LiveCam trouve ensuite tout seul l'encodeur de la carte.",
        "s3b": "Windows 7, 8 et 8.1",
        "win7": "Même chose avec <b>LiveCam_F4GOP_Win7.zip</b> (il arrive quelques minutes après les autres "
                "fichiers d'une nouvelle version). Sur un "
                "vieux PC, préfère 1280×720 et 2500 kb/s.",
        "s3c": "Linux",
        "lin": [
            "Installe une fois ce qu'il faut :",
            "Décompresse <b>LiveCam_F4GOP_Linux.tar.gz</b> dans ton dossier personnel et lance "
            "<b>LiveCam_F4GOP</b> dans le dossier LiveCam_F4GOP. <b>./installer_raccourci.sh</b> l'ajoute au "
            "menu des applications et au bureau.",
            "Pour le CAT : <b>sudo usermod -aG dialout $USER</b>, puis ferme et rouvre la session. Les ports "
            "s'appellent /dev/ttyUSB0, /dev/ttyACM0…",
            "La capture d'écran fonctionne sous X11 ; sous Wayland elle peut rester noire (choisis « Ubuntu sur "
            "Xorg » à la connexion).",
        ],
        "lin_cmd": "sudo apt install ffmpeg libhamlib-utils libportaudio2 libxcb-cursor0",
        "s4": "4. La fenêtre de LiveCam",
        "main": "À gauche, l'<b>aperçu</b> de ce qui part sur Twitch, avec le journal en dessous. À droite, de haut "
                "en bas : la <b>scène</b>, les <b>caméras</b>, le S-mètre des <b>postes</b>, le <b>son</b> "
                "(vumètre, volume, muet) et le bouton <b>DÉMARRER LE DIRECT</b>.",
        "main_cap1": "Scène « Écran et caméra côte à côte » : l'écran du PC à gauche, les deux caméras à droite.",
        "main_cap2": "Les deux caméras côte à côte, avec la météo et le bandeau des postes.",
        "main_btns": "Les boutons <b>Météo</b>, <b>Image</b>, <b>Diapo</b> et <b>Pause</b> affichent ou retirent "
                     "chaque élément, même pendant le direct. Dans l'aperçu, fais glisser un élément à la souris "
                     "pour le placer ; la <b>molette</b> change sa taille ; un <b>double-clic</b> le remet à sa "
                     "place.",
        "s5": "5. Les réglages, onglet par onglet",
        "set_intro": "Clique sur <b>Réglages…</b> en bas à droite. Pour un premier essai sans radio : onglet "
                     "Station, coche <b>Postes simulés</b>, et onglet Caméras, mets <b>test</b> comme source.",
        "station": "<b>Station</b> : ton indicatif, ton locator et la langue. Le bouton <b>Vérifier maintenant</b> "
                   "cherche une nouvelle version, et <b>Guide d'installation (PDF)</b> ouvre ce guide.",
        "postes": "<b>Postes</b> : choisis la <b>Marque</b> et le <b>Modèle</b> (308 postes, liste Hamlib 4.7.2). "
                  "La vitesse, l'adresse CI-V et l'échelle du S-mètre se remplissent toutes seules. Choisis le "
                  "<b>port COM</b> : les ports présents sont en tête de liste, marqués ✓. Décoche un poste que tu "
                  "n'utilises pas.",
        "postes_tip": "<b>Un autre programme utilise déjà le port COM ?</b> (logiciel de trafic, WSJT-X…) Un port "
                      "COM ne s'ouvre que dans un seul programme à la fois. Coche alors « Passer par Hamlib » dans "
                      "les deux programmes, ou utilise le second port COM du poste.",
        "cameras": "<b>Caméras</b> : choisis chaque caméra dans la liste, ou tape l'adresse <b>rtsp://…</b> d'une "
                   "caméra IP. Dans la fenêtre principale, le bouton <b>ACTIVÉE</b> allume ou éteint chaque "
                   "caméra ; avec les deux, choisis <b>Côte à côte</b> ou <b>Incrustation</b>.",
        "son": "<b>Son</b> : le son de chaque poste (« USB Audio CODEC ») et le micro. Si les lèvres bougent après "
               "la voix dans le direct, augmente le <b>Retard du son</b> (100 ms par défaut).",
        "twitch": "<b>Twitch</b> : clique sur <b>Se connecter à Twitch</b>. La page de ta clé de stream s'ouvre "
                  "dans le navigateur ; si Twitch le demande, connecte-toi avec ton <b>identifiant et ton mot de "
                  "passe</b>. Clique sur <b>Copier</b> à côté de la clé : LiveCam la reçoit tout seul "
                  "(« Clé Twitch reçue ✓ »). LiveCam ne voit jamais ton mot de passe. Tu peux aussi coller la clé "
                  "à la main dans la case <b>Clé de stream</b>.",
        "twitch_vals": "<b>Valeurs conseillées</b> — sans carte graphique reconnue : 1280×720, 30 i/s, 4500 kbps, "
                       "veryfast. Avec NVENC, AMF ou QuickSync : 1920×1080 possible, 6000 kbps.",
        "twitch_cap": "La fenêtre « Se connecter à Twitch » attend la clé copiée sur la page de Twitch.",
        "meteo": "<b>Météo et images</b> : ta ville (bouton <b>Rechercher</b>) ou ton locator pour la météo "
                 "(gratuite, mise à jour toutes les 15 minutes), une image fixe (logo, carte QSL), un diaporama "
                 "(un dossier d'images) et l'écran de pause.",
        "others": "Les onglets <b>Écran</b> (écran ou zone à capturer) et <b>Apparence</b> (thème et couleurs) se "
                  "règlent de la même façon, avec un aperçu immédiat.",
        "s6": "6. Premier direct",
        "live": [
            "Coche <b>Test de bande passante</b> : Twitch reçoit l'image mais ne la diffuse pas. Idéal pour un "
            "premier essai.",
            "Clique sur <b>DÉMARRER LE DIRECT</b>.",
            "Regarde la ligne d'état sous l'aperçu : <b>vitesse 1.00x</b> veut dire que tout va bien. En dessous "
            "de 1 pendant plusieurs secondes, baisse la résolution, le débit ou le préréglage.",
            "Quand tout est bon, décoche le test et relance : tu es en direct sur Twitch.",
        ],
        "s7": "7. Mises à jour",
        "upd": "Au démarrage, LiveCam propose les nouvelles versions dans un <b>bandeau orange</b>. "
               "<b>Mettre à jour</b> télécharge la version, la vérifie, remplace le programme et le relance. "
               "Jamais pendant un direct. Tes réglages sont gardés.",
        "s8": "8. En cas de problème",
        "pb_head": ["Problème", "Que faire"],
        "pb_rows": [
            ["Le poste reste « hors ligne »", "Vérifie le port COM et la vitesse (onglet Postes). Ferme les "
             "autres programmes qui utilisent ce port, ou passe par Hamlib."],
            ["Pas de son dans le direct", "Onglet Son : choisis « USB Audio CODEC » pour le poste, et vérifie que "
             "« Muet » n'est pas coché dans la fenêtre principale."],
            ["Caméra noire", "Une caméra ne s'ouvre que dans un seul programme : ferme Skype, Zoom, l'appli "
             "Caméra de Windows…"],
            ["« FFmpeg introuvable »", "Réponds <b>Oui</b> quand LiveCam propose d'installer FFmpeg, ou "
             "télécharge à nouveau LiveCam (FFmpeg est dans le zip)."],
            ["Image saccadée, vitesse sous 1.00x", "Baisse à 1280×720 et 3000 à 4500 kbps, préréglage "
             "veryfast ou ultrafast ; installe le pilote de la carte graphique."],
            ["LiveCam se ferme tout seul", "La cause est écrite dans <b>crash.log</b>, dans %APPDATA%\\LiveCamF4GOP\\. "
             "Envoie ce fichier à F4GOP."],
        ],
        "contact": "Une question ? Denis <b>F4GOP</b> — f4gop.denis@gmail.com — %s" % REPO,
    },
    "en": {
        "file": "LiveCam_F4GOP_Installation_EN.pdf",
        "title": "Installation guide",
        "sub": "Stream your radio station live on Twitch, without OBS",
        "page": "Page",
        "cover_cap": "LiveCam running: full-screen camera, second camera as picture-in-picture, QSL image, "
                     "weather and the banner with both radios read by CAT.",
        "s1": "1. What you need",
        "need": [
            "A PC running <b>Windows 10 or 11</b> (64-bit), or Windows 7/8 (64-bit), or Linux (Ubuntu 22.04 and "
            "later, Debian 12, Linux Mint 21 and later).",
            "The radio's <b>USB cable</b> (CAT and audio). On Kenwood radios the audio comes through the USB "
            "cable (\"USB Audio CODEC\").",
            "One or two <b>cameras</b>: USB webcam, capture card, IP/Wi-Fi camera.",
            "A <b>Twitch account</b> and an Internet connection with at least 5 Mb/s upload.",
        ],
        "s2": "2. Download LiveCam",
        "dl": "Click the link for your PC: it always downloads <b>the latest version</b>. "
              "All versions: <b>%s</b>" % REL,
        "dl_head": ["Your PC", "Direct link"],
        "dl_rows": [["Windows 10 and 11 (64-bit)", LINK % "LiveCam_F4GOP_Windows.zip"],
                    ["Windows 7, 8 and 8.1 (64-bit)", LINK % "LiveCam_F4GOP_Win7.zip"],
                    ["Linux 64-bit", LINK % "LiveCam_F4GOP_Linux.tar.gz"]],
        "s3": "3. Install on Windows 10 and 11",
        "win": [
            "<b>Right-click</b> <b>LiveCam_F4GOP_Windows.zip</b> → <b>Extract All…</b>, and choose for example "
            "your <b>Documents</b> folder.",
            "Open the <b>LiveCam_F4GOP</b> folder and double-click <b>LiveCam_F4GOP.exe</b>. Keep the whole "
            "folder, with the <b>_internal</b> subfolder.",
            "If Windows shows \"<b>Windows protected your PC</b>\", click <b>More info</b>, then <b>Run anyway</b>. "
            "This is normal for a ham radio program that is not sold in shops.",
            "<b>FFmpeg and Hamlib are included</b> with LiveCam: nothing else to install. (If FFmpeg were "
            "missing anyway, LiveCam offers to install it at startup: answer <b>Yes</b>.)",
        ],
        "ffmpeg": "winget install Gyan.FFmpeg",
        "gpu": "<b>Graphics card:</b> if Device Manager shows \"<b>Microsoft Basic Display Adapter</b>\", the "
               "graphics driver is not installed and all encoding is done by the processor. Install the driver "
               "(Windows Update → Optional updates, or the Intel, AMD or NVIDIA website). LiveCam then finds the "
               "card's encoder by itself.",
        "s3b": "Windows 7, 8 and 8.1",
        "win7": "Same with <b>LiveCam_F4GOP_Win7.zip</b> (it arrives a few minutes after the other files of a new "
                "version). On an old PC, prefer 1280×720 "
                "and 2500 kb/s.",
        "s3c": "Linux",
        "lin": [
            "Install what is needed once:",
            "Unpack <b>LiveCam_F4GOP_Linux.tar.gz</b> in your home folder and run <b>LiveCam_F4GOP</b> in the "
            "LiveCam_F4GOP folder. <b>./installer_raccourci.sh</b> adds it to the applications menu and the "
            "desktop.",
            "For CAT: <b>sudo usermod -aG dialout $USER</b>, then log out and back in. Ports are named "
            "/dev/ttyUSB0, /dev/ttyACM0…",
            "Screen capture works under X11; under Wayland it may stay black (choose \"Ubuntu on Xorg\" at "
            "login).",
        ],
        "lin_cmd": "sudo apt install ffmpeg libhamlib-utils libportaudio2 libxcb-cursor0",
        "s4": "4. The LiveCam window",
        "main": "On the left, the <b>preview</b> of what goes to Twitch, with the log below. On the right, from top "
                "to bottom: the <b>scene</b>, the <b>cameras</b>, the radios' <b>S-meter</b>, the <b>audio</b> "
                "(level meter, volume, mute) and the <b>START THE STREAM</b> button.",
        "main_cap1": "\"Screen and camera side by side\" scene: the PC screen on the left, both cameras on the "
                     "right.",
        "main_cap2": "Both cameras side by side, with the weather and the radio banner.",
        "main_btns": "The <b>Weather</b>, <b>Image</b>, <b>Slides</b> and <b>Pause</b> buttons show or hide each "
                     "element, even while live. In the preview, drag an element with the mouse to place it; the "
                     "<b>mouse wheel</b> changes its size; a <b>double-click</b> puts it back.",
        "s5": "5. Settings, tab by tab",
        "set_intro": "Click <b>Settings…</b> at the bottom right. For a first test without a radio: Station tab, "
                     "tick <b>Simulated radios</b>, and Cameras tab, enter <b>test</b> as the source.",
        "station": "<b>Station</b>: your callsign, locator and language. <b>Check now</b> looks for a new version, "
                   "and <b>Installation guide (PDF)</b> opens this guide.",
        "postes": "<b>Radios</b>: choose the <b>Brand</b> and the <b>Model</b> (308 radios, Hamlib 4.7.2 list). The "
                  "speed, the CI-V address and the S-meter scale fill in by themselves. Choose the <b>COM "
                  "port</b>: the ports present are listed first, marked ✓. Untick a radio you do not use.",
        "postes_tip": "<b>Another program already uses the COM port?</b> (logging software, WSJT-X…) A COM port "
                      "opens in only one program at a time. Tick \"Use Hamlib\" in both programs, or use the "
                      "radio's second COM port.",
        "cameras": "<b>Cameras</b>: choose each camera in the list, or type the <b>rtsp://…</b> address of an IP "
                   "camera. In the main window, the <b>ON</b> button switches each camera on or off; with both, "
                   "choose <b>Side by side</b> or <b>Picture-in-picture</b>.",
        "son": "<b>Audio</b>: each radio's audio (\"USB Audio CODEC\") and the microphone. If lips move after the "
               "voice on the stream, increase the <b>Audio delay</b> (100 ms by default).",
        "twitch": "<b>Twitch</b>: click <b>Log in to Twitch</b>. Your stream key page opens in the browser; if "
                  "Twitch asks, log in with your <b>username and password</b>. Click <b>Copy</b> next to the key: "
                  "LiveCam receives it by itself (\"Twitch key received ✓\"). LiveCam never sees your password. "
                  "You can also paste the key by hand in the <b>Stream key</b> box.",
        "twitch_vals": "<b>Recommended values</b> — without a recognised graphics card: 1280×720, 30 fps, "
                       "4500 kbps, veryfast. With NVENC, AMF or QuickSync: 1920×1080 possible, 6000 kbps.",
        "twitch_cap": "The \"Log in to Twitch\" window waits for the key copied on the Twitch page.",
        "meteo": "<b>Weather and images</b>: your town (<b>Search</b> button) or your locator for the weather "
                 "(free, updated every 15 minutes), a still image (logo, QSL card), a slideshow (a folder of "
                 "images) and the pause screen.",
        "others": "The <b>Screen</b> (screen or area to capture) and <b>Appearance</b> (theme and colours) tabs "
                  "work the same way, with an immediate preview.",
        "s6": "6. Your first stream",
        "live": [
            "Tick <b>Bandwidth test</b>: Twitch receives the picture but does not broadcast it. Ideal for a first "
            "try.",
            "Click <b>START THE STREAM</b>.",
            "Watch the status line under the preview: <b>speed 1.00x</b> means all is well. Below 1 for several "
            "seconds, lower the resolution, bitrate or preset.",
            "When all is good, untick the test and start again: you are live on Twitch.",
        ],
        "s7": "7. Updates",
        "upd": "At startup LiveCam offers new versions in an <b>orange banner</b>. <b>Update</b> downloads the "
               "version, checks it, replaces the program and restarts it. Never during a live stream. Your "
               "settings are kept.",
        "s8": "8. Troubleshooting",
        "pb_head": ["Problem", "What to do"],
        "pb_rows": [
            ["The radio stays \"offline\"", "Check the COM port and speed (Radios tab). Close other programs using "
             "that port, or use Hamlib."],
            ["No audio on the stream", "Audio tab: choose \"USB Audio CODEC\" for the radio, and check that "
             "\"Mute\" is not ticked in the main window."],
            ["Black camera", "A camera opens in only one program: close Skype, Zoom, the Windows Camera app…"],
            ["\"FFmpeg not found\"", "Answer <b>Yes</b> when LiveCam offers to install FFmpeg, or download "
             "LiveCam again (FFmpeg is in the zip)."],
            ["Jerky picture, speed below 1.00x", "Lower to 1280×720 and 3000 to 4500 kbps, preset veryfast or "
             "ultrafast; install the graphics card driver."],
            ["LiveCam closes by itself", "The cause is written in <b>crash.log</b>, in %APPDATA%\\LiveCamF4GOP\\. "
             "Send this file to F4GOP."],
        ],
        "contact": "Questions? Denis <b>F4GOP</b> — f4gop.denis@gmail.com — %s" % REPO,
    },
}


def build(lang):
    t = TXT[lang]
    out = os.path.join(D, t["file"])

    def footer(c, doc):
        c.saveState()
        c.setFont("DV", 8)
        c.setFillColor(GREY)
        c.drawString(20 * mm, 10 * mm, "LiveCam F4GOP %s — %s" % (VERSION, t["title"]))
        c.drawRightString(190 * mm, 10 * mm, "%s %d" % (t["page"], doc.page))
        c.restoreState()

    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=16 * mm,
                            bottomMargin=18 * mm, title="LiveCam F4GOP — " + t["title"], author="F4GOP",
                            subject="Version " + VERSION)
    s = []
    # couverture
    s += [Spacer(1, 6 * mm), Image(os.path.join(D, "logo.png"), width=55 * mm, height=55 * mm * 396 / 400),
          Spacer(1, 5 * mm), P("LiveCam F4GOP", "title"), Spacer(1, 2 * mm), P(t["title"], "sub"),
          Spacer(1, 1 * mm), P(t["sub"], "center"), P("Version " + VERSION, "center"), Spacer(1, 6 * mm),
          PIC("principal_incrustation.jpg", 165, t["cover_cap"]), P(t["contact"], "center"), PageBreak()]
    # 1-2
    s += [P(t["s1"], "h1")] + BUL(t["need"])
    s += [P(t["s2"], "h1"), P(t["dl"]), TAB(t["dl_head"], t["dl_rows"], [62, 108]), Spacer(1, 3 * mm)]
    # 3
    w = NUM(t["win"])
    s += [P(t["s3"], "h1")] + w + [BOX(t["gpu"], WARN, colors.HexColor("#e0a030")),
                                    P(t["s3b"], "h2"), P(t["win7"]), P(t["s3c"], "h2")]
    lin = NUM(t["lin"])
    s += [lin[0], P(t["lin_cmd"], "code")] + lin[1:]
    # 4
    s += [P(t["s4"], "h1"), P(t["main"]), PIC("principal_cote_a_cote.jpg", 112, t["main_cap1"]),
          PIC("principal_deux_cameras.jpg", 112, t["main_cap2"]), P(t["main_btns"]), PageBreak()]
    # 5
    s += [P(t["s5"], "h1"), P(t["set_intro"]),
          KeepTogether([P(t["station"])] + PIC("%s_reglages_station.png" % lang, 140, raw=True)),
          KeepTogether([P(t["postes"])] + PIC("%s_reglages_postes.png" % lang, 160, raw=True)), BOX(t["postes_tip"]),
          Spacer(1, 3 * mm),
          KeepTogether([P(t["cameras"])] + PIC("%s_reglages_cameras.png" % lang, 130, raw=True)), P(t["son"]),
          KeepTogether([P(t["twitch"])] + PIC("%s_reglages_twitch.png" % lang, 150, raw=True)),
          PIC("%s_twitch_cle.png" % lang, 110, t["twitch_cap"]),
          BOX(t["twitch_vals"]), Spacer(1, 3 * mm),
          KeepTogether([P(t["meteo"])] + PIC("%s_reglages_meteo.png" % lang, 150, raw=True)), P(t["others"])]
    # 6-8
    s += [P(t["s6"], "h1")] + NUM(t["live"])
    s += [P(t["s7"], "h1"), P(t["upd"])]
    s += [P(t["s8"], "h1"), TAB(t["pb_head"], t["pb_rows"], [55, 115]), Spacer(1, 6 * mm), P(t["contact"], "center")]
    doc.build(s, onFirstPage=footer, onLaterPages=footer)
    return out


if __name__ == "__main__":
    for lg in ("fr", "en"):
        print(build(lg))
