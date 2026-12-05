# SPDX-License-Identifier: GPL-3.0-only
"""Motor OpenRGB local. Descoberta antes de qualquer comando de iluminação."""
import logging
import re
import socket
import subprocess
import time
from pathlib import Path

TARGETS = ('RAM 1', 'RAM 2', 'MSI / water cooler', 'Mouse Logitech')
STATIC_TARGETS = TARGETS[2:]
PROTOCOL = 3  # Evita a consulta de plugins do protocolo 4 em --server.


def location(device):
    # OpenRGB-Python atual expõe a localização em metadata; versões antigas variam.
    return str(getattr(getattr(device, 'metadata', None), 'location', None)
               or getattr(device, 'location', '') or '')


def identify(devices):
    devices = [d for d in devices if d is not None]
    mapped = {}
    for target, address in zip(TARGETS[:2], ('71', '73')):
        matches = [d for d in devices if d.name.strip().casefold() == 'ene dram'
                   and re.search(r'\baddress\s+0x' + address + r'\b', location(d), re.I)]
        if len(matches) == 1:
            mapped[target] = matches[0]
    for target, name in zip(TARGETS[2:], ('MSI B650M GAMING PLUS WIFI (MS-7E24)', 'G Pro Wireless Gaming Mouse')):
        matches = [d for d in devices if d.name.strip().casefold() == name.casefold()]
        if len(matches) == 1:
            mapped[target] = matches[0]
    return mapped


class SDK:
    def __init__(self, executable=None):
        self.executable = executable
        self.process = None
        self.client = None
        self.devices = {}
        self.log = None
        self.log_path = None
        self.log_start = 0

    def _check_process(self):
        if self.process is None or self.process.poll() is not None:
            raise RuntimeError('Motor OpenRGB encerrou; consulte engine.log.')

    def _wait_detection(self):
        # A porta TCP aberta não significa que a enumeração terminou.
        # Considera apenas o log desta execução, nunca sessões anteriores.
        deadline = time.monotonic() + 18
        while time.monotonic() < deadline:
            self._check_process()
            with self.log_path.open('rb') as f:
                f.seek(self.log_start)
                text = f.read().lower()
            if b'detection completed' in text or b'device detection complete' in text:
                return
            time.sleep(.2)
        logging.warning('Marcador de detecção ausente; tentaremos consultar o SDK.')

    def _refresh(self, wanted=TARGETS[:3], seconds=8):
        deadline = time.monotonic() + seconds
        while True:
            self._check_process()
            self.client.update()
            current = [d for d in self.client.devices if d is not None]
            self.devices = identify(current)
            logging.info('SDK protocolo=%s, encontrados=%s, mapeados=%s',
                         self.client.protocol_version,
                         [(d.name, location(d), len(d.leds)) for d in current],
                         list(self.devices))
            if all(t in self.devices for t in wanted) or time.monotonic() >= deadline:
                return self.devices
            time.sleep(.5)

    def open(self):
        if self.client is not None:
            return self.devices
        try:
            from openrgb import OpenRGBClient
        except ModuleNotFoundError as e:
            raise RuntimeError('SDK Python indisponível. Execute bash install.sh.') from e
        exe = Path(self.executable) if self.executable else Path.home() / 'Aplicativos/OpenRGB/OpenRGB.AppImage'
        if not exe.is_file():
            raise RuntimeError(f'AppImage não encontrada: {exe}')
        with socket.socket() as s:
            try:
                s.bind(('127.0.0.1', 6742))
            except OSError as e:
                raise RuntimeError('Porta 6742 ocupada. Feche o OpenRGB/SDK anterior.') from e
        for proc in Path('/proc').glob('[0-9]*/comm'):
            try:
                name = proc.read_text().strip().lower()
            except OSError:
                continue
            if 'openrgb' in name:
                raise RuntimeError('Feche a instância anterior do OpenRGB.')
        state = Path.home() / '.local/state/sysrgb'
        state.mkdir(parents=True, exist_ok=True)
        self.log_path = state / 'engine.log'
        self.log = self.log_path.open('ab')
        self.log_start = self.log.tell()
        try:
            self.process = subprocess.Popen([str(exe), '--noautoconnect', '--server',
                '--server-host', '127.0.0.1', '--server-port', '6742', '--verbose'],
                stdout=self.log, stderr=self.log, stdin=subprocess.DEVNULL, start_new_session=True)
            self._wait_detection()
            for attempt in range(20):
                self._check_process()
                try:
                    self.client = OpenRGBClient('127.0.0.1', 6742, 'SysRGB', protocol_version=PROTOCOL)
                    break
                except ConnectionRefusedError:
                    if attempt == 19:
                        raise RuntimeError('Motor OpenRGB não abriu a porta local.')
                    time.sleep(.25)
            return self._refresh()
        except Exception:
            self.close()
            raise

    def inventory(self):
        self.open()
        return [(d.name, location(d), len(d.leds)) for d in self.client.devices if d is not None]

    def prepare(self, targets):
        self.open()
        if any(t not in self.devices for t in targets):
            self._refresh(wanted=targets)
        for target in targets:
            if target not in self.devices:
                names = [d.name for d in self.client.devices if d is not None]
                raise RuntimeError(f'{target} não identificado com segurança. SDK detectou: {names!r}')
        for target in targets:
            d = self.devices[target]
            mode = 'Static' if target in STATIC_TARGETS else 'Direct'
            d.set_mode(mode)
            if d.modes[d.active_mode].name.strip().casefold() != mode.casefold():
                raise RuntimeError(f'Modo {mode} não selecionado pelo SDK.')

    def frame(self, target, colors):
        from openrgb.utils import RGBColor
        d = self.devices[target]
        if target in STATIC_TARGETS:
            if not colors or any(c != colors[0] for c in colors):
                raise ValueError('Modo Static requer uma cor uniforme.')
            # set_color trata tanto cores por LED quanto cores específicas do modo.
            d.set_color(RGBColor(*colors[0]), fast=False)
        else:
            d.set_colors([RGBColor(*c) for c in colors], fast=True)

    def size(self, target):
        return len(self.devices[target].leds)

    def close(self):
        if self.client is not None:
            try:
                self.client.disconnect()
            except Exception:
                pass
        self.client = None
        self.devices = {}
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
            self.process = None
        if self.log is not None:
            self.log.close()
            self.log = None
