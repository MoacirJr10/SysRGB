#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if (( EUID == 0 )); then echo 'Atualize como seu usuário, sem sudo.' >&2; exit 1; fi
command -v git >/dev/null || { echo 'Instale o Git para atualizar.' >&2; exit 1; }
git rev-parse --show-toplevel >/dev/null 2>&1 || { echo 'Instale com git clone para usar a atualização; consulte docs/ATUALIZACAO.md.' >&2; exit 1; }
case "$(git remote get-url origin)" in
    https://github.com/MoacirJr10/SysRGB|https://github.com/MoacirJr10/SysRGB.git|git@github.com:MoacirJr10/SysRGB.git) ;;
    *) echo 'O remote origin não corresponde ao repositório oficial. Atualize seu fork manualmente.' >&2; exit 1 ;;
esac
[[ $(git branch --show-current) == main ]] || { echo 'Selecione a branch main para usar este atualizador.' >&2; exit 1; }
if [[ -n $(git status --porcelain --untracked-files=no) ]]; then
    echo 'Há alterações locais. Salve-as em um commit ou stash antes de atualizar.' >&2
    exit 1
fi
state_dir="${XDG_STATE_HOME:-$HOME/.local/state}/sysrgb"
mkdir -p "$state_dir"
exec 8>"$state_dir/instance.lock"
exec 9>"$state_dir/demo.lock"
flock -n 8 && flock -n 9 || { echo 'Feche o SysRGB e a demonstração antes de atualizar.' >&2; exit 1; }
git pull --ff-only origin main
bash install.sh
printf '\nSysRGB atualizado. Versão: '
.venv/bin/python app.py --version
