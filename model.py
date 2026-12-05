# SPDX-License-Identifier: GPL-3.0-only
"""Perfis versionados e inventário portátil de iluminação."""
from dataclasses import dataclass, asdict
import hashlib
import re
from effects import EFFECTS, parse_color

DEFAULT = dict(color='#BCA7FF', effect='Estático', brightness=65, speed=5, mode='RGB')


def settings(value):
    if not isinstance(value, dict):
        raise ValueError('Ajustes inválidos.')
    result = {key: value.get(key, default) for key, default in DEFAULT.items()}
    rgb = parse_color(result['color'])
    result['color'] = '#' + ''.join(f'{v:02X}' for v in rgb)
    if result['effect'] not in EFFECTS:
        raise ValueError('Efeito desconhecido.')
    for key, low, high in [('brightness', 0, 100), ('speed', 1, 10)]:
        if type(result[key]) is not int or not low <= result[key] <= high:
            raise ValueError(f'Valor inválido para {key}.')
    if result['mode'] not in ('RGB', 'ARGB'):
        raise ValueError('Selecione RGB ou ARGB.')
    return result


@dataclass
class Target:
    id: str
    name: str
    backend: str
    leds: int
    animated: bool
    modes: tuple = ()
    location: str = ''
    note: str = ''
    zone: int | None = None
    addressable: bool = False
    led_max: int = 0

    def export(self):
        return asdict(self)


def device_key(device):
    metadata = getattr(device, 'metadata', None)
    serial = str(getattr(metadata, 'serial', '') or '')
    location = str(getattr(metadata, 'location', '') or getattr(device, 'location', '') or '')
    location = re.sub(r'/dev/(hidraw|i2c-)\d+', r'/dev/\1*', location)
    identity = f'{device.name.strip()}|{serial or location}'
    return 'sdk:' + hashlib.sha256(identity.encode()).hexdigest()[:20]


def load_profile(raw, targets):
    if not isinstance(raw, dict):
        raise ValueError('Perfil inválido.')
    by_id = {t.id: t for t in targets}
    missing = []
    if raw.get('version') == 2:
        devices = raw.get('devices')
        if not isinstance(devices, dict):
            raise ValueError('Lista de dispositivos inválida.')
        configs = {}
        for identifier, config in devices.items():
            checked = settings(config)
            if identifier in by_id:
                configs[identifier] = checked
            else:
                missing.append(identifier)
        return configs, missing
    if 'version' in raw:
        raise ValueError('Versão do perfil não suportada.')
    if not isinstance(raw.get('targets'), list):
        raise ValueError('Perfil antigo sem componentes.')
    checked = settings(raw)
    aliases = {'RAM 1': 'address 0x71', 'RAM 2': 'address 0x73'}
    configs = {}
    for name in raw['targets']:
        matches = [t for t in targets if t.name == name]
        if name in aliases:
            matches = [t for t in targets if 'ENE DRAM' in t.name and aliases[name] in t.location]
        elif name == 'MSI / water cooler':
            matches = [t for t in targets if 'MSI B650M GAMING PLUS WIFI' in t.name and t.zone is None]
        if len(matches) == 1:
            configs[matches[0].id] = dict(checked)
        else:
            missing.append(name)
    return configs, missing
