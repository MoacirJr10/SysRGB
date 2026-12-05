# SPDX-License-Identifier: GPL-3.0-only
from version import __version__
"""Descoberta dinâmica e filas independentes para SDK e HID."""
import logging
import threading
import time
from collections import Counter
from drivers.sdk import SDK, location
from drivers.lianli import LianLi, PORTS, find_device
from model import Target, device_key, settings
from effects import frame, parse_color


class CatalogSDK(SDK):
    def open(self):
        # Um Device guarda a conexão que o criou. Nunca reutilize objetos de
        # uma sessão encerrada, mesmo quando o inventário ainda aparece na UI.
        if self.client is not None and not self.client.comms.connected:
            self.close()
        return super().open()

    def _refresh(self, wanted=(), seconds=0):
        self._check_process()
        self.client.update()
        return {}


def error_text(error):
    parts = []
    while error is not None and len(parts) < 4:
        text = f'{type(error).__name__}: {error}' if str(error) else type(error).__name__
        parts.append(text)
        error = error.__cause__
    return ' → '.join(parts)


def active_mode(device):
    index = getattr(device, 'active_mode', None)
    if type(index) is int and 0 <= index < len(device.modes):
        return device.modes[index]
    return None


def inventory(devices):
    return [{'name': d.name, 'location': location(d), 'leds': len(d.leds),
             'active_mode': getattr(active_mode(d), 'name', None),
             'modes': [{'name': m.name, 'color_mode': int(m.color_mode)} for m in d.modes],
             'zones': [{'name': z.name, 'leds': len(z.leds)} for z in d.zones]}
            for d in devices]


def build_catalog(devices):
    counts = Counter(device_key(d) for d in devices)
    result, bindings, warnings = [], {}, []
    for device in devices:
        key = device_key(device)
        if counts[key] != 1:
            warnings.append(f'{device.name}: identidade ambígua; controle desabilitado.')
            continue
        modes = {m.name.strip().casefold(): m for m in device.modes}
        # PER_LED=1 e MODE_SPECIFIC=2 no protocolo OpenRGB.
        usable = {name: m for name, m in modes.items() if int(m.color_mode) in (1, 2)}
        direct = usable.get('direct')
        static = next((usable[n] for n in ('static', 'solid', 'fixed') if n in usable), None)
        tested_static = device.name.strip() == 'MSI B650M GAMING PLUS WIFI (MS-7E24)' or 'G Pro Wireless' in device.name
        mode = (static or direct) if tested_static else (direct or static)
        if mode is None:
            warnings.append(f'{device.name}: sem modo Direct/Static de cor reconhecido.')
            continue
        animated = not tested_static and mode is direct and int(mode.color_mode) == 1
        # Modos com cor global recebem apenas o alvo inteiro.
        zones = list(enumerate(device.zones)) if len(device.zones) > 1 and int(mode.color_mode) == 1 else [(None, device)]
        for index, obj in zones:
            count = len(obj.leds)
            if not count:
                warnings.append(f'{device.name} / {obj.name}: zona sem LEDs configurados; informe a quantidade física.')
            identifier = key if index is None else f'{key}:zone:{index}:{obj.name}'
            name = device.name if index is None else f'{device.name} · {obj.name}'
            note = 'Efeitos por LED' if animated else 'Cor fixa; animações mantêm a cor base'
            zone_data = getattr(getattr(device, 'data', None), 'zones', [])
            maximum = zone_data[index].leds_max if index is not None and index < len(zone_data) else count
            addressable = direct is not None and int(direct.color_mode) == 1 and maximum > 1
            result.append(Target(identifier, name, 'sdk', count, animated,
                                 tuple(m.name for m in device.modes), location(device), note, index, addressable, maximum))
            bindings[identifier] = (device, obj, mode.name)
    return result, bindings, warnings


