@echo off
cd /d "%~dp0"
python -m pip install pyinstaller pywebview pillow
set K=
if exist kaisa.png set K=--add-data "kaisa.png;."
python -m PyInstaller --noconfirm --onefile --windowed --name Broom --icon icon.ico --add-data "icon.png;." --add-data "giao_dien.html;." --add-data "fonts;fonts" %K% broom_web.py
pause
