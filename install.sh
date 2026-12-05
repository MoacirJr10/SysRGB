#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if (( EUID == 0 )); then
    echo 'Execute sem sudo. Instale os pacotes do sistema separadamente, se necessário.' >&2
    exit 1
fi
python3 -c 'import tkinter' || { echo 'Instale Python 3.10+, venv e Tkinter. No Ubuntu/Debian: sudo apt install python3-venv python3-tk' >&2; exit 1; }
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -c 'import tkinter, openrgb; print("Dependências OK")'
.venv/bin/python scripts/install_desktop.py
echo 'Pronto. Abra SysRGB no menu ou execute: sysrgb --demo'
