# SPDX-License-Identifier: GPL-3.0-only
import io
import json
from pathlib import Path
import tempfile
import os
import subprocess
import unittest
import urllib.error
from unittest.mock import patch
from privacy import shareable_snapshot
from updates import check_release,version_tuple
from scripts.install_desktop import install,desktop_quote
from scripts.check_publication import findings
from model import load_profile
from engine import Engine

class PublicDistribution(unittest.TestCase):
    def test_export_reduces_identifiers_without_changing_source(self):
        data={'devices':[{'id':'sdk:123','location':'USB device','serial':'example','name':'test'}],
              'errors':['Read /home/example/file from tester@example.invalid at 192.0.2.1']}
        result=shareable_snapshot(data)
        self.assertEqual(result['devices'][0]['location'],'[omitido]')
        self.assertEqual(result['devices'][0]['id'],'device-001')
        self.assertIn('[email omitido]',result['errors'][0]);self.assertIn('[IP omitido]',result['errors'][0])
        self.assertEqual(data['devices'][0]['id'],'sdk:123')
    def test_release_check_uses_only_manual_request_and_version(self):
        def opener(request,timeout):
            self.assertEqual(timeout,8);self.assertNotIn('Authorization',request.headers)
            return io.BytesIO(json.dumps({'tag_name':'v99.0.0','html_url':'https://example.invalid/untrusted'}).encode())
        result=check_release(opener)
        self.assertTrue(result['update_available'])
        self.assertTrue(result['url'].startswith('https://github.com/'))
        self.assertEqual(result['command'],'sysrgb atualizar')
    def test_invalid_version_or_huge_response_is_rejected(self):
        with self.assertRaises(ValueError):version_tuple('v1.0.0; command')
        with self.assertRaises(RuntimeError):check_release(lambda *a,**k:io.BytesIO(b'x'*(256*1024+1)))
    def test_no_release_is_a_handled_case(self):
        def missing(*args,**kwargs):raise urllib.error.HTTPError('https://example.invalid',404,'Not Found',{},None)
        self.assertIsNone(check_release(missing)['latest'])
    def test_install_creates_one_portable_entry_and_handles_spaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            home=Path(tmp)/'home with spaces';repo=Path(tmp)/'project $safe %name'
            install(repo,home)
            entries=list((home/'.local/share/applications').glob('*.desktop'))
            self.assertEqual(len(entries),1)
            shell=(home/'.local/bin/sysrgb').read_text()
            self.assertIn('update.sh',shell);self.assertIn('start.sh',shell)
            self.assertIn('Exec="',entries[0].read_text())
            self.assertIn('%%',desktop_quote(repo))
    def test_demo_scene_uses_only_available_fictional_ids(self):
        engine=Engine(demo=True);engine.discover()
        data=json.loads((Path(__file__).resolve().parents[1]/'examples/cena-demo.json').read_text())
        configs,missing=load_profile(data,engine.targets)
        self.assertFalse(missing);self.assertEqual(len(configs),2)
        self.assertTrue(all(c['mode']=='ARGB' for c in configs.values()))
    def test_updater_refuses_dirty_clone_without_pull(self):
        self.check_update_refusal('official', ' M app.py', 'alterações locais')
    def test_updater_refuses_untrusted_remote(self):
        self.check_update_refusal('fork', '', 'remote origin')
    def check_update_refusal(self, remote, status, message):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);bin_dir=root/'bin';bin_dir.mkdir()
            git=bin_dir/'git'
            git.write_text('#!/usr/bin/env bash\ncase "$1 $2" in\n "rev-parse --show-toplevel") echo "$PWD" ;;\n "remote get-url") if [[ $MOCK_REMOTE == official ]]; then echo https://github.com/MoacirJr10/SysRGB.git; else echo https://example.invalid/fork; fi ;;\n "branch --show-current") echo main ;;\n "status --porcelain") printf \'%s\' "$MOCK_STATUS" ;;\n pull*) touch "$MOCK_PULL" ;;\nesac\n')
            git.chmod(0o755)
            env=dict(os.environ,PATH=str(bin_dir)+os.pathsep+os.environ['PATH'],MOCK_REMOTE=remote,MOCK_STATUS=status,MOCK_PULL=str(root/'pulled'))
            script=Path(__file__).resolve().parents[1]/'update.sh'
            result=subprocess.run(['bash',str(script)],env=env,capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0)
            self.assertIn(message,result.stderr)
            self.assertFalse((root/'pulled').exists())

    def test_publication_guard_detects_private_artifacts_and_network(self):
        self.assertTrue(findings('profiles/local.json','{}'))
        self.assertTrue(findings('notes.txt','192'+'.168'+'.1.1'))
        self.assertFalse(findings('demo.txt','127.0.0.1'))

if __name__=='__main__':unittest.main()
