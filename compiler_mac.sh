#!/bin/sh
# À lancer SUR un Mac :  sh compiler_mac.sh
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt pillow
cp dogrou.pyw dogrou.py
.venv/bin/pyinstaller --noconfirm --windowed --name Dogrou --icon dogrou.png dogrou.py
echo "Résultat : dist/Dogrou.app"
