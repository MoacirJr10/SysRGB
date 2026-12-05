# SPDX-License-Identifier: GPL-3.0-only
import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
from drivers.sdk import SDK, identify, TARGETS, location


def device(name, loc='', leds=8):
    return NS(name=name, metadata=NS(location=loc), leds=[None]*leds)


def devices():
    return [device('ENE DRAM','I2C: SMBus PIIX4 (/dev/i2c-7), address 0x73'),
            device('G Pro Wireless Gaming Mouse','HID',2),
            device('MSI B650M GAMING PLUS WIFI (MS-7E24)','HID',194),
            device('ENE DRAM','I2C: SMBus PIIX4 (/dev/i2c-7), address 0x71')]


class SDKTests(unittest.TestCase):
    def test_exact_mapping_out_of_order(self):
        ds=devices(); m=identify(ds)
        self.assertEqual(set(m),set(TARGETS))
        self.assertIs(m['RAM 1'],ds[3]); self.assertIs(m['RAM 2'],ds[0])
    def test_duplicate_ram_blocked(self):
        ds=devices(); ds.append(ds[0]); self.assertNotIn('RAM 2',identify(ds))
    def test_unknown_ram_not_guessed(self):
        self.assertEqual(identify([device('ENE DRAM','unknown')]),{})
    def test_location_old_api(self):
        self.assertEqual(location(NS(location='test')), 'test')
    def test_refresh_waits_for_enumeration(self):
        sdk=SDK(); sdk.process=Mock(); sdk.process.poll.return_value=None
        sdk.client=Mock(); sdk.client.devices=[]; sdk.client.protocol_version=3
        def update():
            if sdk.client.update.call_count==2: sdk.client.devices=devices()
        sdk.client.update.side_effect=update
        with patch('drivers.sdk.time.sleep'):
            self.assertEqual(set(sdk._refresh()),set(TARGETS))
        self.assertEqual(sdk.client.update.call_count,2)
    def test_partial_inventory_is_safe(self):
        sdk=SDK(); sdk.process=Mock(); sdk.process.poll.return_value=None
        sdk.client=Mock(); sdk.client.devices=[devices()[1]]; sdk.client.protocol_version=3
        self.assertEqual(set(sdk._refresh(seconds=0)),{'Mouse Logitech'})
    def test_none_placeholders_ignored(self):
        self.assertEqual(identify([None]),{})
    def test_diagnostic_no_color_commands(self):
        sdk=SDK(); sdk.client=Mock(); sdk.client.devices=devices()
        sdk.open=Mock()
        self.assertEqual(len(sdk.inventory()),4)
        self.assertEqual(sdk.client.mock_calls,[])
