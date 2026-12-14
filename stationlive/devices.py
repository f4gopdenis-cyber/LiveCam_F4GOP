# -*- coding: utf-8 -*-
"""Liste des cameras et des ecrans disponibles."""
import re
import subprocess
import sys

from .encoder import NO_WINDOW, find_ffmpeg


def list_cameras():
    """Cameras DirectShow (webcams USB, cartes de capture, cameras virtuelles), dans l'ordre d'OpenCV."""
    if sys.platform != "win32":
        return []
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        return []
    try:
        r = subprocess.run([ffmpeg, "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
                           capture_output=True, timeout=15, creationflags=NO_WINDOW)
    except Exception:
        return []
    text = r.stderr.decode("utf-8", "replace")
    names = re.findall(r'"([^"]+)"\s*\(video\)', text)
    if not names:  # ancien format de FFmpeg : sections video / audio
        section = None
        for line in text.splitlines():
            if "DirectShow video devices" in line:
                section = "video"
            elif "DirectShow audio devices" in line:
                section = "audio"
            elif section == "video" and "Alternative name" not in line:
                m = re.search(r'"([^"]+)"', line)
                if m:
                    names.append(m.group(1))
    return names


def list_monitors():
    try:
        import mss
        with mss.mss() as sct:
            return [(i, m["width"], m["height"]) for i, m in enumerate(sct.monitors) if i > 0]
    except Exception:
        return []