class Engine:
    def __init__(self, demo=False, executable=None):
        self.demo = demo
        self.sdk = CatalogSDK(executable)
        self.targets = []
        self.bindings = {}
        self.warnings = []
        self.raw_inventory = []
        self.errors = []

    def _refresh_sdk(self):
        self.sdk.open()
        self.sdk.client.update()
        # hidrawN é transitório. Compará-lo com outro controlador pode ocultar
        # a placa-mãe quando o número mudou entre detecções.
        devices = [d for d in self.sdk.client.devices if d is not None]
        self.raw_inventory = inventory(devices)
        targets, bindings, warnings = build_catalog(devices)
        self.bindings = bindings
        self.targets = [t for t in self.targets if t.backend != 'sdk'] + targets
        self.warnings = [w for w in self.warnings if not w.startswith('OpenRGB:')]
        for warning in warnings:
            if warning not in self.warnings:
                self.warnings.append(warning)
        logging.info('Inventário OpenRGB: %s', self.raw_inventory)
        return {t.id: t for t in targets}

    def _record_error(self, backend, error):
        message = error_text(error)
        self.errors.append({'backend': backend, 'error': message})
        self.errors = self.errors[-30:]
        if backend == 'sdk':
            self.bindings = {}
            self.sdk.close()
        return message

    def discover(self):
        self.warnings = []
        self.raw_inventory = []
        self.errors = []
        self.targets, self.bindings = [], {}
        if self.demo:
            self.targets = [Target(f'fan:{p}', f'Ventoinhas — porta {p}', 'fan', 64, True,
                                   note='Demonstração · grupos de cor') for p in PORTS]
            self.targets += [Target('demo:ram1', 'Memória RAM · banco 1', 'sdk', 8, True, ('Direct', 'Static'), addressable=True),
                             Target('demo:ram2', 'Memória RAM · banco 2', 'sdk', 8, True, ('Direct', 'Static'), addressable=True),
                             Target('demo:cooler', 'Water cooler · ARGB', 'sdk', 24, True, ('Direct',), addressable=True),
                             Target('demo:board', 'Placa-mãe · iluminação', 'sdk', 32, False, ('Static',))]
            return self.targets
        try:
            find_device()
            self.targets.extend(Target(f'fan:{p}', f'Ventoinhas — porta {p}', 'fan', 64, True,
                                       location='USB 0CF2:A106', note='Protocolo validado · cor por grupo') for p in PORTS)
        except Exception as error:
            self.warnings.append(f'Controladora Lian Li: {error_text(error)}')
        try:
            self._refresh_sdk()
        except Exception as error:
            message = self._record_error('sdk', error)
            self.warnings.append(f'OpenRGB: {message}. Clique em Detectar novamente.')
        return self.targets

    def configure_zone(self, identifier, count):
        target = next(t for t in self.targets if t.id == identifier)
        if target.zone is None or not target.addressable:
            raise ValueError('Selecione uma zona ARGB redimensionável.')
        if type(count) is not int or not 1 <= count <= target.led_max:
            raise ValueError(f'A quantidade deve estar entre 1 e {target.led_max}.')
        if self.demo:
            target.leds = count
            return
        device, obj, _ = self.bindings[identifier]
        data = device.data.zones[target.zone]
        if data.leds_min == data.leds_max or count < data.leds_min:
            raise ValueError('Essa zona não permite essa quantidade de LEDs.')
        obj.resize(count)
        device.update()
        if len(device.zones[target.zone].leds) != count:
            raise RuntimeError('O OpenRGB não confirmou a quantidade solicitada.')
        self.discover()

    def snapshot(self):
        return {'version': __version__, 'demo': self.demo,
                'devices': [t.export() for t in self.targets], 'warnings': self.warnings,
                'openrgb_inventory': self.raw_inventory, 'errors': self.errors,
                'sdk_ready': self.demo or bool(self.bindings)}

    def run(self, configs, stop, notify):
        logging.info('Aplicando cena: %s', configs)
        self.errors = []
        targets = {t.id: t for t in self.targets}
        plans = [(targets[key], settings(value)) for key, value in configs.items() if key in targets]
        if not plans:
            raise ValueError('Nenhum dispositivo disponível na seleção.')
        empty = [t for t, _ in plans if t.leds == 0]
        plans = [(t, config) for t, config in plans if t.leds > 0]
        if not plans:
            raise ValueError('Configure a quantidade de LEDs antes de aplicar: ' + ', '.join(t.name for t in empty))
        for target in empty:
            notify(target.id, 'Sem LEDs · configure a quantidade física; envio ignorado')
        workers = []
        for backend in ('fan', 'sdk'):
            group = [(t, s) for t, s in plans if t.backend == backend]
            if group:
                worker = threading.Thread(target=self._run_backend, args=(backend, group, stop, notify))
                workers.append(worker)
                worker.start()
        for worker in workers:
            worker.join()

    def _run_backend(self, backend, plans, stop, notify):
        fans = LianLi()
        prepared = set()
        started = time.monotonic()
        direct_devices = set()
        try:
            if backend == 'fan' and not self.demo:
                fans.open()
            if backend == 'sdk' and not self.demo:
                # Consulta apenas o inventário antes do envio. Uma nova tentativa
                # reconstrói a sessão e os bindings; nunca repete cores às cegas.
                current = self._refresh_sdk()
                missing = [t.name for t, _ in plans if t.id not in current]
                if missing:
                    raise ValueError('Dispositivo ausente; clique em Detectar: ' + ', '.join(missing))
                plans = [(current[t.id], config) for t, config in plans]
                if any(t.leds == 0 for t, _ in plans):
                    raise ValueError('Uma zona está sem LEDs; detecte e configure a quantidade física.')
                direct_devices = {id(self.bindings[t.id][0]) for t, config in plans
                                  if config['mode'] == 'ARGB' and t.addressable}
            pending = list(plans)
            while pending and not stop.is_set():
                for target, config in tuple(pending):
                    if stop.is_set():
                        break
                    try:
                        effect = config['effect']
                        can_animate = target.animated or (config['mode'] == 'ARGB' and target.addressable)
                        animated = effect not in ('Estático', 'Desligado') and can_animate
                        actual = effect if can_animate else ('Desligado' if effect == 'Desligado' else 'Estático')
                        phase = (time.monotonic() - started) / (14 - config['speed'])
                        per_led = config['mode'] == 'ARGB' and target.addressable
                        color_count = target.leds if per_led else 1
                        colors = frame(actual, parse_color(config['color']), color_count, phase, config['brightness'] / 100)
                        if not per_led:
                            colors *= target.leds
                        if not self.demo:
                            if backend == 'fan':
                                port = int(target.id.split(':')[1])
                                # Preserva os relatórios e tempos do driver 0.1.4.
                                group_color = frame('Arco-íris' if actual == 'Onda' else actual,
                                                    parse_color(config['color']), 1, phase,
                                                    config['brightness'] / 100, (port - 1) / 3)[0]
                                fans.frame(port, [group_color] * 64)
                            else:
                                device, obj, mode = self.bindings[target.id]
                                if id(device) in direct_devices:
                                    mode = next(m.name for m in device.modes if m.name.strip().casefold() == 'direct')
                                if id(device) not in prepared:
                                    current_mode = active_mode(device)
                                    if current_mode is None or current_mode.name.strip().casefold() != mode.strip().casefold():
                                        device.set_mode(mode)
                                        confirmed = active_mode(device)
                                        if confirmed is None or confirmed.name.strip().casefold() != mode.strip().casefold():
                                            raise RuntimeError(f'OpenRGB não confirmou o modo {mode}.')
                                    prepared.add(id(device))
                                from openrgb.utils import RGBColor
                                if int(active_mode(device).color_mode) == 1:
                                    # Atualiza somente os LEDs/zonas escolhidos,
                                    # sem pedir de novo todo o descritor após cada cor.
                                    obj.set_colors([RGBColor(*c) for c in colors], fast=True)
                                elif target.zone is None:
                                    device.set_color(RGBColor(*colors[0]), fast=False)
                                else:
                                    obj.set_color(RGBColor(*colors[0]), fast=False)
                        state = 'Simulado' if self.demo else 'Comando enviado'
                        if config['mode'] == 'ARGB':
                            state += ' · ARGB' if target.addressable else ' · RGB por grupo'
                        if effect not in ('Estático', 'Desligado') and not can_animate:
                            state += ' · cor fixa'
                        notify(target.id, state)
                        if not animated:
                            pending.remove((target, config))
                    except Exception as error:
                        logging.exception('Falha em %s', target.name)
                        message = self._record_error(backend, error)
                        notify(target.id, f'Falha: {message}')
                        pending.remove((target, config))
                        if backend == 'sdk':
                            for other, _ in pending:
                                notify(other.id, 'Interrompido · Detectar reconstrói a conexão')
                            pending.clear()
                            break
                if pending:
                    stop.wait(1.2 if backend == 'fan' else 0.4)
        except Exception as error:
            logging.exception('Falha do backend %s', backend)
            message = self._record_error(backend, error)
            for target, _ in plans:
                notify(target.id, f'Falha: {message}')
        finally:
            fans.close()

    def close(self):
        self.sdk.close()
