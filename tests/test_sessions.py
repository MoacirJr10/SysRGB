# SPDX-License-Identifier: GPL-3.0-only
import threading
import unittest
from unittest.mock import patch, Mock
from main import run_session, gui_profile, DEFAULT_TARGETS, GUI_TARGETS, FANS, TARGETS

class SessionTests(unittest.TestCase):
    def test_fresh_controller_every_apply(self):
        first, second = Mock(), Mock()
        with patch('main.Controller', side_effect=[first, second]) as factory:
            for c in (first, second):
                run_session({}, threading.Event(), lambda _: None)
                self.assertEqual([x[0] for x in c.method_calls], ['run', 'close'])
            self.assertEqual(factory.call_count,2)
    def test_cleanup_on_failure(self):
        c=Mock(); c.run.side_effect=RuntimeError('teste')
        with patch('main.Controller', return_value=c):
            with self.assertRaises(RuntimeError): run_session({},threading.Event(), print)
        c.close.assert_called_once()
    def test_default_without_mouse(self):
        self.assertEqual(DEFAULT_TARGETS, FANS+TARGETS[:3])
        self.assertEqual(GUI_TARGETS,DEFAULT_TARGETS)
    def test_legacy_profile_mouse_removed(self):
        s=dict(targets=list(DEFAULT_TARGETS)+[TARGETS[3]],color='8000FF',effect='Estático',brightness=100,speed=5)
        self.assertEqual(gui_profile(s)['targets'],list(DEFAULT_TARGETS))
        self.assertIn(TARGETS[3],s['targets'])
    def test_cli_all_same_targets(self):
        import tempfile
        from pathlib import Path
        import main
        with tempfile.TemporaryDirectory() as d, patch.object(main,'STATE',Path(d)), patch('sys.argv',['main.py','--todos','--cor','8000FF']), patch('main.run_session') as run:
            main.main()
            self.assertEqual(run.call_args.args[0]['targets'],list(DEFAULT_TARGETS))
