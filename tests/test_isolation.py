# SPDX-License-Identifier: GPL-3.0-only
import threading
import unittest
from unittest.mock import Mock
from main import Controller, FANS, TARGETS

class IsolationTests(unittest.TestCase):
    def settings(self, targets):
        return dict(targets=list(targets), color='8000FF', effect='Estático', brightness=100, speed=5)
    def test_missing_sdk_does_not_block_fans(self):
        c=Controller(); c.fans=Mock(); c.sdk=Mock(); c.sdk.open.side_effect=ModuleNotFoundError('openrgb')
        out=[]; c.run(self.settings(FANS+TARGETS),threading.Event(),out.append)
        self.assertEqual(c.fans.frame.call_count,3); self.assertIn('Parcial: 3/7',out[-1]); self.assertIn('openrgb',out[-1])
    def test_one_sdk_target_does_not_block_other(self):
        c=Controller(); c.fans=Mock(); c.sdk=Mock(); c.sdk.size.return_value=8
        c.sdk.prepare.side_effect=[RuntimeError('falha'),None]
        out=[]; c.run(self.settings(TARGETS[:2]),threading.Event(),out.append)
        self.assertEqual(c.sdk.frame.call_args.args[0],TARGETS[1]); self.assertIn('Parcial: 1/2',out[-1])
    def test_fan_port_failure_isolated(self):
        c=Controller(); c.fans=Mock(); c.fans.frame.side_effect=[OSError('falha'),None,None]
        out=[]; c.run(self.settings(FANS),threading.Event(),out.append)
        self.assertEqual(c.fans.frame.call_count,3); self.assertIn('Parcial: 2/3',out[-1])
    def test_all_fail(self):
        c=Controller(); c.sdk=Mock(); c.sdk.open.side_effect=RuntimeError('SDK ausente')
        with self.assertRaisesRegex(RuntimeError,'0/1'):
            c.run(self.settings(TARGETS[:1]),threading.Event(),lambda msg:None)
