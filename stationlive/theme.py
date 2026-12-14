# -*- coding: utf-8 -*-
"""Themes de couleurs du programme (onglet Apparence)."""
from PySide6.QtGui import QColor, QPalette

# fond, zones de saisie, texte, accent, couleur secondaire (titres), texte discret
THEMES = {
    "Système (Windows)": None,
    "Sombre": {"bg": "#202020", "base": "#191919", "text": "#E6E6E6", "accent": "#3DDC97",
               "title": "#E6E6E6", "button": "#2D2D2D"},
    "Clair": {"bg": "#F0F0F0", "base": "#FFFFFF", "text": "#1E1E1E", "accent": "#1D9E75",
              "title": "#1E1E1E", "button": "#E4E4E4"},
    "Bleu Kenwood": {"bg": "#0B2A5B", "base": "#08204A", "text": "#E8F0FF", "accent": "#3EC6FF",
                     "title": "#9FD8FF", "button": "#123A78"},
    "Néon (style TxPix)": {"bg": "#0A0A16", "base": "#05050D", "text": "#E0F7FF", "accent": "#00F0FF",
                           "title": "#FF2BD6", "button": "#12122A", "neon": True},
}
CUSTOM = "Personnalisé"
STREAM_BAND_BG = "#0A1018"      # fond (fixe) du bandeau du direct


