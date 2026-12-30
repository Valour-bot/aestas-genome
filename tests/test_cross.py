import sys,unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch
from datetime import datetime,timezone,timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'hub'))
import portable,memory,digest

class Cross(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        change=patch.object(memory,'DATA',self.root)
        change.start();self.addCleanup(change.stop)
        self.db=memory.connect();self.addCleanup(self.db.close)

    def test_safe_repeat_and_conflict(self):
        root=self.root/'config';root.mkdir()
        m=root/'mcp_config.json';m.write_text('{"mcpServers":{"other":{}}}')
        def apply(enable=False):return portable.deploy(root,sys.executable,self.root,enable=enable)
        with patch.object(portable,'targets',return_value=({'rules/a.md':'one'},{'command':'test'})):
            self.assertFalse(apply(True)['conflicts'])
            self.assertEqual(apply()['changed'],[])
            self.assertIn('other',json.loads(m.read_text())['mcpServers'])
        with patch.object(portable,'targets',return_value=({'rules/a.md':'two'},{'command':'test'})):
            self.assertEqual(apply()['changed'],['rules/a.md'])
            p=root/'rules/a.md';p.write_text('personal')
            self.assertEqual(apply()['conflicts'],['rules/a.md'])
            self.assertEqual(p.read_text(),'personal')
            self.assertTrue(any(p.read_text()=='one' for p in self.root.rglob('a.md')))

    def test_no_opt_in(self):
        with self.assertRaises(ValueError):portable.deploy(self.root,sys.executable,self.root)

    def test_marked_conversation_excluded(self):
        f=self.root/'conversation/.system_generated/logs/log.jsonl'
        f.parent.mkdir(parents=True)
        rows=[dict(type='USER_INPUT',content='<'+'USER_REQUEST>[AESTAS-CHECK] example</USER_REQUEST>'),
              dict(type='PLANNER_RESPONSE',content='sample reply'),
              dict(type='USER_INPUT',content='<'+'USER_REQUEST>new question</USER_REQUEST>')]
        f.write_text(''.join(json.dumps(x)+'\n' for x in rows))
        memory.add(self.db,'antigravity',f)
        self.assertEqual(self.db.execute('SELECT count(*) FROM msg').fetchone()[0],0)

    def test_balanced_bounded_and_ack(self):
        db=self.db
        for i in range(11):
            ch='codex' if i<7 else 'antigravity'
            dt=datetime.now(timezone.utc)-timedelta(days=10 if i==0 else 0)
            db.execute('INSERT INTO msg VALUES(?,?,?,?,?,?,?,?,?)',
                (str(i),ch,str(i),str(i),dt.isoformat(),'assistant' if i==1 else 'user',
                 'sample '+str(i),str(i) if i!=9 else '8',int(i==2)))
        db.commit()
        def rows(d):return [x for g in d['items'] for x in g]
        day=digest.select(db,'day');items=rows(day)
        self.assertEqual(day,digest.select(db,'day'))
        self.assertEqual({r['channel'] for r in items},{'antigravity','codex'})
        self.assertEqual(day['threads'],3)
        self.assertFalse({'0','1','2'} & {r['pos'] for r in items})
        with self.assertRaises(ValueError):digest.ack(db,'day','wrong')
        digest.ack(db,'day',day['token'])
        self.assertFalse(any(x in items for x in rows(digest.select(db,'day'))))
        self.assertEqual(rows(digest.select(db,'week')),items)
