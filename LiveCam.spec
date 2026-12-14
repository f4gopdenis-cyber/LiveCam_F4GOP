# -*- mode: python ; coding: utf-8 -*-
# LiveCam F4GOP : programme « en dossier », comme TxPix (demarrage rapide) :
#   dist/LiveCam_F4GOP/LiveCam_F4GOP.exe + dist/LiveCam_F4GOP/_internal/
# Publie dans LiveCam_F4GOP_Windows.zip. Hamlib (rigctld + DLL) integre s'il est dans hamlib_bin.
import glob, os, sys
from PyInstaller.utils.hooks import collect_data_files

# Windows 7 / 8 (Python 3.8, PyInstaller 5) : tout a plat a cote de l'exe, avec la CRT universelle
# (absente de beaucoup de Windows 7) et FFmpeg (pas de winget sous Windows 7).
LEGACY = sys.version_info < (3, 9)
hamlib = [(f, "hamlib") for f in glob.glob(os.path.join("hamlib_bin", "*")) if os.path.isfile(f)]
if LEGACY:
    hamlib += [(f, ".") for f in glob.glob("ucrt/*.dll")]
# 0.7.2 : FFmpeg fourni aussi dans la version Windows 10/11 (plus de winget à taper)
hamlib += [(f, ".") for f in glob.glob("ffmpeg_bin/*.exe")]
datas = collect_data_files("certifi") + [("CHANGELOG.md", "."), ("README.md", "."), ("THIRD_PARTY.md", "."),
                                         ("LICENSE", "."),
                                         ("stationlive/assets", "stationlive/assets"),
                                         ("stationlive/lang", "stationlive/lang")]

a = Analysis(["station_live.py"], pathex=["."], binaries=hamlib, datas=datas,
             hiddenimports=["certifi", "serial.tools.list_ports"],
             excludes=["tkinter", "scipy", "matplotlib", "pandas", "IPython", "pytest"])


def _keep(entry):
    name = entry[0].replace("\\", "/")
    if "portaudio-binaries" in name and not name.endswith("libportaudio64bit.dll"):
        return False                      # ARM, 32 bits et ASIO inutiles (comme TxPix)
    return True


a.binaries = [b for b in a.binaries if _keep(b)]
a.datas = [d for d in a.datas if _keep(d)]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="LiveCam_F4GOP",
          console=bool(os.environ.get("STATIONLIVE_CONSOLE")), icon="stationlive/assets/livecam.ico", strip=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="LiveCam_F4GOP")

# 0.7.1 : le guide d'installation (PDF) bien visible, à côté de LiveCam_F4GOP.exe
import shutil  # noqa: E402
for _pdf in glob.glob(os.path.join("docs", "LiveCam_F4GOP_Installation_*.pdf")):
    shutil.copy(_pdf, os.path.join(DISTPATH, "LiveCam_F4GOP"))
