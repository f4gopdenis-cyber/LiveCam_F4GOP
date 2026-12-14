@echo off
REM Fabrication locale de StationLive_F4GOP.exe (la version publiee est fabriquee par GitHub)
python -m pip install --upgrade -r requirements.txt pyinstaller

REM ---- Hamlib (rigctld) integre dans l'exe : meme version que la liste des postes (comme TxPix)
set HL_VER=4.7.2
if exist hamlib_bin\rigctld.exe goto :hamlib_ok
for /d %%D in ("%ProgramFiles%\hamlib-w64-*") do (
  if exist "%%D\bin\rigctld.exe" (
    xcopy /E /I /Y "%%D\bin" hamlib_bin >nul
    echo Hamlib copie depuis %%D
    goto :hamlib_ok
  )
)
echo Telechargement de Hamlib %HL_VER% depuis github.com/Hamlib ...
curl -L -f -o "%TEMP%\hamlib-w64-%HL_VER%.zip" https://github.com/Hamlib/Hamlib/releases/download/%HL_VER%/hamlib-w64-%HL_VER%.zip
if errorlevel 1 goto :hamlib_ko
powershell -NoProfile -Command "Expand-Archive -Force '%TEMP%\hamlib-w64-%HL_VER%.zip' '%TEMP%\hamlib_sl'; $b = Get-ChildItem '%TEMP%\hamlib_sl' -Recurse -Filter rigctld.exe | Select-Object -First 1; Copy-Item (Join-Path $b.DirectoryName '*') hamlib_bin -Force -Recurse"
if exist hamlib_bin\rigctld.exe goto :hamlib_ok
:hamlib_ko
echo ATTENTION : Hamlib non integre (seuls les postes en methode Hamlib en ont besoin).
:hamlib_ok
if not exist hamlib_bin mkdir hamlib_bin

python -m PyInstaller --noconfirm StationLive.spec
echo.
echo Termine : dist\StationLive_F4GOP\StationLive_F4GOP.exe (dossier a garder en entier)
echo (FFmpeg n'est pas integre : installez-le avec  winget install Gyan.FFmpeg)
pause
