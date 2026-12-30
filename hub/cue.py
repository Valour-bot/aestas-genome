"""Route explicit continuity requests, without sending stored text or prompt data."""
import json,sys,re,os,time,hashlib
from pathlib import Path
if __name__=="__main__":sys.path.insert(0,str(Path(__file__).resolve().parent))
from memory import DATA,HOME,CODEX,sensitive

def route(q):
    if not isinstance(q,str) or not q.strip() or len(q)>1600 or sensitive.search(q):return ''
    if re.search(r'不.{0,5}(回忆|检索|读取|记录|查|历史|记忆)|仅本轮|只看当前|不要保存|新话题|^跨端每日联想|^每周按本机时间|^<|^# ',q):return ''
    if re.search('上回|上次|以前|之前|过往|还记得|接着上|我说过|我发过|回忆|原话|前几天|旧聊天',q):return 'recall'
    if re.search('先留着|搁置|上次保留|还有什么没学',q):return 'bookmarks'
    if re.search('复盘学习|学习方式复盘|学习风格',q):return 'learning-review'
    if re.search('做两个小样|对比原型|两个方案让我选',q):return 'personal-mode'
    if re.search('备考|考试计划|考前冲刺',q):return 'good-learning'
    if re.search('我来反推|让我反推',q):return 'learn-with-me'
    if re.search('反复出错|回归测试|反复犯',q):return 'correct'
    return ''

def latest(obj):
    cid=obj.get('conversationId','')
    if not re.fullmatch('[a-f0-9-]{36}',cid):return ''
    base=HOME/'.gemini/antigravity/brain'/cid/'.system_generated/logs'
    p=Path(obj.get('transcriptPath','')).expanduser()
    if p.parent!=base or p.name not in ('transcript.jsonl','transcript_full.jsonl') or p.resolve()!=p:return ''
    with p.open('rb') as f:
        f.seek(max(0,p.stat().st_size-32768))
        for line in reversed(f.read().splitlines()):
            try:r=json.loads(line)
            except ValueError:continue
            if r.get('type')=='PLANNER_RESPONSE':return ''
            if r.get('type')=='USER_INPUT':
                m=re.search(r'<USER[_]REQUEST>(.*?)</USER_REQUEST>',r.get('content',''),re.S)
                return m[1].strip() if m else ''
    return ''

def respond(obj):
    ag=obj.get('hookEventName')=='PreInvocation'
    if ag and obj.get('invocationNum',0)!=0:return {}
    if not ag and obj.get('hook_event_name')!='UserPromptSubmit':return {}
    q=latest(obj) if ag else obj.get('prompt','')
    name=route(q)
    if not name:return {}
    if ag:
        hint='本轮相关技能 aestas-'+name+'，先读取它。'
        if name=='recall':hint+='按提问范围调用 aestas_memory/search_memory 核对出处，未经允许不读取底层记录。'
        return {'injectSteps':[{'systemMessage':{'systemMessage':hint}}]}
    name='study-bookmarks' if name=='bookmarks' else name
    return dict(hookSpecificOutput=dict(hookEventName='UserPromptSubmit',additionalContext='按本轮需求使用 '+name+' 技能，遵守用户给定范围。'))

def install():
    import subprocess
    cmd=subprocess.list2cmdline([sys.executable,'-I','-B','-X','utf8',str(Path(__file__).resolve())])
    handler=dict(type='command',command=cmd,timeout=4)
    for path in (HOME/'.gemini/config/hooks.json',CODEX/'hooks.json'):
        d=json.loads(path.read_text('utf-8-sig')) if path.exists() else {}
        if path.parent==CODEX:
            arr=d.setdefault('hooks',{}).setdefault('UserPromptSubmit',[])
            if any(handler in g.get('hooks',[]) for g in arr):continue
            arr.append(dict(hooks=[handler]))
        else:
            entry={'PreInvocation':[handler]}
            if d.get('aestas-cue')==entry:continue
            if 'aestas-cue' in d:raise ValueError('hook name conflict')
            d['aestas-cue']=entry
        if path.exists():
            dest=DATA/'backups'/'cue'/str(time.time_ns());dest.mkdir(parents=True)
            (dest/'hooks.json').write_bytes(path.read_bytes())
        temp=path.with_suffix('.aestas.tmp')
        with temp.open('x',encoding='utf8') as f:json.dump(d,f,ensure_ascii=False,indent=2)
        temp.replace(path)

if __name__=='__main__':
    if sys.argv[1:]==['install']:install()
    else:
        try:
            event=json.load(sys.stdin);result=respond(event)
            if event.get('hookEventName')=='PreInvocation' and event.get('invocationNum',0)==0:
                tag=hashlib.sha256(event.get('conversationId','').encode()).hexdigest()[:12]
                try:(DATA/'cue-last.json').write_text(json.dumps(dict(time=time.time(),tag=tag,triggered=bool(result))))
                except OSError:pass
        except Exception:result={}
        print(json.dumps(result))
