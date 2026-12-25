@echo off
cd /d "%~dp0"
py -m pip install -r requirements.txt
copy /y dogrou.pyw dogrou.py
py -m PyInstaller --noconfirm --onefile --windowed --name Dogrou --icon dogrou.ico --version-file version_windows.txt dogrou.py
echo Resultat : dist\Dogrou.exe
pause
