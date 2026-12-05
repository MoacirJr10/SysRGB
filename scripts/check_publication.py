#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Guard de publicação para arquivos rastreados, sem imprimir possíveis segredos."""
from pathlib import Path
import re
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]


def findings(path,text):
    issues=[]
    allowed_json=path.startswith('examples/') or path=='scripts/publication-manifest.json'
    if any(part in {'.venv','venv','__pycache__','profiles','logs','backups','.env'} for part in Path(path).parts):issues.append('estado local versionado')
    if path.endswith(('.log','.pyc','.db','.pem','.key','.AppImage','.exe')):issues.append('arquivo local/binário não permitido')
    if path.endswith('.json') and not allowed_json:issues.append('JSON fora dos exemplos públicos')
    # Identidade pública da hospedagem é permitida; caminhos e identidade locais não.
    cleaned=text.replace('MoacirJr10','')
    patterns={
        'caminho de usuário real': r'/home/(?!runner(?:/|\b)|example(?:/|\b)|test(?:/|\b)|usuario(?:/|\b))[A-Za-z0-9_.-]+',
        'endereço privado de rede': r'(?<![\d.])(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})(?![\d.])',
        'token GitHub': r'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})\b',
        'chave privada': r'-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----',
    }
    for description,pattern in patterns.items():
        if re.search(pattern,cleaned):issues.append(description)
    for email in re.findall(r'(?<![\w.+-])[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', text):
        if (email not in {'noreply@github.com', 'git@github.com'} and not email.endswith(('@users.noreply.github.com', '.invalid', '.example', '.test')) and path != 'LICENSE'):
            issues.append('e-mail fora dos exemplos/noreply')
    return issues


def main():
    raw=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT)
    names=[s.decode() for s in raw.split(b'\0') if s]
    if not names:raise SystemExit('Nenhum arquivo rastreado para revisar.')
    failed=[]
    for name in names:
        p=ROOT/name
        if p.is_symlink():failed.append((name,['link simbólico inesperado']));continue
        try:text=p.read_text(encoding='utf-8')
        except (UnicodeError,OSError):failed.append((name,['arquivo não textual ou ausente']));continue
        issues=findings(name,text)
        if issues:failed.append((name,issues))
    history=subprocess.run(['git','log','--all','--format=%ae%n%ce'],cwd=ROOT,capture_output=True,text=True)
    for email in set(history.stdout.splitlines()):
        if email and email!='noreply@github.com' and not email.endswith('@users.noreply.github.com'):
            failed.append(('[metadados Git]',['e-mail de commit não é noreply']))
    for name,issues in failed:print(name+': '+', '.join(issues),file=sys.stderr)
    if failed:raise SystemExit(1)
    print(f'Privacidade: {len(names)} arquivos rastreados e metadados Git verificados. Revise também textos livres e anexos manualmente.')

if __name__=='__main__':main()
