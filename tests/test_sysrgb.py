# SPDX-License-Identifier: GPL-3.0-only
import unittest
from unittest.mock import patch
from drivers.lianli import color_packet, feature_packet, LianLi
from effects import frame, EFFECTS
from main import validate, FANS

class Tests(unittest.TestCase):
    def test_report(self):
        p=color_packet(2,[(128,0,255)]*64)
        self.assertEqual(len(p),353); self.assertEqual(p[:5],bytes([224,49,128,255,0])); self.assertEqual(p[194:],bytes(159))
    def test_features(self):
        self.assertEqual(feature_packet(224,16,50,19),bytes([224,16,50,19])+bytes(7))
    def test_sequence(self):
        x=LianLi(); x.fd=99
        with patch.object(x,'feature') as f, patch('drivers.lianli.os.write',return_value=353), patch('drivers.lianli.time.sleep'):
            x.frame(2,[(0,255,0)]*64)
        self.assertEqual([c.args for c in f.call_args_list],[(224,16,48,0),(224,16,50,19),(224,17,1,0,0,2),(224,96,0,1)])
    def test_effects(self):
        for e in EFFECTS:
            c=frame(e,(128,0,255),32,.3,.5)
            self.assertEqual(len(c),32); self.assertTrue(all(0<=v<=128 for rgb in c for v in rgb))
        self.assertEqual(frame('Desligado',(255,255,255),1,0,1),[(0,0,0)])
    def test_profile(self):
        s={'targets':list(FANS),'color':'8000FF','effect':'Estático','brightness':100,'speed':5}
        self.assertEqual(validate(s),s)
        with self.assertRaises(ValueError): validate(dict(s,brightness=101))
if __name__=='__main__': unittest.main()
