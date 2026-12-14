# -*- mode: python ; coding: utf-8 -*-
# Station Live F4GOP : programme « en dossier », comme TxPix (demarrage rapide) :
#   dist/StationLive_F4GOP/StationLive_F4GOP.exe + dist/StationLive_F4GOP/_internal/
# Publie dans StationLive_F4GOP_Windows.zip. Hamlib (rigctld + DLL) integre s'il est dans hamlib_bin.
import glob, os
from PyInstaller.utils.hooks import collect_data_files

hamlib = [(f, "hamlib") for f in glob.glob(os.path.join("hamlib_bin", "*")) if os.path.isfile(f)]
datas = collect_data_files("certifi") + [("CHANGELOG.md", "."), ("README.md", "."), ("THIRD_PARTY.md", "."),
                                         ("LICENSE", ".")]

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
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="StationLive_F4GOP",
          console=bool(os.environ.get("STATIONLIVE_CONSOLE")), strip=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="StationLive_F4GOP")
