import sys,os,unittest,tempfile,sqlite3,json,zipfile,shutil
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'hub'))
import memory as m,versions as v,lab,release

class Hub(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=p=Path(tmp.name)
        for mod in [m,v,lab,release]:
            for field,value in dict(DATA=p/'data',SKILLS=p/'codex/skills',CODEX=p/'codex',PRIVATE=p/'codex/private-reviews',BASE=p/'data/base.json',WIKI=None).items():
                if hasattr(mod,field):
                    x=patch.object(mod,field,value);x.start();self.addCleanup(x.stop)
        self.db=m.connect();self.addCleanup(self.db.close)
    def test_adapters(self):
        f=self.root/'sample.jsonl'
        sample='sample twin'
        parts=[dict(type='text',text=sample)]
        for name,event in [
            ('codex',dict(type='response_item',payload=dict(type='message',role='user',content=parts))),
            ('antigravity',dict(type='USER_INPUT',content='<'+'USER_REQUEST>'+sample+'</USER_REQUEST>')),
            ('claude',dict(type='user',message=dict(content=parts))),
            ('cursor',dict(role='user',message=dict(content=parts))),
            ('generic',dict(role='user',text=sample,thread='a')),
            ('chatgpt',dict(current_node='n',mapping={'n':dict(message=dict(author=dict(role='user'),content=dict(parts=[sample])))}))]:
            f.write_text(json.dumps(event))
            self.assertTrue(m.add(self.db,name,f)[1])
            self.assertFalse(m.add(self.db,name,f)[1])
        hits=m.search(self.db,'twin',['codex','antigravity','claude','cursor','generic','chatgpt'])
        self.assertEqual((len(hits),len(hits[0]['sources'])),(1,6))
        self.assertEqual(m.search(self.db,'twin',[]),[])
    def test_sensitive_and_roles(self):
        f=self.root/'x'
        f.write_text('\n'.join(json.dumps(dict(text=t,thread='a',role=r)) for r,t in [('user','不要记录 sample'),('assistant','sample'),('user','sample key'),('assistant','sample example'),('user','password'+'=sample')]))
        m.add(self.db,'generic',f)
        self.assertEqual(len(m.search(self.db,'sample',['generic'])),1)
        self.assertEqual(len(m.search(self.db,'sample',['generic'],role='assistant')),1)
        m.forget(self.db,'generic','a')
        f.write_text(json.dumps(dict(text='sample new',thread='a',role='user')))
        m.add(self.db,'generic',f)
        self.assertFalse(m.search(self.db,'sample',['generic']))
    def test_refresh(self):
        f=self.root/'x.jsonl';roots=[('generic',self.root,'*.jsonl')]
        f.write_text(json.dumps(dict(text='before',thread='a',role='user')))
        self.assertEqual(m.refresh(self.db,roots)['updated'],1)
        self.assertEqual(m.refresh(self.db,roots)['unchanged'],1)
        f.write_text('{')
        self.assertTrue(m.refresh(self.db,roots)['errors'])
        f.write_text(json.dumps(dict(text='after',thread='a',role='user')))
        m.refresh(self.db,roots)
        self.assertFalse(m.search(self.db,'before',['generic']))
        f.unlink()
        self.assertEqual(m.refresh(self.db,roots)['removed'],1)
    def test_conflicts(self):
        for data,answer in [((1,2,3),'conflict'),((1,1,3),'incoming'),((1,2,1),'local'),((1,2,2),'same')]:
            self.assertEqual(v.classify(*data),answer)
        stamp=v.install(['recall'])
        p=v.SKILLS/'recall/SKILL.md'
        p.write_text('manual edit')
        with self.assertRaises(ValueError):v.install(['recall'])
        self.assertEqual(p.read_text(),'manual edit')
        rescue=v.rollback(stamp)
        self.assertFalse(p.exists())
        v.rollback(rescue)
        self.assertEqual(p.read_text(),'manual edit')
    def test_migration(self):
        d=lab.trials();lab.new(d,'sample','change','measure');d.close()
        m.PRIVATE.mkdir(parents=True)
        (m.PRIVATE/'learning-lab.md').write_text('sample')
        z=self.root/'private.zip';out=self.root/'restore'
        v.export_private(z,True);v.restore_private(z,out)
        self.assertTrue((out/'memory/index.db').exists())
        self.assertTrue((out/'memory/trials.sqlite').exists())
        self.assertEqual((out/'reviews/learning-lab.md').read_text(),'sample')
        with self.assertRaises(ValueError):v.restore_private(z,out)
        with self.assertRaises(ValueError):v.safe(out,'wiki/../outside')
        with zipfile.ZipFile(z,'a') as fout:fout.writestr('private.md','unknown')
        with self.assertRaises(ValueError):v.restore_private(z,self.root/'bad')
    def test_trials(self):
        db=lab.trials();self.addCleanup(db.close)
        k=lab.new(db,'sample','change','check')
        lab.record(db,k,'test','simulation','ok')
        lab.record(db,k,'one','transfer','yes')
        with self.assertRaises(ValueError):lab.decide(db,k,'采纳','too soon')
        with self.assertRaises(sqlite3.IntegrityError):lab.record(db,k,'one','independent','again')
        lab.record(db,k,'two','independent','ok')
        lab.decide(db,k,'采纳','tested')
        lab.record(db,k,'three','counter','miss')
        lab.decide(db,k,'停用','miss')
        with self.assertRaises(ValueError):lab.decide(db,k,'采纳','blocked')
    def test_guard(self):
        for name,data in [('private-reviews/x.md',b'sample'),('x.db',b'sample'),('ok.txt',b'password'+b'=sample'),('x.md',bytes([0]))]:
            with self.assertRaises(ValueError):release.guard(name,data)
