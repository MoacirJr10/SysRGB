# SPDX-License-Identifier: GPL-3.0-only
"""Driver experimental baseado nos comandos de cor validados no PC do usuário."""
import os
import fcntl
import time
from pathlib import Path

DESCRIPTOR = bytes.fromhex('06 72 ff 09 a1 a1 01 85 e0 09 10 15 00 26 ff 00 75 08 95 40 81 02 09 11 15 00 26 ff 00 75 08 96 60 01 91 02 09 04 95 0a b1 02 c0')
PORTS = {1: 3, 2: 3, 3: 1}  # valores lógicos testados, não contagem física

def find_device():
    matches = []
    for dev in Path('/sys/class/hidraw').glob('hidraw*'):
        try:
            info = (dev / 'device/uevent').read_text().upper()
            if '00000CF2:0000A106' in info:
                if (dev / 'device/report_descriptor').read_bytes() != DESCRIPTOR:
                    raise RuntimeError('Descritor Lian Li diferente; operação bloqueada.')
                matches.append(Path('/dev') / dev.name)
        except FileNotFoundError:
            continue
    if len(matches) != 1:
        raise RuntimeError(f'Esperava uma Lian Li A106; encontrei {len(matches)}.')
    if not os.access(matches[0], os.R_OK | os.W_OK):
        raise PermissionError('Sem acesso à controladora; preserve as regras udev existentes.')
    return matches[0]

def feature_packet(*data):
    if len(data) > 11: raise ValueError('Relatório grande demais')
    return bytearray(bytes(data).ljust(11, b'\0'))

def color_packet(port, colors):
    if port not in PORTS or len(colors) != 64:
        raise ValueError('Porta não validada ou quadro inválido')
    packet = bytearray(353)
    packet[:2] = bytes((0xE0, 0x30 | (port-1)))
    packet[2:194] = bytes(v for r,g,b in colors for v in (r,b,g))
    return packet

class LianLi:
    def __init__(self):
        self.fd = None
        self.configured = set()
    def open(self):
        if self.fd is None:
            self.fd = os.open(find_device(), os.O_RDWR)
        return self
    def feature(self, *data):
        p = feature_packet(*data)
        request = (3<<30) | (len(p)<<16) | (ord('H')<<8) | 6
        if fcntl.ioctl(self.fd, request, p, True) != len(p):
            raise OSError('Feature report incompleto')
        time.sleep(.1)
    def frame(self, port, colors):
        self.open()
        idx = port - 1
        # Mantém a sequência já validada. Não envia comandos PWM nem firmware.
        self.feature(0xE0,0x10,0x30,0)
        self.feature(0xE0,0x10,0x32,(idx<<4)|PORTS[port])
        p = color_packet(port, colors)
        if os.write(self.fd, p) != len(p): raise OSError('Output report incompleto')
        time.sleep(.1)
        self.feature(0xE0,0x10|idx,1,0,0,2)
        self.feature(0xE0,0x60,0,1)
    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
