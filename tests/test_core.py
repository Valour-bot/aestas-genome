import sys,unittest,tempfile,sqlite3,zipfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'hub'))
import memory,lab,monitor,release,retrieval,evaluation

class Core(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)
        for mod in (memory,lab,release,monitor):
            mock=patch.object(mod,'DATA',self.path)
            mock.start();self.addCleanup(mock.stop)
        self.db=lab.trials();self.addCleanup(self.db.close)

    def test_snapshots(self):
        root=self.path/'skills';d=root/'example';d.mkdir(parents=True)
        p=d/'SKILL.md';p.write_text('---\nname: example\ndescription: sample\n---')
        a=monitor.scan(root,self.path)
        self.assertEqual(a['checks']['example'],'ok')
        self.assertEqual(monitor.scan(root,self.path)['changed'],0)
        p.write_text('broken')
        self.assertEqual(monitor.scan(root,self.path)['checks']['example'],'review')
        with zipfile.ZipFile(self.path/'backups/watch'/(a['snapshot']+'.zip')) as z:
            self.assertIn(b'example',z.read('example/SKILL.md'))
        p.unlink()
        self.assertEqual(monitor.scan(root,self.path)['changed'],1)

    def test_sources_fallback_and_erasure(self):
        db=memory.connect();self.addCleanup(db.close)
        retrieval.setup(db)
        for k in ['wiki','generic']:
            db.execute('INSERT INTO msg VALUES(?,?,?,?,?,?,?,?,?)',(k,k,k,'1','date','user','sample test',k,0))
            db.execute('INSERT INTO vec VALUES(?,?,?)',(k,0,b'x'))
        with patch.object(retrieval,'encoder',side_effect=ImportError):
            hits=retrieval.find(db,'sample',['generic'])
        self.assertEqual([s['channel'] for s in hits[0]['sources']],['generic'])
        memory.forget(db,'generic','generic')
        self.assertEqual([x[0] for x in db.execute('SELECT fp FROM vec')],['wiki'])

    def test_offline_keeps_queue(self):
        q=self.path/'publish-head';q.write_text('f'*40)
        with patch.object(release,'network',side_effect=OSError),patch.object(release,'status',return_value={}):
            self.assertEqual(release.daily()['sync'],'offline or blocked')
        self.assertEqual(q.read_text(),'f'*40)

    def test_experiments(self):
        db=self.db
        k=lab.stage(db,'sample','try B','speed','example','fatigue')
        def pair(i,mode):
            for arm,seconds in [('A',90),('B',60)]:
                evaluation.observe(db,k,'practice',str(i),arm,arm+str(i),'pass',seconds,2,mode)
        with self.assertRaises(ValueError):pair(0,'real')
        lab.decide(db,k,'试用','start')
        pair(1,'simulation');pair(2,'real')
        lab.record(db,k,'one','independent','ok');lab.record(db,k,'two','transfer','ok')
        with self.assertRaises(ValueError):lab.decide(db,k,'条件采纳','practice')
        pair(3,'real')
        with self.assertRaises(sqlite3.IntegrityError):pair(3,'real')
        r=evaluation.report(db,k)
        self.assertEqual(r['scopes'][0]['delta']['seconds'],-30)
        self.assertEqual(r['simulations'],2)
        with self.assertRaises(ValueError):lab.decide(db,k,'条件采纳','other')
        lab.decide(db,k,'条件采纳','practice')
        lab.record(db,k,'three','counter','slower')
        self.assertEqual(evaluation.report(db,k)['eligible'],[])
        lab.decide(db,k,'停用','counter')
        self.assertEqual(evaluation.review(db),[])

    def test_idle(self):
        k=lab.stage(self.db,'sample','plan','score','reason','stop')
        self.db.execute("UPDATE changes SET stamp='2000-01-01T00:00:00+00:00'")
        self.assertEqual(evaluation.report(self.db,k)['advice'],'建议休眠')
        self.assertEqual(lab.queue(self.db)[0]['stage'],'暂存')
