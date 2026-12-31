import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'hub'))
import auto_public as ap

class PublicTests(unittest.TestCase):
    def test_wait_until_unchanged(self):
        old = dict(state='waiting',key='a',since=10)
        self.assertFalse(ap.stable(old,'a',69,60))
        self.assertFalse(ap.stable(old,'b',70,60))
        self.assertTrue(ap.stable(old,'a',70,60))

    def test_scope(self):
        for path in ['experiments/a/SKILL.md','notes/a.md','hub/release.py',
                     'hub/auto_public.py','hub/bridge.py','AGENTS.md','tests/fixture.json',
                     'skills/a/../SKILL.md','companion/demo/notes.md']:
            with self.assertRaises(ValueError,msg=path):
                ap.check_path(path)
        for path in ['companion/demo/SKILL.md','tests/test_sample.py','hub/cue.py','manifest.json']:
            ap.check_path(path)

    def test_data_and_permissions(self):
        for value in ['仅本'+'机','新增'+'权限','/ho'+'me/example/a','user'+'@example.org',
                      'api'+'_key'+'='+'example','gh'+'p_'+'A'*30]:
            with self.assertRaises(ValueError):
                ap.inspect_change('hub/guide.md',value.encode(),value)

    def test_metadata_and_syntax(self):
        with self.assertRaises(SyntaxError):
            ap.inspect_change('tests/test_a.py',b'def (','def (')
        with self.assertRaises(ValueError):
            ap.inspect_change('skills/demo/SKILL.md',b'hello','hello')
        ap.inspect_change('skills/demo/SKILL.md',b'---\nname: demo\ndescription: sample\n---\n','sample')