# ---------------------------------------------------------------- lisibilite
def _lum(col):
    """Luminance relative (norme d'accessibilite WCAG)."""
    def ch(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    c = QColor(col)
    return 0.2126 * ch(c.red()) + 0.7152 * ch(c.green()) + 0.0722 * ch(c.blue())


def contrast(a, b):
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def best_text(bg):
    """Texte presque noir ou presque blanc : celui qui se lit le mieux sur bg."""
    return "#141414" if contrast("#141414", bg) >= contrast("#F2F2F2", bg) else "#F2F2F2"


def ensure_contrast(col, bg, ratio=4.5):
    """Eclaircit ou fonce col (en gardant sa teinte) jusqu'a etre lisible sur bg."""
    col = QColor(col).name()
    if contrast(col, bg) >= ratio:
        return col
    toward_white = _lum(bg) < 0.18
    c = QColor(col)
    h, s_, l, a = c.getHslF()
    h = max(h, 0.0)
    for i in range(1, 41):
        nl = min(1.0, l + (1 - l) * i / 40) if toward_white else max(0.0, l * (1 - i / 40))
        cand = QColor.fromHslF(h, s_, nl).name()
        if contrast(cand, bg) >= ratio:
            return cand
    return best_text(bg)


def mix(a, b, t):
    a, b = QColor(a), QColor(b)
    return QColor(int(a.red() + (b.red() - a.red()) * t), int(a.green() + (b.green() - a.green()) * t),
                  int(a.blue() + (b.blue() - a.blue()) * t)).name()


def _finish(c):
    """Complete un theme : couleurs derivees, toutes verifiees lisibles sur le fond."""
    bg = c["bg"]
    c["text"] = ensure_contrast(c["text"], bg, 4.5)
    c["title"] = ensure_contrast(c.get("title", c["text"]), bg, 4.5)
    c["accent"] = ensure_contrast(c["accent"], bg, 3.0)
    c["muted"] = ensure_contrast(mix(c["text"], bg, 0.4), bg, 4.5)
    c["border"] = mix(c["text"], bg, 0.7)
    c["danger"] = ensure_contrast("#FF3B3B", bg, 4.5)
    c["warning"] = ensure_contrast("#FF9F1C", bg, 4.5)
    c["base_text"] = ensure_contrast(c["text"], c["base"], 4.5)
    c["button_text"] = ensure_contrast(c["text"], c["button"], 4.5)
    return c


def theme_colors(app_cfg):
    """Couleurs du theme choisi (None = couleurs de Windows)."""
    name = app_cfg.get("theme", "Système (Windows)")
    if name == CUSTOM:
        cu = app_cfg.get("custom", {})
        bg = cu.get("bg", "#202020")
        dark = _lum(bg) < 0.18
        c = {"bg": bg,
             "text": best_text(bg) if cu.get("auto_text", True) else cu.get("text", best_text(bg)),
             "accent": cu.get("accent", "#3DDC97"),
             "base": QColor(bg).darker(130).name() if dark else QColor(bg).lighter(108).name()
             if QColor(bg).lightness() < 245 else "#FFFFFF",
             "button": QColor(bg).lighter(140).name() if dark else QColor(bg).darker(108).name()}
        c["title"] = c["text"]
        return _finish(c)
    base = THEMES.get(name)
    return _finish(dict(base)) if base else None


_ORIGINAL = {}


def remember_system_look(app):
    """A appeler une fois au lancement : memorise le style et les couleurs de Windows
    (mode clair ou sombre) pour pouvoir les remettre exactement."""
    _ORIGINAL["style"] = app.style().objectName()
    _ORIGINAL["palette"] = QPalette(app.palette())


def system_colors(app=None):
    """Couleurs de Windows, completees comme un theme (pour les textes discrets, l'apercu...)."""
    pal = _ORIGINAL.get("palette") or (app.palette() if app else QPalette())
    return _finish({"bg": pal.window().color().name(), "base": pal.base().color().name(),
                    "button": pal.button().color().name(), "text": pal.windowText().color().name(),
                    "accent": "#1D9E75" if pal.window().color().lightness() > 128 else "#3DDC97"})


def apply_theme(app, app_cfg, default_style=None):
    """Applique le theme a toute l'application."""
    if not _ORIGINAL:
        remember_system_look(app)
    c = theme_colors(app_cfg)
    if c is None:
        # theme Systeme : exactement le style et les couleurs de Windows du lancement
        app.setStyle(_ORIGINAL["style"] or default_style)
        app.setPalette(_ORIGINAL["palette"])
        c = system_colors(app)
        app.setStyleSheet(f"""QLabel[role="hint"] {{ color: {c['muted']}; }}""")
        return c
    app.setStyle("Fusion")
    pal = QPalette()
    for role, key in ((QPalette.Window, "bg"), (QPalette.Base, "base"), (QPalette.AlternateBase, "button"),
                      (QPalette.Button, "button"), (QPalette.WindowText, "text"), (QPalette.Text, "base_text"),
                      (QPalette.ButtonText, "button_text"), (QPalette.ToolTipBase, "base"),
                      (QPalette.ToolTipText, "base_text"), (QPalette.PlaceholderText, "muted")):
        pal.setColor(role, QColor(c[key]))
    pal.setColor(QPalette.Highlight, QColor(c["accent"]))
    hl = QColor(c["accent"])
    pal.setColor(QPalette.HighlightedText, QColor("#000000") if hl.lightness() > 140 else QColor("#FFFFFF"))
    pal.setColor(QPalette.Mid, QColor(c["border"]))
    for grp in (QPalette.Disabled,):
        pal.setColor(grp, QPalette.WindowText, QColor(c["muted"]))
        pal.setColor(grp, QPalette.ButtonText, QColor(c["muted"]))
        pal.setColor(grp, QPalette.Text, QColor(c["muted"]))
    app.setPalette(pal)
    acc, title = c["accent"], c["title"]
    # cases a cocher et boutons radio toujours visibles, quel que soit le fond
    common = f"""
        QLabel[role="hint"] {{ color: {c['muted']}; }}
        QCheckBox::indicator, QRadioButton::indicator {{ width: 13px; height: 13px;
            border: 1px solid {c['muted']}; background: {c['base']}; }}
        QRadioButton::indicator {{ border-radius: 7px; }}
        QCheckBox::indicator:checked, QRadioButton::indicator:checked {{ background: {acc}; border: 1px solid {acc}; }}
        QComboBox QAbstractItemView {{ background: {c['base']}; color: {c['base_text']};
            selection-background-color: {acc}; }}
    """
    if c.get("neon"):
        sheet = f"""
        QGroupBox {{ border: 1px solid {acc}; border-radius: 6px; margin-top: 10px; padding-top: 6px; }}
        QGroupBox::title {{ subcontrol-origin: margin; left: 8px; padding: 0 4px; color: {title}; font-weight: bold; }}
        QPushButton {{ border: 1px solid {acc}; border-radius: 5px; padding: 4px 10px; color: {acc}; background: {c['button']}; }}
        QPushButton:hover {{ background: #1C1C3C; }}
        QComboBox, QLineEdit, QSpinBox {{ border: 1px solid #3A3A6A; border-radius: 4px; padding: 2px 4px; }}
        QProgressBar {{ border: 1px solid #3A3A6A; border-radius: 3px; background: {c['base']}; }}
        QProgressBar::chunk {{ background: #39FF14; }}
        QTabBar::tab:selected {{ color: {acc}; }}
        QPushButton:disabled {{ color: {c['muted']}; border-color: {c['border']}; }}
        """
    else:
        sheet = f"""
        QGroupBox::title {{ color: {title}; }}
        QProgressBar::chunk {{ background: {acc}; }}
        """
    app.setStyleSheet(common + sheet)
    return c


def accent_color(app_cfg, c=None):
    c = c or theme_colors(app_cfg)
    return QColor(c["accent"]) if c else QColor(61, 220, 151)


def freq_color(app_cfg, where, bg=None):
    """Couleur de la frequence ('window' ou 'stream'), rendue lisible sur son fond.
    None = couleur normale du texte."""
    if not app_cfg.get("freq_color"):
        return None
    if where == "window" and not app_cfg.get("freq_in_window", True):
        return None
    if where == "stream" and not app_cfg.get("freq_in_stream", True):
        return None
    fond = STREAM_BAND_BG if where == "stream" else (bg or "#202020")
    return QColor(ensure_contrast(app_cfg["freq_color"], fond, 4.5))


def band_color(app_cfg, key):
    """Couleur de l'indicatif ('call_color') ou du locator ('loc_color') dans le bandeau,
    rendue lisible sur son fond sombre. None = couleur d'origine."""
    col = app_cfg.get(key)
    if not col:
        return None
    return QColor(ensure_contrast(col, STREAM_BAND_BG, 4.5))
