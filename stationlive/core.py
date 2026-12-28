# -*- coding: utf-8 -*-
"""Coeur du programme : sources, postes, composition de l'image, son et diffusion."""
import os
import threading
import time

import cv2
import numpy as np

from . import netssl
from .audio import AudioEngine
from .cat import CatPoller, DemoPoller, RigState
from .encoder import Encoder, detect_encoders, ffmpeg_version, find_ffmpeg
from .overlay import OverlayRenderer
from .sources import make_camera, make_screen
from .weather import Weather
from . import cadres, emotes, extras
from .i18n import tr

FOND = (28, 22, 18)   # BGR


def fit(img, w, h, cover):
    """Redimensionne img dans une boite w x h (cover = remplit en rognant, sinon bandes noires)."""
    ih, iw = img.shape[:2]
    scale = max(w / iw, h / ih) if cover else min(w / iw, h / ih)
    nw, nh = max(1, int(iw * scale)), max(1, int(ih * scale))
    interp = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
    res = cv2.resize(img, (nw, nh), interpolation=interp)
    out = np.empty((h, w, 3), np.uint8)
    out[:] = FOND
    if cover:
        x, y = (nw - w) // 2, (nh - h) // 2
        out[:] = res[y:y + h, x:x + w]
    else:
        x, y = (w - nw) // 2, (h - nh) // 2
        out[y:y + nh, x:x + nw] = res
    return out


ZOOM_MIN, ZOOM_MAX = 0.5, 4.0


def zoom_value(zc):
    """Facteur de zoom d'une camera (1 = image normale)."""
    try:
        return max(ZOOM_MIN, min(ZOOM_MAX, float((zc or {}).get("z", 1.0))))
    except (TypeError, ValueError):
        return 1.0


def zoom_center(zc, z):
    """Centre (fractions 0..1) : z > 1 = centre de la partie agrandie, gardee dans l'image ;
    z < 1 = place de l'image reduite (0.12.1 : deplacable ou l'on veut), gardee dans le cadre."""
    zc = zc or {}
    if abs(z - 1) < 1e-3:
        return 0.5, 0.5
    half = 0.5 / z if z > 1 else z / 2
    try:
        cx, cy = float(zc.get("cx", 0.5)), float(zc.get("cy", 0.5))
    except (TypeError, ValueError):
        cx, cy = 0.5, 0.5
    return max(half, min(1 - half, cx)), max(half, min(1 - half, cy))


def zoom_view(img, zc):
    """0.12.0 : zoom de la camera a la souris. z > 1 agrandit (recadre autour du centre choisi),
    z < 1 reduit (l'image entiere, plus petite, sur le fond, a la place choisie). Garde les proportions de l'image."""
    if img is None or not zc:
        return img
    z = zoom_value(zc)
    if abs(z - 1) < 1e-3:
        return img
    ih, iw = img.shape[:2]
    if z > 1:
        cw, ch = max(2, int(round(iw / z))), max(2, int(round(ih / z)))
        cx, cy = zoom_center(zc, z)
        x0 = max(0, min(iw - cw, int(round(cx * iw - cw / 2))))
        y0 = max(0, min(ih - ch, int(round(cy * ih - ch / 2))))
        return img[y0:y0 + ch, x0:x0 + cw]
    nw, nh = max(2, int(iw * z)), max(2, int(ih * z))
    out = np.empty_like(img)
    out[:] = FOND
    cx, cy = zoom_center(zc, z)
    x0 = max(0, min(iw - nw, int(round(cx * iw - nw / 2))))
    y0 = max(0, min(ih - nh, int(round(cy * ih - nh / 2))))
    out[y0:y0 + nh, x0:x0 + nw] = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)
    return out


