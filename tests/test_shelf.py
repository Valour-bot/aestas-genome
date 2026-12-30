import unittest,sys,sqlite3,tempfile
from unittest.mock import patch
from datetime import date
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'hub'))
import shelf,lab,memory

class Review(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        for mod,k in [(shelf,'PRIVATE'),(memory,'DATA'),(lab,'DATA')]:
            p=patch.object(mod,k,Path(tmp.name));p.start();self.addCleanup(p.stop)
        self.db=memory.connect();self.addCleanup(self.db.close)
    def test_intent(self):
        for s in ['保留','保留，然后为什么？','这个先留着','等我考完再学']:
            self.assertTrue(shelf.intent(s))
        for s in ['别保留了','保留两位小数','保留初版的形状','都留着吧','提醒我保留了什么','今天累了','我觉得很有趣']:
            self.assertFalse(shelf.intent(s))
    def test_context(self):
        for n,(role,body) in enumerate([('user','之前的问题'),('assistant','保留这个答案'),('user','保留，然后换题'),('user','保留'),('user','保留')]):
            self.db.execute('INSERT INTO msg VALUES (?,?,?,?,?,?,?,?,?)',('file','antigravity','sample',str(n),'2026-01-01',role,body,'same',int(n==4)))
        items=shelf.handle(self.db)
        self.assertEqual(len(items),2)
        first=next(i['id'] for i in items if i['source'].endswith(' 2'))
        self.assertEqual(shelf.context(self.db,first)['context'][-1]['body'],'保留这个答案')
        shelf.handle(self.db,'save',first,'someday','topic','question','why','when')
        self.assertEqual(sorted(i['state'] for i in shelf.handle(self.db)),['candidate','someday'])
    def test_stage(self):
        db=lab.trials();self.addCleanup(db.close)
        key=lab.stage(db,'one','do','measure','why','stop',today=date(2026,12,29))
        with self.assertRaises(ValueError):lab.stage(db,'two','do2','measure','why','stop',today=date(2026,12,30))
        with self.assertRaises(ValueError):lab.stage(db,'one','do','measure','why','stop',today=date(2027,1,8))
        self.assertEqual(lab.queue(db)[0]['stage'],'暂存')
        with self.assertRaises(ValueError):lab.decide(db,key,'采纳','no')
        lab.decide(db,key,'试用','safe')
        lab.decide(db,key,'休眠','not needed')
        self.assertEqual(lab.queue(db)[0]['stage'],'休眠')
