# SPDX-License-Identifier: GPL-3.0-only
import json
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
from model import Target, device_key, load_profile, settings, DEFAULT
from engine import Engine, build_catalog
from app import atomic_json
from effects import parse_color


def device(name='Test RAM', loc='I2C /dev/i2c-7, address 0x71', modes=None, zones=None):
    return NS(name=name, metadata=NS(location=loc, serial=''), leds=[None]*8,
              modes=modes or [NS(name='Direct', color_mode=1)], zones=zones or [])


class NewFeatures(unittest.TestCase):
    def test_catalog_is_dynamic_and_ids_ignore_bus_numbers(self):
        a, b = device(), device(loc='I2C /dev/i2c-9, address 0x71')
        self.assertEqual(device_key(a), device_key(b))
        targets, bindings, warnings = build_catalog([a])
        self.assertEqual(len(targets), 1)
        self.assertTrue(targets[0].animated)
        self.assertFalse(warnings)
        self.assertIn(targets[0].id, bindings)

    def test_ambiguous_devices_are_blocked(self):
        targets, bindings, warnings = build_catalog([device(), device()])
        self.assertFalse(targets)
        self.assertFalse(bindings)
        self.assertTrue(warnings)

    def test_zones_and_static_mode_specific(self):
        zones = [NS(name='ARGB 1', leds=[None]*20), NS(name='ARGB 2', leds=[])]
        targets, _, warnings = build_catalog([device(zones=zones)])
        self.assertEqual(targets[0].zone, 0)
        self.assertEqual(targets[0].leds, 20)
        self.assertEqual(len(warnings), 1)
        targets, _, _ = build_catalog([device(modes=[NS(name='Static',color_mode=2)], zones=zones)])
        self.assertIsNone(targets[0].zone)
        self.assertFalse(targets[0].animated)

    def test_msi_keeps_tested_static_mode(self):
        board = device(name='MSI B650M GAMING PLUS WIFI (MS-7E24)',
                       modes=[NS(name='Direct',color_mode=1),NS(name='Static',color_mode=2)])
        targets, binding, _ = build_catalog([board])
        self.assertFalse(targets[0].animated)
        self.assertEqual(binding[targets[0].id][2], 'Static')

    def test_unknown_modes_not_claimed_as_supported(self):
        self.assertFalse(build_catalog([device(modes=[NS(name='Rainbow',color_mode=0)])])[0])

    def test_profile_v2_and_legacy(self):
        t=Target('ram', 'ENE DRAM', 'sdk', 8, True, location='address 0x71')
        configs, missing=load_profile({'version':2,'devices':{'ram':DEFAULT,'absent':DEFAULT}},[t])
        self.assertIn('ram', configs)
        self.assertEqual(missing,['absent'])
        configs, missing=load_profile(dict(DEFAULT,targets=['RAM 1']),[t])
        self.assertIn('ram',configs)
        self.assertFalse(missing)
        with self.assertRaises(ValueError):load_profile({'version':3},[t])

    def test_bad_profile_never_reaches_driver(self):
        for color in ['##FF0000','FF  FF',None,'00000000']:
            with self.assertRaises(ValueError):parse_color(color)
        for brightness in [True, 101, -1]:
            with self.assertRaises(ValueError):settings(dict(DEFAULT,brightness=brightness))

    def test_demo_does_not_touch_hardware(self):
        with patch('engine.find_device',side_effect=AssertionError('HID access')), patch('engine.SDK.open',side_effect=AssertionError('SDK access')):
            e=Engine(demo=True)
            e.discover()
            sent=[]
            e.run({e.targets[0].id:DEFAULT},threading.Event(),lambda *x:sent.append(x))
            self.assertEqual(sent[0][1], 'Simulado')
            e.close()

    def test_backend_workers_are_independent(self):
        e=Engine(demo=True)
        e.discover()
        sdk_ran=threading.Event()
        def send(backend, plans, stop, notify):
            if backend=='fan':self.assertTrue(sdk_ran.wait(2))
            else:sdk_ran.set()
        with patch.object(e,'_run_backend',side_effect=send):
            e.run({'fan:1':DEFAULT,'demo:ram1':DEFAULT},threading.Event(),lambda *x:None)
        self.assertTrue(sdk_ran.is_set())

    def test_atomic_profile_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'scene.json'
            atomic_json(p, {'version':2,'devices':{}})
            self.assertEqual(json.loads(p.read_text())['version'],2)
            self.assertEqual(len(list(Path(tmp).iterdir())),1)


if __name__=='__main__':unittest.main()

class AddressableModeTests(unittest.TestCase):
    def test_empty_argb_zone_is_visible_and_configurable(self):
        board = device(zones=[NS(name='JRGB1',leds=[None]), NS(name='JRAINBOW2',leds=[])])
        board.data=NS(zones=[NS(leds_min=1,leds_max=1),NS(leds_min=0,leds_max=240)])
        targets, _, _ = build_catalog([board])
        self.assertEqual(len(targets),2)
        self.assertEqual(targets[1].leds,0)
        self.assertTrue(targets[1].addressable)
        self.assertEqual(targets[1].led_max,240)
        e=Engine(demo=True)
        e.targets=targets
        with self.assertRaises(ValueError):e.run({targets[1].id:DEFAULT},threading.Event(),lambda *x:None)
        with self.assertRaises(ValueError):e.configure_zone(targets[1].id,241)
        e.configure_zone(targets[1].id,12)
        self.assertEqual(targets[1].leds,12)

    def test_argb_selects_direct_for_msi_only_when_requested(self):
        import sys
        d=device(name='MSI B650M GAMING PLUS WIFI (MS-7E24)',
                 modes=[NS(name='Direct',color_mode=1),NS(name='Static',color_mode=1)])
        d.set_mode=Mock()
        d.set_color=Mock()
        d.set_colors=Mock()
        d.active_mode=1
        def set_mode(name):
            d.active_mode=next(i for i,m in enumerate(d.modes) if m.name==name)
        d.set_mode.side_effect=set_mode
        targets, bindings, _=build_catalog([d])
        e=Engine()
        e.targets,e.bindings=targets,bindings
        e.sdk=Mock(client=NS(devices=[d],update=Mock()))
        states=[]
        stop=threading.Event()
        def notify(key,state):
            states.append(state)
            stop.set()
        with patch.dict(sys.modules,{'openrgb.utils':NS(RGBColor=lambda *values:values)}):
            e.run({targets[0].id:dict(DEFAULT,mode='ARGB',effect='Onda')},stop,notify)
        self.assertTrue(states)
        self.assertFalse(any('Falha' in s for s in states),states)
        d.set_mode.assert_called_once_with('Direct')
        colors=d.set_colors.call_args.args[0]
        self.assertGreater(len(set(colors)),1)
        d.set_mode.reset_mock()
        stop.clear()
        with patch.dict(sys.modules,{'openrgb.utils':NS(RGBColor=lambda *values:values)}):
            e.run({targets[0].id:dict(DEFAULT,mode='RGB',effect='Estático')},stop,notify)
        d.set_mode.assert_called_once_with('Static')
        self.assertEqual(d.set_colors.call_count,2)
        d.set_color.assert_not_called()
