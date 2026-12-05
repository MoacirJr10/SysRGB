# SPDX-License-Identifier: GPL-3.0-only
"""Regressões dos erros observados: hidraw transitório e sessão desconectada."""
import sys
import threading
import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

from engine import Engine, CatalogSDK, build_catalog, error_text
from model import DEFAULT


def ram(address='71'):
    return NS(name='ENE DRAM', metadata=NS(location=f'I2C /dev/i2c-5, address 0x{address}', serial=''),
              leds=[None]*8, modes=[NS(name='Direct', color_mode=1)], zones=[], active_mode=0,
              set_mode=Mock(side_effect=AssertionError('Modo Direct já ativo')),
              set_colors=Mock(), set_color=Mock())


def session(devices):
    return Mock(client=NS(devices=devices, update=Mock()))


class RecoveryTests(unittest.TestCase):
    def run_scene(self, engine, configs):
        states=[]
        with patch.dict(sys.modules, {'openrgb.utils': NS(RGBColor=lambda *c:c)}):
            engine.run(configs, threading.Event(), lambda *state:states.append(state))
        return states

    def test_hidraw_collision_cannot_hide_motherboard(self):
        board=NS(name='MSI B650M GAMING PLUS WIFI (MS-7E24)',
                 metadata=NS(location='HID /dev/hidraw6', serial='board1'),
                 leds=[None]*12, modes=[NS(name='Static',color_mode=1), NS(name='Direct',color_mode=1)],
                 zones=[NS(name='JRAINBOW1',leds=[None]*12),NS(name='JRAINBOW2',leds=[])], active_mode=0,
                 data=NS(zones=[NS(leds_min=0,leds_max=200),NS(leds_min=0,leds_max=240)]))
        e=Engine();e.sdk=session([board,ram()])
        with patch('engine.find_device',return_value='/dev/hidraw6'):
            targets=e.discover()
        self.assertEqual(len(targets),6)
        self.assertEqual(len([t for t in targets if 'JRAINBOW' in t.name]),2)
        self.assertEqual(e.snapshot()['openrgb_inventory'][0]['active_mode'],'Static')
        board.set_mode=Mock();board.set_colors=Mock()
        board.zones[0].set_colors=Mock()
        states=self.run_scene(e,{targets[3].id:DEFAULT})
        board.set_mode.assert_not_called()
        board.zones[0].set_colors.assert_called_once()
        self.assertTrue(all('Comando enviado' in s for _,s in states))

    def test_ram_active_direct_skips_redundant_mode_change(self):
        d=ram();e=Engine();e.sdk=session([d]);e.targets,e.bindings,_=build_catalog([d])
        states=self.run_scene(e,{e.targets[0].id:DEFAULT})
        d.set_mode.assert_not_called()
        d.set_colors.assert_called_once()
        self.assertTrue(d.set_colors.call_args.kwargs['fast'])
        self.assertTrue(all('Comando enviado' in s for _,s in states))

    def test_disconnect_invalidates_bindings_and_next_apply_uses_fresh_objects(self):
        d1,d2=ram(),ram('73')
        failure=ConnectionError('SDK desconectado');failure.__cause__=TimeoutError('timed out')
        d1.set_colors.side_effect=failure
        e=Engine();e.sdk=session([d1,d2]);e.targets,e.bindings,_=build_catalog([d1,d2])
        configs={t.id:DEFAULT for t in e.targets}
        states=self.run_scene(e,configs)
        self.assertIn('TimeoutError: timed out',states[0][1])
        self.assertIn('Interrompido',states[1][1])
        d2.set_colors.assert_not_called()
        self.assertFalse(e.bindings)
        self.assertFalse(e.snapshot()['sdk_ready'])
        e.sdk.close.assert_called_once()
        fresh1,fresh2=ram(),ram('73')
        e.sdk.client.devices=[fresh1,fresh2]
        states=self.run_scene(e,configs)
        fresh1.set_colors.assert_called_once();fresh2.set_colors.assert_called_once()
        self.assertEqual(d1.set_colors.call_count,1)
        self.assertFalse(e.errors)
        self.assertTrue(all('Comando enviado' in s for _,s in states))

    def test_removed_device_never_receives_color(self):
        d=ram();e=Engine();e.sdk=session([]);e.targets,e.bindings,_=build_catalog([d])
        states=self.run_scene(e,{e.targets[0].id:DEFAULT})
        d.set_colors.assert_not_called();d.set_mode.assert_not_called()
        self.assertIn('Dispositivo ausente',states[0][1])

    def test_preflight_failure_does_not_block_fan_backend(self):
        from model import Target
        d=ram();e=Engine();e.sdk=session([d]);e.targets,e.bindings,_=build_catalog([d])
        e.targets.append(Target('fan:1','Ventoinhas','fan',64,True))
        e.sdk.client.update.side_effect=TimeoutError('inventário indisponível')
        with patch('engine.LianLi') as driver:
            states=self.run_scene(e,{t.id:DEFAULT for t in e.targets})
            driver.return_value.frame.assert_called_once()
        d.set_colors.assert_not_called()
        self.assertIn(('fan:1','Comando enviado'),states)
        self.assertTrue(any('inventário indisponível' in state for _,state in states))

    def test_dead_client_is_closed_before_opening_session(self):
        sdk=CatalogSDK();dead=NS(comms=NS(connected=False),disconnect=Mock());sdk.client=dead
        with patch('engine.SDK.open',return_value={}) as opening:
            sdk.open()
        dead.disconnect.assert_called_once();opening.assert_called_once()
        self.assertIsNone(sdk.client)

    def test_board_direct_only_is_not_silently_dropped(self):
        d=ram();d.name='MSI B650M GAMING PLUS WIFI (MS-7E24)'
        targets,bindings,warnings=build_catalog([d])
        self.assertEqual(bindings[targets[0].id][2],'Direct')
        self.assertFalse(warnings)

    def test_empty_zone_does_not_block_configured_ram(self):
        from model import Target
        e=Engine(demo=True);e.discover()
        e.targets.append(Target('empty','JRAINBOW2','sdk',0,True))
        states=self.run_scene(e,{'demo:ram1':DEFAULT,'empty':DEFAULT})
        self.assertIn(('demo:ram1','Simulado'),states)
        self.assertTrue(any('Sem LEDs' in s for key,s in states if key=='empty'))

    def test_exception_without_message_remains_actionable(self):
        class OpenRGBDisconnected(Exception):pass
        error=OpenRGBDisconnected();error.__cause__=TimeoutError('timed out')
        self.assertEqual(error_text(error),'OpenRGBDisconnected → TimeoutError: timed out')
