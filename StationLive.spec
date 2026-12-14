# -*- mode: python ; coding: utf-8 -*-
# Station Live F4GOP : un seul fichier StationLive_F4GOP.exe (comme HFImage).
# Hamlib (rigctld + ses DLL) est integre s'il a ete place dans le dossier hamlib_bin
# (fait automatiquement par build_exe.bat et par la fabrication sur GitHub).
import glob, os
hamlib = [(f, "hamlib") for f in glob.glob(os.path.join("hamlib_bin", "*")) if os.path.isfile(f)]

a = Analysis(["station_live.py"], pathex=["."], binaries=hamlib, datas=[],
             hiddenimports=["certifi"], excludes=["tkinter"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="StationLive_F4GOP", debug=False, strip=False,
          upx=False, console=False, disable_windowed_traceback=False)
