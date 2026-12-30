import sys,unittest,tempfile,time,subprocess,os
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'hub'))
import app,digest,memory,monitor,runtime,versions,worker

class Quiet(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d=Path(d.name)
        for mod in [app,digest,memory,monitor,runtime]:
            p=patch.object(mod,'DATA',self.d)
            p.start();self.addCleanup(p.stop)
        self.db=memory.connect();self.addCleanup(self.db.close)
    def test_clean_ticks_do_not_render(self):
        r=runtime.Runtime()
        with patch.object(app,'dashboard') as render,patch.object(runtime.release,'daily') as git:
            r.finish()
            for _ in range(10):r.finish()
            self.assertEqual(render.call_count,1)
            git.assert_not_called()
            (self.d/'sync.json').write_text('{}')
            r.last_render=0
            r.finish()
            self.assertEqual(render.call_count,2)
    def test_git_hidden(self):
        with patch('subprocess.run') as run:
            versions.git('log','-1')
            self.assertEqual(run.call_args.kwargs['creationflags'],getattr(subprocess,'CREATE_NO_WINDOW',0))
    def test_cached_history(self):
        with patch.object(app,'git',return_value='one') as git:
            self.assertEqual(app.recent_log(),['one'])
            self.assertEqual(app.recent_log(),['one'])
            self.assertEqual(git.call_count,1)
    def test_skip_empty_and_simple(self):
        self.assertEqual(digest.packet(self.db,'day'),{'run':False})
        self.db.execute('INSERT INTO msg VALUES(?,?,?,?,?,?,?,?,?)',
                        ('file','codex','thread','1',memory.now(),'user','好的，继续，谢谢','fp',0))
        self.db.commit()
        self.assertFalse(digest.packet(self.db,'day')['run'])
        self.db.execute("UPDATE msg SET body='为什么这次计算少了一项'")
        self.db.commit()
        self.assertTrue(digest.packet(self.db,'day')['run'])
    def test_model_idle_exit(self):
        w=worker.Worker(.35)
        self.addCleanup(w.close)
        with patch.dict(os.environ,AESTAS_DATA=str(self.d)):
            self.assertEqual(w.call('index')['texts'],0)
            w.proc.wait(timeout=10)
            self.assertFalse(w.active())
            w.call('index')
            self.assertEqual(w.starts,2)
    def test_skill_cost(self):
        p=self.d/'sample/SKILL.md';p.parent.mkdir()
        p.write_text('---\nname: sample\ndescription: sample\n---\n')
        cache={}
        first=monitor.inventory(self.d,cache)
        with patch.object(Path,'read_bytes',side_effect=AssertionError):
            self.assertEqual(first,monitor.inventory(self.d,cache))
        p.write_text('changed')
        self.assertNotEqual(first,monitor.inventory(self.d,cache))
    def test_retry(self):
        self.assertEqual([runtime.retry_delay(n) for n in (1,2,3,7,40)],[60,120,240,3600,3600])
        r=runtime.Runtime()
        q=self.d/'publish-head';q.write_text('a'*40)
        with patch.object(runtime.release,'daily',return_value={'sync':'offline or blocked'}) as fn:
            r.sync()
            fn.assert_not_called()
            r.retry['due']=0
            r.sync();r.thread.join()
            r.sync()
            self.assertEqual(fn.call_count,1)
            self.assertTrue(q.exists())
