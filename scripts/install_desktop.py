#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Instala um atalho local sem caminhos particulares no repositório."""
import os
from pathlib import Path
import shlex
ROOT=Path(__file__).resolve().parents[1]


def launcher(root):
    return '#!/usr/bin/env bash\nset -euo pipefail\nroot='+shlex.quote(str(root))+'\nif [[ ${1:-} == atualizar ]]; then\n    shift\n    exec /usr/bin/bash "$root/update.sh" "$@"\nfi\nexec /usr/bin/bash "$root/start.sh" "$@"\n'


def desktop_quote(path):
    # Escape as regras de Exec do Desktop Entry, que não são regras de shell.
    return '"'+str(path).replace('\\','\\\\').replace('"','\\"').replace('`','\\`').replace('$','\\$').replace('%','%%')+'"'


def install(root=ROOT, home=None):
    home=Path(home) if home else Path.home()
    bin_dir=home/'.local/bin';bin_dir.mkdir(parents=True,exist_ok=True)
    command=bin_dir/'sysrgb';command.write_text(launcher(root));command.chmod(0o755)
    desktop=home/'.local/share/applications';desktop.mkdir(parents=True,exist_ok=True)
    entry=desktop/'sysrgb-control.desktop'
    entry.write_text('[Desktop Entry]\nType=Application\nName=SysRGB\nComment=Controle de iluminação RGB e ARGB no Linux\nExec='+desktop_quote(command)+'\nIcon=applications-graphics\nTerminal=false\nCategories=Settings;HardwareSettings;\nStartupNotify=false\nStartupWMClass=SysRGB\n')
    print('Atalho SysRGB instalado. Se o comando não estiver no PATH, use ~/.local/bin/sysrgb.')

if __name__=='__main__':install()