def placeholder(w, h, text):
    out = np.empty((h, w, 3), np.uint8)
    out[:] = FOND
    scale = max(0.5, h / 500)
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, 2)
    cv2.putText(out, text, ((w - tw) // 2, (h + th) // 2), cv2.FONT_HERSHEY_SIMPLEX,
                scale, (153, 138, 125), 2, cv2.LINE_AA)
    return out


class Station:
    def __init__(self, cfg, journal, debug=False):
        self.cfg = cfg
        self.journal = journal
        self.debug = debug
        self.stop_event = threading.Event()
        self.rig_states = []
        self.cameras = []
        self.screen = None
        self.audio = None
        self.encoder = None
        self.compositor = None
        self.cw = None                   # 0.19.0 : decodeur morse (garde par la fenetre principale)
        self.tchat = None                # 0.22.0 : tchat Twitch (idem)
        self.latest = None
        self.ffmpeg = find_ffmpeg()
        self.encoders = None
        self.ffmpeg_major = ffmpeg_version(self.ffmpeg) if self.ffmpeg else None
        if self.ffmpeg:
            self.journal.write(tr("FFmpeg trouvé (version %s) : %s") % (self.ffmpeg_major or "?", self.ffmpeg))
        else:
            self.journal.write(tr("ATTENTION : FFmpeg introuvable - le direct ne pourra pas démarrer. "
                               "Installez-le : winget install Gyan.FFmpeg"))   # 0.7.2 : LiveCam le propose aussi

    # ------------------------------------------------------------------ sources
    def start(self):
        cfg = self.cfg
        self.stop_event = threading.Event()
        W, H = [int(v) for v in cfg["stream"]["resolution"].split("x")]
        self.W, self.H, self.fps = W, H, int(cfg["stream"]["fps"])

        self.rig_states = []
        self.pollers = []
        for i, rig in enumerate(cfg["rigs"]):
            if not rig.get("enabled"):
                continue
            st = RigState(rig)
            self.rig_states.append(st)
            if cfg.get("demo_rigs"):
                poller = DemoPoller(i, st, self.journal, self.stop_event)
                poller.start()
                self.pollers.append(poller)
            else:
                from . import cat, rigs
                rigs.HamlibAutoPoller.rigctld_path = cfg.get("rigctld_path", "")
                _, _, info = rigs.find_model(rig.get("brand"), rig.get("model"), rig.get("force_hamlib"))
                if info["proto"] in rigs.SERIAL_PROTOS and cat.serial is None:
                    self.journal.write(tr("Module pyserial absent : pas de lecture CAT"))
                    continue
                poller = rigs.make_poller(rig, st, self.journal, self.stop_event, cfg["poll_ms"], self.debug)
                poller.start()
                self.pollers.append(poller)

        # 0.8.2 : webcams retrouvées par leur nom (Windows peut les avoir renumérotées)
        try:
            from .devices import resolve_cameras
            if not cfg.get("_test_no_resolve") and resolve_cameras(cfg["cameras"], self.journal):
                from .config import save_config
                save_config(cfg)
        except Exception as e:
            self.journal.write("Caméras : %s" % e)
        self.cameras = [make_camera(c, self.journal) for c in cfg["cameras"]]
        for c in self.cameras:
            if c:
                c.start()
        self.screen = make_screen(cfg["screen"], self.journal)
        if self.screen:
            self.screen.start()

        self.audio = AudioEngine(cfg["audio"], self.journal, self._audio_sink,
                                 test_tone=cfg.get("_test_tone", False), tap=self._cw_tap)
        self.audio.start()

        self.weather = Weather(cfg, self.journal)
        self.weather.start()

        self.compositor = Compositor(self)
        self.compositor.start()

    def stop(self, wait=True):
        """Arrete tout. Avec wait=True, attend que cameras, son et ports COM soient
        reellement liberes : on peut alors les rouvrir sans risque (sinon plantage Windows)."""
        self.end_live()
        self.stop_event.set()
        if getattr(self, "weather", None):
            self.weather.stop()
        threads = []
        for c in self.cameras:
            if c:
                c.stop()
                threads.append((c, 6))
        if self.screen:
            self.screen.stop()
            threads.append((self.screen, 3))
        if self.audio:
            self.audio.stop()
            threads.append((self.audio, 4))
        if self.compositor:
            self.compositor.stop_event.set()
            threads.append((self.compositor, 2))
        for p in getattr(self, "pollers", []):
            threads.append((p, 3))
        if not wait:
            return
        for t, timeout in threads:
            if t.is_alive():
                t.join(timeout)
                if t.is_alive():
                    self.journal.write(tr("Attention : '%s' ne s'est pas arrêté à temps")
                                       % getattr(t, "name", "?"))

    def _cw_tap(self, i, data):
        """0.19.0 : le son du poste choisi part aussi vers le decodeur morse (avant volume et muet)."""
        dec = self.cw
        if dec is None:
            return
        mc = (self.cfg.get("images") or {}).get("morse") or {}
        if (mc.get("enabled") or dec.listening) and int(mc.get("channel", 0)) == i and not dec.testing:
            try:
                dec.feed(data)
            except Exception as e:
                if not getattr(self, "_cw_err", False):
                    self._cw_err = True
                    self.journal.write(tr("Décodeur morse : erreur %s") % e)

    def _audio_sink(self, data):
        enc = self.encoder
        if enc:
            enc.push_audio(data)

    # ------------------------------------------------------------------ etat des postes
    def rig_state(self):
        rigs = [s.snapshot() for s in self.rig_states]
        active = None
        tx = [i for i, r in enumerate(rigs) if r["tx"] and r["connected"]]
        if tx:
            active = tx[0]
        else:
            online = [i for i, r in enumerate(rigs) if r["connected"]]
            if online:
                active = max(online, key=lambda i: rigs[i]["last_change"])
        return {"callsign": self.cfg["callsign"], "locator": self.cfg["locator"],
                "active": active, "rigs": rigs}

    def camera_frames(self, flow=False):
        """Images des cameras activees, dans l'ordre d'affichage (inverse si demande).
        Une camera activee mais sans image donne None a sa place.
        flow=True (composition seulement) : images prises une par une, dans l'ordre."""
        items = []
        cams_cfg = self.cfg.get("cameras", [])
        for idx in self.cfg.get("active_cameras", []):
            if 0 <= idx < len(self.cameras) and self.cameras[idx]:
                zc = cams_cfg[idx].get("zoom") if idx < len(cams_cfg) else None
                cam = self.cameras[idx]
                items.append((idx, zoom_view(cam.next_frame() if flow else cam.read(), zc)))   # 0.12.0 : zoom
        r = int(self.cfg.get("cam_rotate", 0) or 0) % max(1, len(items))
        items = items[r:] + items[:r]            # 0.8.0 : « Tourner » met la camera suivante en grand
        self.shown_cams = [idx for idx, _ in items]
        return [f for _, f in items]

    def screen_frame(self):
        return self.screen.read() if self.screen else None

    # ------------------------------------------------------------------ diffusion
    def available_encoders(self):
        if self.encoders is None and self.ffmpeg:
            self.encoders = detect_encoders(self.ffmpeg)
        return self.encoders or []

    def chosen_encoder(self):
        want = self.cfg["stream"].get("encoder", "auto")
        avail = self.available_encoders()
        if want != "auto" and want in avail:
            return want
        return avail[0] if avail else "libx264"

    def go_live(self, target=None):
        if not self.ffmpeg:
            self.ffmpeg = find_ffmpeg()      # il a peut-etre ete installe entre-temps
            self.encoders = None
            self.ffmpeg_major = ffmpeg_version(self.ffmpeg) if self.ffmpeg else None
        if not self.ffmpeg:
            raise RuntimeError(tr("FFmpeg est introuvable.\n\n"
                               "Solution 1 : dans un terminal, tapez  winget install Gyan.FFmpeg\n"
                               "Solution 2 : copiez ffmpeg.exe à côté du programme "
                               "(téléchargement : gyan.dev/ffmpeg/builds).\n\n"
                               "Ensuite, cliquez à nouveau sur « Démarrer le direct »."))
        st = self.cfg["stream"]
        if target is None:
            self._twitch_key()
            key = st.get("key", "").strip()
            if not key:
                raise RuntimeError(tr("La clé de stream Twitch n'est pas renseignée (Réglages > Twitch)."))
            if st.get("bandwidth_test"):
                key += "?bandwidthtest=true"
            target = st["server"].rstrip("/") + "/" + key
        enc = self.chosen_encoder()

        # essai a blanc d'une seconde : une option refusee est detectee avant de contacter Twitch
        self.journal.write(tr("Essai de l'encodage (1 s)..."))
        pre = Encoder(self.ffmpeg, self.W, self.H, self.fps, "essai", enc, st, self.journal,
                      self.ffmpeg_major)
        if self.latest is not None:
            pre.push_video(self.latest)
        self.encoder = pre                  # recoit images et son pendant l'essai
        ok, lines = pre.preflight()
        self.encoder = None
        if not ok:
            raise RuntimeError(tr("L'essai de l'encodage a échoué, le direct n'a pas démarré.\n\n"
                               "Message de FFmpeg :\n") + "\n".join(lines[-4:] or [tr("(aucun)")]) +
                               tr("\n\nEnvoyez ce message à F4GOP."))
        self.journal.write(tr("Essai réussi"))

        self.encoder = Encoder(self.ffmpeg, self.W, self.H, self.fps, target, enc, st, self.journal,
                               self.ffmpeg_major)
        self.encoder.start()
        self.journal.write(tr("Diffusion lancee : %dx%d %d i/s, %d kbps, encodeur %s%s") % (
            self.W, self.H, self.fps, int(st["bitrate"]), enc,
            tr(" (test de bande passante)") if st.get("bandwidth_test") and target.startswith("rtmp") else ""))

    def _twitch_key(self):
        """0.7.0 : compte Twitch connecté : la clé de stream est relue (elle a pu être changée sur
        Twitch). En cas d'échec, la clé enregistrée sert quand même."""
        from . import twitch
        try:
            ok, name = twitch.refresh_key(self.cfg)
        except Exception as e:
            msg = getattr(e, "message", None) or str(e)
            if not (self.cfg["stream"].get("twitch") or {}).get("refresh"):
                self.journal.write(tr("Twitch : connexion au compte expirée (%s) - reconnectez-vous dans "
                                      "Réglages > Twitch ; la clé enregistrée est utilisée") % msg)
            else:
                self.journal.write(tr("Twitch : clé de stream non relue (%s) - la clé enregistrée est utilisée")
                                   % netssl.explain(e))
            from .config import save_config
            save_config(self.cfg)
            return
        if ok:
            from .config import save_config
            save_config(self.cfg)
            self.journal.write(tr("Twitch : clé de stream relue sur le compte %s") % name)

    def end_live(self):
        if self.encoder:
            self.encoder.stop()
            self.encoder = None
            self.journal.write(tr("Diffusion arretee"))


class Compositor(threading.Thread):
    """Compose l'image finale a cadence fixe : scene + bandeau + ON AIR."""

    def __init__(self, station):
        super().__init__(daemon=True)
        self.st = station
        self.stop_event = station.stop_event
        from .theme import band_color, freq_color
        ap = station.cfg.get("appearance", {})
        self.renderer = OverlayRenderer(station.W, station.H, freq_color(ap, "stream"),
                                        band_color(ap, "call_color"), band_color(ap, "loc_color"))
        self.patches = []
        self.last_overlay = 0.0
        self.last_key = None
        # meteo, image fixe, diaporama, ecran de pause
        self.extra_patches = []
        self.bubble_tip = None                 # 0.16.1 : bout de la pointe de la bulle (x, y)
        self.extra_key = None
        self.extra_list = []                   # 0.17.0 : la place de l'image collee (GIF anime) y est marquee
        self.colle_anim = None                 # (chemin, date du fichier, AnimatedImage)
        self.colle_cache = {}
        self.colle_key = None
        self.horloge_p = None                  # 0.18.0 : horloge UTC
        self.horloge_key = None
        self.morse_p = None                    # 0.19.0 : texte morse decode
        self.morse_key = None
        self.tchat_p = None                    # 0.22.0 : message du tchat Twitch
        self.tchat_key = None
        self.hit_boxes = {}
        self.base_boxes = {}
        self.band_h = 0
        self.slide_full = None
        self.full_cache = {}           # image du diaporama deja mise a l'ecran (cle : fichier)
        self.fade = (None, None, 0.0)  # (image precedente, fichier courant, debut du fondu)
        self.slides = extras.Slideshow()
        self.ticker = extras.Ticker()          # 0.9.0 : bandeau defilant
        self.reactions = emotes.Reactions()    # 0.10.0 : reactions animees
        self.frame = cadres.Frame()            # 0.11.0 : contour decoratif
        self.img_cache = {}
        self.pause_cache = (None, None)

    def run(self):
        st = self.st
        period = 1.0 / st.fps
        nxt = time.perf_counter()
        errors = 0
        while not self.stop_event.is_set():
            try:
                frame = self.compose()
            except Exception as e:      # une image ratee ne doit jamais arreter le direct
                errors += 1
                if errors in (1, 100, 1000):
                    st.journal.write(tr("Composition : erreur %s (%d fois)") % (e, errors))
                frame = st.latest if st.latest is not None else placeholder(st.W, st.H, "...")
            st.latest = frame
            enc = st.encoder
            if enc:
                enc.push_video(frame)
            nxt += period
            delay = nxt - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            elif delay < -3 * period:        # gros retard : on repart d'ici, sans rafale d'images
                nxt = time.perf_counter()

    def _overlay(self):
        now = time.time()
        if now - self.last_overlay < 0.1:
            if self.colle_anim and self.colle_anim[2].animated() and getattr(self, "colle_args", None):
                self._colle(*self.colle_args)              # 0.17.0 : GIF anime a sa vitesse a lui
            return
        self.last_overlay = now
        state = self.st.rig_state()
        ap = self.st.cfg.get("appearance", {})
        if ap.get("band_active_only") and len(state["rigs"]) > 1:      # 0.8.0 : un seul poste au bandeau
            a = state["active"] if state["active"] is not None else 0
            state = dict(state, rigs=[state["rigs"][a]], active=0)
        blink = int(now * 1.6) % 2 == 0
        key = (str([(r["connected"], r["freq"], r["mode"], r["tx"], round(r["segments"]))
                    for r in state["rigs"]]), state["active"], blink, state["callsign"], state["locator"])
        if key != self.last_key:
            self.last_key = key
            self.patches = self.renderer.render(state, blink)
        self._extras()
        self._horloge(now)
        self._morse()
        self._tchat()

    def _tchat(self):
        """0.22.0 : message du tchat Twitch choisi dans la fenetre principale."""
        st = self.st
        msg = st.tchat.shown() if st.tchat is not None else None
        if msg is None:
            self.tchat_p = None
            return
        try:
            c = (st.cfg.get("images") or {}).get("tchat") or {}
            key = (str(c), msg.id, self.band_h, extras.TOP_RESERVE[0], st.W, st.H)
            if self.tchat_p is None or key != self.tchat_key:
                self.tchat_key = key
                self.tchat_p = extras.chat_patch(c, st.W, st.H, self.band_h, st.H / 1080.0,
                                                 msg.name, msg.color, msg.text)
        except Exception as e:
            self.tchat_p = None
            if not getattr(self, "_tchat_err", False):
                self._tchat_err = True
                st.journal.write(tr("Tchat Twitch : erreur %s") % e)

    def _morse(self):
        """0.19.0 : texte du decodeur morse, redessine seulement quand il change."""
        st = self.st
        mc = (st.cfg.get("images") or {}).get("morse") or {}
        dec = st.cw
        if not mc.get("enabled") or dec is None:
            self.morse_p = None
            return
        try:
            n = max(1, min(6, int(mc.get("lines", 1)))) * extras.MORSE_COLS * 4 + 40   # toute la largeur
            text = dec.tail(n)
            pimg = getattr(dec, "panel_img", None)
            if mc.get("panel") and pimg is not None:
                # la vraie fenetre du decodeur, copiee de l'ecran 4 fois par seconde
                key = ("panel", id(pimg), mc.get("size"), mc.get("corner"), str(mc.get("pos")),
                       mc.get("opacity"), self.band_h, st.W, st.H)
                if key != self.morse_key:
                    self.morse_key = key
                    self.morse_p = extras.panel_patch(mc, st.W, st.H, self.band_h, st.H / 1080.0, pimg)
                return
            live = bool(dec.key)
            wpm = round(dec.wpm) if dec.active else 0          # pas de vitesse sans CW
            info = (round(dec.freq), int(max(0, min(40, dec.tone_db))), dec.tone_db >= dec.squelch_db) \
                if mc.get("panel") else None
            spec = dec.spectrum if mc.get("spectrum") or mc.get("panel") else None
            key = (str(mc), text, wpm, live, self.band_h, extras.TOP_RESERVE[0], st.W, st.H,
                   id(spec), round(dec.freq), info)
            if key != self.morse_key:
                self.morse_key = key
                self.morse_p = extras.morse_patch(mc, st.W, st.H, self.band_h, st.H / 1080.0, text, wpm, live,
                                                  spec, dec.freq, info)
        except Exception as e:
            self.morse_p = None
            if not getattr(self, "_morse_err", False):
                self._morse_err = True
                st.journal.write(tr("Décodeur morse : erreur %s") % e)

    def _horloge(self, now):
        """0.18.0 : horloge UTC (et heure locale), redessinee seulement quand l'heure affichee change."""
        st = self.st
        hc = (st.cfg.get("images") or {}).get("horloge") or {}
        if not hc.get("enabled"):
            self.horloge_p = None
            return
        try:
            place_name = (st.cfg.get("weather") or {}).get("place", "")
            lines = extras.clock_lines(hc, now, place_name)
            key = (str(hc), str(lines), self.band_h, extras.TOP_RESERVE[0], st.W, st.H)
            if key != self.horloge_key:
                self.horloge_key = key
                self.horloge_p = extras.clock_patch(hc, st.W, st.H, self.band_h, st.H / 1080.0, now, place_name)
        except Exception as e:
            self.horloge_p = None
            if not getattr(self, "_horloge_err", False):
                self._horloge_err = True
                st.journal.write(tr("Horloge : erreur %s") % e)

    def _qimage(self, path):
        """Image chargee une seule fois (rechargee si le fichier change)."""
        try:
            mt = os.path.getmtime(path)
        except (OSError, TypeError):
            return None
        hit = self.img_cache.get(path)
        if hit and hit[0] == mt:
            return hit[1]
        img = extras.load_qimage(path)
        if len(self.img_cache) > 20:
            self.img_cache.clear()
        self.img_cache[path] = (mt, img)
        return img

    def _extras(self):
        st, cfg = self.st, self.st.cfg
        W, H, s = st.W, st.H, st.H / 1080.0
        band = self.patches[0].src.shape[0] if self.patches else 0
        # 0.9.0 : bandeau defilant en bas -> meteo et images posees au-dessus de lui
        tc = cfg.get("ticker") or {}
        th = int(max(12, int(int(tc.get("size", 34)) * s)) * 1.55) \
            if tc.get("enabled") and extras.ticker_messages(tc) else 0
        top_res = th if tc.get("position") == "haut" else 0
        extras.TOP_RESERVE[0] = top_res
        if tc.get("position") != "haut":
            band += th
        wcfg, icfg = cfg.get("weather", {}), cfg.get("images", {})
        logo, slide = icfg.get("logo", {}), icfg.get("slideshow", {})
        colle = icfg.get("colle") or {}
        bulle = icfg.get("bulle") or {}
        slide_file = self.slides.current(slide.get("folder", ""), int(slide.get("interval", 10))) \
            if slide.get("enabled") and slide.get("folder") else None
        # aucune camera activee (scene camera, ou ecran indisponible) : le diaporama prend tout l'ecran
        self.slide_full = slide_file if (not cfg.get("active_cameras") and
                                         (cfg.get("scene", "camera") == "camera" or st.screen_frame() is None)) \
            else None
        if self.slide_full:
            slide_file = None                 # pas de petit encadre en double
        wx = getattr(st, "weather", None)
        key = (self.slide_full is not None, band, top_res, wcfg.get("enabled"), wx.version if wx else 0, str(wcfg.get("show")), wcfg.get("corner"),
               str(wcfg.get("pos")), wcfg.get("scale"), wcfg.get("opacity"), wcfg.get("text_color"), str(logo), slide_file, str(slide),
               str(bulle))
        if key == self.extra_key:
            self._colle(colle, W, H, band, s)
            return
        self.extra_key = key
        out = []
        self.weather_p = None
        if wcfg.get("enabled") and wx and wx.data:
            self.weather_p = extras.weather_patch(wx.data, wcfg.get("show", {}), wcfg.get("corner", "haut-gauche"),
                                                  W, H, band, s, wcfg.get("pos"),
                                                  int(wcfg.get("scale", 100)) / 100.0,
                                                  int(wcfg.get("opacity", 100)),
                                                  wcfg.get("text_color", ""))
        hits = {}
        if self.weather_p:
            hits["weather"] = self.weather_p
        if logo.get("enabled") and logo.get("path"):
            lp = extras.image_patch(self._qimage(logo["path"]), logo.get("corner", "bas-droite"),
                                    int(logo.get("size", 15)), int(logo.get("opacity", 100)), W, H, band, s,
                                    frame=False, pos=logo.get("pos"))
            out.append(lp)
            if lp:
                hits["logo"] = lp
        if slide_file:
            sp = extras.image_patch(self._qimage(slide_file), slide.get("corner", "bas-gauche"),
                                    int(slide.get("size", 25)), 100, W, H, band, s, frame=True, pos=slide.get("pos"))
            out.append(sp)
            if sp:
                hits["slideshow"] = sp
        out.append("colle")                                # 0.14.0 : image collee (Ctrl+V), posee par _colle
        if bulle.get("enabled"):                           # 0.16.0 : bulle de texte
            bp, bbox, self.bubble_tip = extras.bubble_patch(bulle, W, H, band, s)
            out.append(bp)
        else:
            bbox, self.bubble_tip = None, None
        out.append(self.weather_p)            # la meteo par-dessus les images
        self.extra_list = out
        # zones (x, y, largeur, hauteur) pour les deplacer a la souris dans l'apercu
        self.base_boxes = {k: (p.x, p.y, p.src.shape[1], p.src.shape[0]) for k, p in hits.items()}
        if bbox:                              # 0.16.1 : la bulle seule (sa pointe a sa propre poignee)
            self.base_boxes["bulle"] = bbox
        self.band_h = band
        self.colle_key = None
        self._colle(colle, W, H, band, s)

    def _colle_image(self, path):
        """Image collee : fixe (PNG...) ou GIF anime (0.17.0), relue si le fichier change."""
        try:
            mt = os.path.getmtime(path)
        except (OSError, TypeError):
            return None
        if not path.lower().endswith(".gif"):
            return self._qimage(path)
        if not (self.colle_anim and self.colle_anim[:2] == (path, mt)):
            self.colle_anim = (path, mt, extras.AnimatedImage(path))
            self.colle_cache = {}
        return self.colle_anim[2]

    def _colle(self, colle, W, H, band, s):
        """Pose l'image collee a sa place dans la liste (pour un GIF : l'image du moment)."""
        self.colle_args = (colle, W, H, band, s)
        img, idx = None, 0
        if colle.get("enabled") and colle.get("path"):
            img = self._colle_image(colle["path"])
            if isinstance(img, extras.AnimatedImage):
                idx = img.index()
        key = (str(colle), band, extras.TOP_RESERVE[0], id(img), idx)
        if key == self.colle_key:
            return
        self.colle_key = key
        cp = None
        if isinstance(img, extras.AnimatedImage):
            ck = key[:4] + (idx,)
            cp = self.colle_cache.get(ck)
            if cp is None and img.frames:
                cp = extras.image_patch(img.frames[idx], colle.get("corner", "centre"), int(colle.get("size", 30)),
                                        int(colle.get("opacity", 100)), W, H, band, s, frame=False,
                                        pos=colle.get("pos"))
                if len(self.colle_cache) > 64:          # gros GIF : on ne garde pas tout en memoire
                    self.colle_cache.clear()
                self.colle_cache[ck] = cp
        elif img is not None:
            cp = extras.image_patch(img, colle.get("corner", "centre"), int(colle.get("size", 30)),
                                    int(colle.get("opacity", 100)), W, H, band, s, frame=False, pos=colle.get("pos"))
        self.extra_patches = [cp if p == "colle" else p for p in self.extra_list
                              if p is not None and not (p == "colle" and cp is None)]
        self.hit_boxes = dict(self.base_boxes)
        if cp is not None:
            self.hit_boxes["colle"] = (cp.x, cp.y, cp.src.shape[1], cp.src.shape[0])

    def _full_slide(self):
        """Image du diaporama en plein ecran (entiere, fond sombre), avec un fondu de 0,5 s."""
        path = self.slide_full
        W, H = self.st.W, self.st.H
        cur = self.full_cache.get(path)
        if cur is None:
            img = self._qimage(path)
            if img is None:
                return None
            # l'image entiere au-dessus du bandeau des postes (rien de cache)
            band = self.patches[0].src.shape[0] if self.patches else 0
            cur = np.empty((H, W, 3), np.uint8)
            cur[:] = FOND
            cur[:H - band] = fit(extras.qimage_to_bgr(img), W, H - band, cover=False)
            if len(self.full_cache) > 6:
                self.full_cache.clear()
            self.full_cache[path] = cur
        prev, prev_path, t0 = self.fade
        if prev_path != path:
            last = getattr(self, "last_full", None)
            self.fade = (last, path, time.time())
            prev, t0 = last, time.time()
        a = (time.time() - t0) / 0.5
        out = cur.copy() if (prev is None or a >= 1) else cv2.addWeighted(prev, 1 - a, cur, a, 0)
        self.last_full = cur
        return out

    def _pause_area(self):
        """Zone libre pour l'ecran de pause : au-dessus du bandeau, et sans la meteo."""
        H = self.st.H
        band = self.patches[0].src.shape[0] if self.patches else 0
        top, bot = 0, H - band
        wp = getattr(self, "weather_p", None)
        if wp is not None:
            wy, wh = wp.y, wp.src.shape[0]
            if wy < bot and wy + wh > top:
                m = int(H * 0.015)
                above, below = (top, wy - m), (wy + wh + m, bot)
                top, bot = max(above, below, key=lambda z: z[1] - z[0])
        return top, bot

    def _pause(self):
        """Image plein ecran de la pause (calculee une fois)."""
        cfg = self.st.cfg
        pz = cfg.get("images", {}).get("pause", {})
        from .theme import band_color
        call_col = band_color(cfg.get("appearance", {}), "call_color")
        area = self._pause_area()
        pic = pz.get("logo") or pz.get("path")
        t1 = pz.get("text1", extras.PAUSE_TEXT1)
        t2 = pz.get("text2", extras.PAUSE_TEXT2)
        key = (pic, t1, t2, cfg.get("callsign"), cfg.get("locator"), self.st.W, self.st.H,
               call_col.name() if call_col else None, area)
        if self.pause_cache[0] != key:
            self.pause_cache = (key, extras.pause_frame(pic, cfg.get("callsign", ""), self.st.W, self.st.H,
                                                        call_col, cfg.get("locator", ""), area, t1, t2))
        return self.pause_cache[1].copy()

    def compose(self):
        st, W, H = self.st, self.st.W, self.st.H
        self._overlay()
        band = self.patches[0].src.shape[0] if self.patches else 0
        scene = st.cfg.get("scene", "camera")
        cams = st.camera_frames(flow=True)
        scr = st.screen_frame()
        top_h = H - band          # zone au-dessus du bandeau pour les scenes avec l'ecran
        no_cam = tr("Camera desactivee") if not cams else tr("Camera non disponible")

        if st.cfg.get("images", {}).get("pause", {}).get("active"):
            out = self._pause()
            self._cadre(out, band)
            if getattr(self, "weather_p", None):
                self.weather_p.blend(out)          # la meteo reste visible pendant la pause
            if self.horloge_p is not None:
                self.horloge_p.blend(out)          # 0.18.0 : l'horloge aussi
            if self.morse_p is not None:
                self.morse_p.blend(out)            # 0.19.0 : et le morse
            if self.tchat_p is not None:
                self.tchat_p.blend(out)            # 0.22.0 : et le message du tchat
            self._ticker(out, band)                # le bandeau defilant reste aussi pendant la pause
            self._reactions(out, band)
            for p in self.patches:
                p.blend(out)
            self.cam_rects = []
            return out

        boxes_pip = {}
        cam_rects = []           # 0.12.0 : zone de chaque camera, dans l'ordre de cams (zoom a la souris)

        def cam_box(img, w, h, cover):
            return fit(img, w, h, cover) if img is not None else placeholder(w, h, tr("Camera non disponible"))

        if scene == "camera" or scr is None:
            if not cams:
                # aucune camera activee : diaporama plein ecran, sinon ecran « Je reviens »
                out = self._full_slide() if self.slide_full else None
                if out is None:
                    out = self._pause()
            elif all(c is None for c in cams):
                out = placeholder(W, H, no_cam)
            elif len(cams) == 1:
                out = fit(cams[0], W, H, cover=True)
                cam_rects = [(0, 0, W, H)]
            elif st.cfg.get("dual_layout") == "pip":
                # B : grande camera + petite(s) camera(s), en bas a droite par defaut, deplacables a la souris
                out = cam_box(cams[0], W, H, True)
                cam_rects = [(0, 0, W, H)]
                m = int(H * 0.035)
                b = max(2, H // 360)
                right = W - m                                     # bord droit de la petite suivante
                for key, img in zip(("pip", "pip2"), cams[1:3]):
                    pc = st.cfg.get(key) or {}
                    pw = int(W * max(10, min(60, int(pc.get("size", 30 if key == "pip" else 24)))) / 100)
                    ph = int(pw * 9 / 16)
                    pos = pc.get("pos")
                    if pos:
                        x0, y0 = int(pos[0] * W), int(pos[1] * H)
                    else:
                        x0, y0 = right - pw, top_h - ph - m
                    right = x0 - m
                    x0 = max(b, min(W - pw - b, x0))
                    y0 = max(b, min(max(b, top_h - ph - b), y0))
                    boxes_pip[key] = (x0, y0, pw, ph)
                    cam_rects.append((x0, y0, pw, ph))
                    out[y0 - b:y0 + ph + b, x0 - b:x0 + pw + b] = (151, 220, 61)
                    out[y0:y0 + ph, x0:x0 + pw] = cam_box(img, pw, ph, True)
            elif len(cams) == 2:
                # A : cote a cote 50/50, chaque image remplit sa moitie
                out = np.empty((H, W, 3), np.uint8)
                out[:, :W // 2] = cam_box(cams[0], W // 2, H, True)
                out[:, W // 2:] = cam_box(cams[1], W - W // 2, H, True)
                out[:, W // 2 - 1:W // 2 + 1] = (24, 18, 14)
                cam_rects = [(0, 0, W // 2, H), (W // 2, 0, W - W // 2, H)]
            else:
                # A (3 cameras) : une grande a gauche (2/3), deux petites l'une sur l'autre a droite
                out = np.empty((H, W, 3), np.uint8)
                bw = W * 2 // 3
                hh = H // 2
                out[:, :bw] = cam_box(cams[0], bw, H, True)
                out[:hh, bw:] = cam_box(cams[1], W - bw, hh, True)
                out[hh:, bw:] = cam_box(cams[2], W - bw, H - hh, True)
                out[:, bw - 1:bw + 1] = (24, 18, 14)
                out[hh - 1:hh + 1, bw:] = (24, 18, 14)
                cam_rects = [(0, 0, bw, H), (bw, 0, W - bw, hh), (bw, hh, W - bw, H - hh)]
        else:
            # ecran a gauche ; a droite 0, 1 ou 2 cameras (C : l'une au-dessus de l'autre)
            out = np.empty((H, W, 3), np.uint8)
            out[:] = FOND
            if not cams:
                out[:top_h] = fit(scr, W, top_h, cover=False)
            else:
                sw = int(W * 0.64)
                out[:top_h, :sw] = fit(scr, sw, top_h, cover=False)
                if len(cams) == 1:
                    out[:top_h, sw:] = cam_box(cams[0], W - sw, top_h, False)
                    cam_rects = [(sw, 0, W - sw, top_h)]
                else:
                    # 2 ou 3 cameras l'une au-dessus de l'autre
                    n = len(cams)
                    for i, img in enumerate(cams):
                        y0, y1 = top_h * i // n, top_h * (i + 1) // n
                        out[y0:y1, sw:] = cam_box(img, W - sw, y1 - y0, True)
                        cam_rects.append((sw, y0, W - sw, y1 - y0))
                        if i:
                            out[y0 - 1:y0 + 1, sw:] = FOND

        self._cadre(out, band)
        for p in self.extra_patches:
            p.blend(out)
        if self.morse_p is not None:                 # 0.19.0 : texte morse decode
            self.morse_p.blend(out)
        if self.horloge_p is not None:               # 0.18.0 : horloge UTC
            self.horloge_p.blend(out)
        if self.tchat_p is not None:                 # 0.22.0 : message du tchat Twitch
            self.tchat_p.blend(out)
        self._ticker(out, band)
        self._reactions(out, band)
        for p in self.patches:                       # bandeau et ON AIR toujours au-dessus
            p.blend(out)
        self.pip_boxes = boxes_pip
        shown = getattr(st, "shown_cams", None) or []
        self.cam_rects = [(idx, r) for idx, r in zip(shown, cam_rects)]
        return out

    def _ticker(self, out, band):
        """0.9.0 : bandeau defilant (une erreur ne doit pas gacher l'image)."""
        try:
            st = self.st
            tp = self.ticker.patch(st.cfg.get("ticker") or {}, st.W, st.H, band, st.H / 1080.0)
            if tp is not None:
                tp.blend(out)
        except Exception as e:
            if not getattr(self, "_ticker_err", False):
                self._ticker_err = True
                st.journal.write(tr("Bandeau défilant : erreur %s") % e)

    def _cadre(self, out, band):
        """0.11.0 : contour decoratif autour de l'image (sous la meteo, les images et les bandeaux)."""
        try:
            st = self.st
            fc = st.cfg.get("frame") or {}
            if not fc.get("enabled"):
                return
            tc = st.cfg.get("ticker") or {}
            top, bottom = 0, st.H - band
            if tc.get("enabled") and extras.ticker_messages(tc):
                th = int(max(12, int(int(tc.get("size", 34)) * st.H / 1080.0)) * 1.55)
                if tc.get("position") == "haut":
                    top = th
                else:
                    bottom -= th
            for p in self.frame.patches(fc, st.W, st.H, top, bottom, st.H / 1080.0, st.cfg.get("callsign", "")):
                p.blend(out)
        except Exception as e:
            if not getattr(self, "_frame_err", False):
                self._frame_err = True
                st.journal.write(tr("Contour : erreur %s") % e)

    def _reactions(self, out, band):
        """0.10.0 : emoticones animees lancees par les boutons de reaction."""
        if not self.reactions.busy():
            return
        try:
            st = self.st
            tc = st.cfg.get("ticker") or {}
            if tc.get("enabled") and tc.get("position") != "haut" and extras.ticker_messages(tc):
                band += self.ticker.h                # elles partent au-dessus du bandeau defilant
            for p in self.reactions.patches(st.cfg.get("emotes"), st.W, st.H, band, st.H / 1080.0):
                p.blend(out)
        except Exception as e:
            if not getattr(self, "_emote_err", False):
                self._emote_err = True
                st.journal.write(tr("Réactions : erreur %s") % e)

    def boxes(self):
        """Zones deplacables a la souris (x, y, largeur, hauteur) : meteo, images, camera incrustee."""
        b = dict(self.hit_boxes)
        b.update(getattr(self, "pip_boxes", None) or {})
        hp = self.horloge_p
        if hp is not None:
            b["horloge"] = (hp.x, hp.y, hp.src.shape[1], hp.src.shape[0])
        mp = self.morse_p
        if mp is not None:
            b["morse"] = (mp.x, mp.y, mp.src.shape[1], mp.src.shape[0])
        cp = self.tchat_p
        if cp is not None:
            b["tchat"] = (cp.x, cp.y, cp.src.shape[1], cp.src.shape[0])
        return b

    def camera_at(self, x, y):
        """0.12.0 : numero de la camera sous le point (x, y) de l'image, et sa zone (la plus au-dessus)."""
        for idx, r in reversed(getattr(self, "cam_rects", None) or []):
            if r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3]:
                return idx, r
        return None
