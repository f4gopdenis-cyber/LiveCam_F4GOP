# -*- coding: utf-8 -*-
"""Liste des cameras et des ecrans disponibles."""
import re
import subprocess
import sys

from .encoder import NO_WINDOW, find_ffmpeg


def _linux_cameras():
    """Cameras V4L2 (/dev/videoN) qui donnent des images (pas les entrees « metadata »)."""
    import glob
    import os
    out = []
    for d in sorted(glob.glob("/sys/class/video4linux/video*"), key=lambda x: int(re.sub(r"\D", "", x) or 0)):
        n = int(re.sub(r"\D", "", os.path.basename(d)) or 0)
        try:
            idx = open(os.path.join(d, "index")).read().strip()
        except OSError:
            idx = "0"
        if idx != "0":
            continue
        try:
            name = open(os.path.join(d, "name")).read().strip()
        except OSError:
            name = "/dev/video%d" % n
        out.append((n, name))
    return out


def list_cameras():
    """[(numero, nom)] : cameras DirectShow sous Windows (dans l'ordre d'OpenCV), V4L2 sous Linux."""
    if sys.platform.startswith("linux"):
        return _linux_cameras()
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
    return list(enumerate(names))


def list_monitors():
    try:
        import mss
        with mss.mss() as sct:
            return [(i, m["width"], m["height"]) for i, m in enumerate(sct.monitors) if i > 0]
    except Exception:
        return []
