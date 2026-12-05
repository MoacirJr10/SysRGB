# SPDX-License-Identifier: GPL-3.0-only
import sys
import threading
import unittest
from types import SimpleNamespace as NS, ModuleType
from unittest.mock import Mock, patch
from drivers.sdk import SDK, TARGETS
from main import Controller, FANS

class StaticTests(unittest.TestCase):
    def test_mode_selection(self):
        sdk=SDK(); sdk.open=Mock()
        for i,t in enumerate(TARGETS):
            d=Mock(); d.active_mode=i; d.modes=[NS(name='Direct'),NS(name='Direct'),NS(name='Static'),NS(name='Static')]; sdk.devices[t]=d
        sdk.prepare(TARGETS)
        for i,t in enumerate(TARGETS): sdk.devices[t].set_mode.assert_called_once_with('Direct' if i<2 else 'Static')
    def test_static_uses_single_color_api(self):
        sdk=SDK(); d=Mock(); sdk.devices[TARGETS[2]]=d
        utils=ModuleType('openrgb.utils'); utils.RGBColor=lambda *x:x
        with patch.dict(sys.modules,{'openrgb':ModuleType('openrgb'),'openrgb.utils':utils}):
            sdk.frame(TARGETS[2],[(0,255,0)]*194)
            d.set_color.assert_called_once_with((0,255,0),fast=False)
            d.set_colors.assert_not_called()
            with self.assertRaises(ValueError): sdk.frame(TARGETS[2],[(1,0,0),(0,0,1)])
    def test_ram_uses_per_led_api(self):
        sdk=SDK(); d=Mock(); sdk.devices[TARGETS[0]]=d
        utils=ModuleType('openrgb.utils'); utils.RGBColor=lambda *x:x
        with patch.dict(sys.modules,{'openrgb':ModuleType('openrgb'),'openrgb.utils':utils}):
            sdk.frame(TARGETS[0],[(1,2,3),(3,2,1)])
            d.set_colors.assert_called_once_with([(1,2,3),(3,2,1)],fast=True)
    def test_animation_static_once(self):
        c=Controller(); c.fans=Mock(); c.sdk=Mock(); c.sdk.size.return_value=8
        stop=threading.Event(); messages=[]
        def notify(m):
            messages.append(m)
            if len(messages)==3: stop.set()
        with patch.object(stop,'wait'):
            c.run(dict(targets=[FANS[0],TARGETS[0],*TARGETS[2:]],color='8000FF',effect='Arco-íris',brightness=100,speed=5),stop,notify)
        calls=c.sdk.frame.call_args_list
        self.assertEqual(sum(x.args[0]==TARGETS[0] for x in calls),3)
        for t in TARGETS[2:]:
            calls_t=[x for x in calls if x.args[0]==t]; self.assertEqual(len(calls_t),1); self.assertEqual(calls_t[0].args[1],[(128,0,255)]*8)
        self.assertIn('4/4',messages[-1]); self.assertIn('Cor fixa',messages[-1])
    def test_only_static_animation_finishes(self):
        c=Controller(); c.sdk=Mock(); c.sdk.size.return_value=2
        c.run(dict(targets=list(TARGETS[2:]),color='FF0000',effect='Onda',brightness=100,speed=5),threading.Event(), lambda _:None)
        self.assertEqual(c.sdk.frame.call_count,2)
    def test_off_sends_black(self):
        c=Controller(); c.sdk=Mock(); c.sdk.size.return_value=2
        c.run(dict(targets=list(TARGETS[2:]),color='FF0000',effect='Desligado',brightness=100,speed=5),threading.Event(),lambda _:None)
        for x in c.sdk.frame.call_args_list: self.assertEqual(x.args[1],[(0,0,0)]*2)
