#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if [[ -x .venv/bin/python ]]; then
    exec .venv/bin/python app.py "$@"
fi
printf '%s\n' 'Usando Python do sistema. Para habilitar o SDK OpenRGB, execute bash install.sh.' >&2
exec python3 app.py "$@"
