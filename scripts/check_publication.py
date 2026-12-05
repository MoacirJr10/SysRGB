#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Guard de publicação para arquivos rastreados, sem imprimir possíveis segredos."""
from pathlib import Path
import re
import struct
import subprocess
import sys
import zlib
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


def png_findings(path, data):
    """Aceita somente capturas PNG de documentação com estrutura/metadados revisáveis.

    O conteúdo visual continua exigindo revisão humana: este guard não faz OCR.
    """
    if not path.startswith('docs/images/') or not path.endswith('.png'):
        return ['imagem fora da pasta de demonstração']
    if len(data) > 5 * 1024 * 1024 or data[:8] != b'\x89PNG\r\n\x1a\n':
        return ['PNG inválido ou maior que 5 MiB']
    allowed = {b'IHDR', b'IDAT', b'IEND', b'tEXt', b'sRGB', b'gAMA',
               b'cHRM', b'pHYs', b'PLTE', b'tRNS'}
    offset, kinds, issues = 8, [], findings(path, "")
    while offset + 12 <= len(data):
        length = struct.unpack('>I', data[offset:offset + 4])[0]
        kind = data[offset + 4:offset + 8]
        end = offset + 12 + length
        if end > len(data):
            return ['PNG truncado']
        payload = data[offset + 8:offset + 8 + length]
        crc = struct.unpack('>I', data[end - 4:end])[0]
        if crc != zlib.crc32(kind + payload) & 0xffffffff:
            return ['CRC inválido no PNG']
        if kind not in allowed:
            issues.append('metadado/chunk PNG não aprovado')
        if kind == b'IHDR':
            if kinds or length != 13:
                return ['Cabeçalho PNG inválido']
            width, height = struct.unpack('>II', payload[:8])
            if not width or not height or width * height > 20_000_000:
                return ['Dimensões PNG fora do limite']
        if kind == b'tEXt':
            if length > 2048 or b'\0' not in payload:
                return ['Metadado textual PNG inválido']
            key, value = payload.split(b'\0', 1)
            # tEXt usa Latin-1 na especificação PNG (não UTF-8).
            text = value.decode('latin-1')
            if key == b'Software':
                if text not in {'gnome-screenshot', 'gnome-shell', 'GNOME Screenshot'}:
                    issues.append('Software do PNG precisa de revisão')
            elif key == b'Creation Time':
                # Datas localizadas do GNOME, sem campos livres de autor/host.
                if not re.fullmatch(r'[\w]{3} \d{1,2} [\w]{3} \d{4} \d{2}:\d{2}:\d{2}', text):
                    issues.append('Data do PNG precisa de revisão')
            else:
                issues.append('Metadado textual PNG não aprovado')
            issues.extend(findings(path, text))
        kinds.append(kind)
        offset = end
        if kind == b'IEND':
            if length or offset != len(data):
                issues.append('Dados extras após o PNG')
            break
    if not kinds or kinds[0] != b'IHDR' or kinds[-1] != b'IEND' or b'IDAT' not in kinds:
        issues.append('Estrutura PNG incompleta')
    return list(dict.fromkeys(issues))


def main():
    raw=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT)
    names=[s.decode() for s in raw.split(b'\0') if s]
    if not names:raise SystemExit('Nenhum arquivo rastreado para revisar.')
    failed=[]
    for name in names:
        p=ROOT/name
        if p.is_symlink():failed.append((name,['link simbólico inesperado']));continue
        if name.endswith('.png'):
            try:issues=png_findings(name,p.read_bytes())
            except OSError:issues=['imagem ausente']
            if issues:failed.append((name,issues))
            continue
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
    print(f'Privacidade: {len(names)} arquivos rastreados e metadados Git verificados. Revise textos livres e o conteúdo visual das imagens manualmente.')

if __name__=='__main__':main()
