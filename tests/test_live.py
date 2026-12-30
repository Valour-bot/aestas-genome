import sys,unittest,tempfile,json,queue,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'hub'))
import live,memory,cue,portable

class Live(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.d=Path(tmp.name)
        m=patch.object(memory,'DATA',self.d);m.start();self.addCleanup(m.stop)
        self.db=memory.connect();self.addCleanup(self.db.close)
        self.p=self.d/'sample.jsonl'
    def add(self,body,role='user'):
        item=dict(type='response_item',payload=dict(type='message',role=role,content=body))
        with self.p.open('a',encoding='utf8') as f:f.write(json.dumps(item)+'\n')
        memory.add(self.db,'codex',self.p)
    def texts(self):return [r[0] for r in self.db.execute('SELECT body FROM msg ORDER BY CAST(pos AS INT)')]
    def test_append_and_rewrite(self):
        self.p.write_text(json.dumps(dict(type='session_meta',payload=dict(id='session')))+'\n')
        self.add('start')
        self.add('next')
        self.assertEqual(self.texts(),['start','next'])
        self.assertEqual(self.db.execute('SELECT count(*) FROM msg WHERE thread=?',('session',)).fetchone()[0],2)
        self.p.write_text(self.p.read_text().replace('start','changed'))
        self.add('end')
        self.assertEqual(self.texts(),['changed','next','end'])
        with self.p.open('a') as f:f.write('{')
        with self.assertRaises(ValueError):memory.add(self.db,'codex',self.p)
        self.assertEqual(self.texts(),['changed','next','end'])
        self.p.write_text('')
        memory.add(self.db,'codex',self.p)
        self.assertEqual(self.texts(),[])
    def test_hidden_continuation(self):
        self.add('不要记录');self.add('hidden','assistant');self.add('visible')
        self.assertEqual(self.texts(),['visible'])
    def test_marked_and_subagent(self):
        self.add('[AESTAS-CHECK] example');self.add('hidden','assistant')
        self.assertEqual(self.texts(),[])
        self.p.write_text(json.dumps(dict(type='session_meta',payload=dict(source='subagent')))+'\n')
        self.add('child');self.add('still hidden')
        self.assertEqual(self.texts(),[])
    def test_route(self):
        for text in ('在吗','不要查之前的原话','不要回忆上次','只看当前问题','今天刚考完'):
            self.assertFalse(cue.route(text))
        q='上次讲的矩阵是哪种'
        r=cue.respond(dict(hook_event_name='UserPromptSubmit',prompt=q))
        self.assertIn('recall',str(r));self.assertNotIn(q,str(r))
        self.assertEqual(cue.route('我来反推'),'learn-with-me')
        self.assertEqual(cue.route('请做两个小样'),'personal-mode')
    def test_hook(self):
        cid='a'*36
        p=self.d/'.gemini/antigravity/brain'/cid/'.system_generated/logs/transcript.jsonl'
        p.parent.mkdir(parents=True)
        p.write_text(json.dumps(dict(type='USER_INPUT',content='<'+'USER_REQUEST>上次呢</USER_REQUEST>'))+'\n')
        e=dict(hookEventName='PreInvocation',transcriptPath=str(p),conversationId=cid)
        with patch.object(cue,'HOME',self.d):
            self.assertIn('injectSteps',cue.respond(e))
            self.assertFalse(cue.respond(dict(e,invocationNum=1)))
            self.assertFalse(cue.respond(dict(e,transcriptPath=str(self.p))))
    def test_batch(self):
        q=queue.Queue()
        for k in ('codex','codex','skills'):q.put((k,time.monotonic()))
        kinds,_=live.batch(q,time.monotonic()+2,.01)
        self.assertEqual(kinds,{'skills','codex'})
    def test_adapter(self):
        with patch.object(portable,'SKILLS',self.d):
            for name,s in portable.catalog().items():
                if s['area']=='learning':continue
                import shutil
                shutil.copytree(portable.ROOT/s['area']/name,self.d/name)
            files,_=portable.targets(sys.executable)
            self.assertGreaterEqual(sum(p.endswith('/SKILL.md') for p in files),16)
            for name,body in files.items():
                if name.endswith('/SKILL.md'):
                    self.assertIn('name: '+name.split('/')[1]+'\n',body)
                    self.assertNotIn('~/.codex/',body)
            (self.d/'correct/SKILL.md').write_text('local')
            self.assertNotIn('skills/aestas-correct/SKILL.md',portable.targets(sys.executable)[0])
