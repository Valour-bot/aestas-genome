"""Local index. No network, credentials, model calls or original-file mutations."""
import hashlib,json,os,re,sqlite3,contextlib
from datetime import datetime,timezone
from pathlib import Path

HOME=Path.home()
DATA=Path(os.environ.get('AESTAS_DATA',Path(os.getenv('LOCALAPPDATA',HOME/'.local/share'))/'AestasMemory'))
CODEX=Path(os.environ.get('CODEX_HOME',HOME/'.codex'))
PRIVATE=CODEX/'private-reviews'
SETTINGS=json.loads((DATA/'settings.json').read_text('utf8')) if (DATA/'settings.json').is_file() else {}
_W=os.getenv('AESTAS_WIKI') or SETTINGS.get('wiki')
WIKI=Path(_W) if _W else None
def now():return datetime.now(timezone.utc).isoformat(timespec='seconds')
def sha(b):return hashlib.sha256(b).hexdigest()
def save(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True)
    t=p.with_suffix('.'+str(os.getpid())+'.partial')
    t.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
    t.replace(p)

def connect():
    DATA.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(DATA/'index.db',timeout=15)
    db.row_factory=sqlite3.Row
    db.executescript("""
    PRAGMA secure_delete=ON;
    CREATE TABLE IF NOT EXISTS files(id TEXT PRIMARY KEY, source TEXT, version TEXT);
    CREATE TABLE IF NOT EXISTS msg(file TEXT, channel TEXT, thread TEXT, pos TEXT, stamp TEXT,
      role TEXT, body TEXT, fingerprint TEXT, quoted INTEGER, PRIMARY KEY(file,thread,pos));
    CREATE INDEX IF NOT EXISTS fp ON msg(fingerprint);
    CREATE INDEX IF NOT EXISTS dt ON msg(stamp DESC);
    CREATE TABLE IF NOT EXISTS ignored(channel TEXT,thread TEXT,PRIMARY KEY(channel,thread));
    """)
    return db

def pieces(seq):
    if isinstance(seq,str):return seq
    return '\n'.join(t if isinstance(t,str) else (t.get('text','') or '') if isinstance(t,dict) and t.get('type') in ('text','input_text','output_text') else '' for t in seq or [])

def messages(kind,path,cursor=None):
    if kind=='wiki':
        for i,block in enumerate(re.split(r'(?m)(?=^#{1,3} )',path.read_text('utf-8-sig'))):
            yield path.stem,str(i),datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat(),'note',block
        return
    if kind=='chatgpt':
        items=json.loads(path.read_text('utf-8-sig'))
        for conv in items if isinstance(items,list) else [items]:
            graph=conv['mapping']; k=conv['current_node'];seen=set()
            while k and k in graph and k not in seen:
                seen.add(k);node=graph[k];m=node.get('message') or {};role=m.get('author',{}).get('role')
                if role in ('user','assistant') and not m.get('metadata',{}).get('is_visually_hidden_from_conversation') and m.get('recipient','all')=='all':
                    stamp=datetime.fromtimestamp(m['create_time'],timezone.utc).isoformat() if m.get('create_time') else ''
                    yield conv.get('conversation_id') or conv.get('id') or conv['current_node'],k,stamp,role,pieces(m['content'].get('parts'))
                k=node.get('parent')
        return
    thread=path.parents[2].name if kind=='antigravity' else path.stem
    cursor=cursor if cursor is not None else {}
    thread=cursor.get('thread',thread)
    with path.open('rb') as stream:
        stream.seek(cursor.get('size',0))
        for n,raw in enumerate(stream,cursor.get('lines',0)):
            cursor['lines']=n+1
            cursor['thread']=thread
            line=raw.decode('utf-8-sig')
            if not line.strip():continue
            j=json.loads(line);typ=j.get('type');pos=str(n);stamp=j.get('timestamp','')
            if kind=='codex':
                p=j.get('payload',{})
                if typ=='session_meta':
                    if 'subagent' in str(p.get('source','')).lower():
                        cursor['skip']=True;return
                    thread=p.get('id',thread);cursor['thread']=thread
                if typ!='response_item' or p.get('type')!='message':continue
                role=p.get('role');body=pieces(p.get('content'))
                if role=='assistant' and p.get('phase')=='commentary':continue
            elif kind=='antigravity':
                role={'USER_INPUT':'user','PLANNER_RESPONSE':'assistant'}.get(typ)
                body=j.get('content','') or ''
                if role=='user':
                    match=re.search(r'<USER[_]REQUEST>(.*?)</USER_REQUEST>',body,re.S)
                    if not match:continue
                    body=match[1]
                stamp=j.get('created_at','');pos=str(j.get('step_index',n))
            elif kind=='claude':
                if j.get('isSidechain') or j.get('isMeta'):continue
                thread=j.get('sessionId',thread);role=typ;body=pieces(j.get('message',{}).get('content'))
            elif kind=='cursor':
                role=j.get('role');body=pieces(j.get('message',{}).get('content') or j.get('content'))
            else:
                role=j['role'];body=j['text'];thread=j['thread'];stamp=j.get('time','')
            if role in ('user','assistant'):yield thread,pos,stamp,role,body

skip=re.compile(r'不要记录|不许记录|不要入档|别记下|不要保存|不要归档|别存这|别记录|不入库|do not (?:save|record)|^# AGENTS\.md|^<[\w_-]+>|^<[\w_-]+ [^>]*>|^Side conversation boundary|^# Selected text|^# Diff comments|^# Files |^# Response annotations|^You are |^::automation|<environment_context>|<permissions instructions>|<INSTRUCTIONS>|^跨端每日联想|^每周按本机时间|^整理本人在这台电脑|^在隔离测试|^按以下教学约定|<system-reminder>|^# Context from my IDE',re.I)
sensitive=re.compile(r'BEGI[N] .*PRIVATE KEY|(?:access[_-]?token|api[_-]?key|password|secret|密码|口令|验证码|授权码|cookie|bearer|密钥)\s*[:=： ]|(?:gh[pousr]_|github_pat_|sk-)[\w-]{12,}|https?://\S+[?&](?:token|key|sign|auth)=|\b[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}\b|(?<!\d)1[3-9]\d{9}(?!\d)',re.I)
def prefix_hash(stream,size):
    h=hashlib.sha256()
    while size:
        part=stream.read(min(size,262144))
        if not part:raise ValueError('file truncated during indexing')
        h.update(part);size-=len(part)
    return h

def add(db,source,p):
    key=sha((source+str(p)).encode())
    stat=p.stat();version=f'v5-{stat.st_size}-{stat.st_mtime_ns}'
    if db.execute('SELECT 1 FROM files WHERE id=? AND version=?',(key,version)).fetchone():return key,False
    blocked={x[0] for x in db.execute('SELECT thread FROM ignored WHERE channel=?',(source,))}
    live=source in ('codex','antigravity')
    cur={};hasher=None
    if live:
        db.execute('CREATE TABLE IF NOT EXISTS tails(id TEXT PRIMARY KEY,state TEXT)')
        prior=db.execute('SELECT state FROM tails WHERE id=?',(key,)).fetchone()
        if prior:
            prev=json.loads(prior[0])
            if 0<prev['size']<stat.st_size:
                with p.open('rb') as f:
                    h=prefix_hash(f,prev['size'])
                    if h.hexdigest()==prev['checksum']:cur=prev;hasher=h
    with db:
        if not cur:db.execute('DELETE FROM msg WHERE file=?',(key,))
        db.execute('INSERT OR REPLACE INTO files VALUES(?,?,?)',(key,source,version))
        hide=cur.get('hide',{})
        if cur.get('test'):blocked.add(cur['test'])
        for thread,pos,stamp,role,s in (() if cur.get('skip') else messages(source,p,cur)):
            if thread in blocked:continue
            s=s.strip()
            if source=='codex' and role=='user' and s.startswith('# Files mentioned by the user:') and s.count('# My request:')==1:
                s=s.split('# My request:',1)[1].split('<image ')[0].strip()
            if role=='user' and s.startswith('[AESTAS-CHECK]'):
                blocked.add(thread);cur["test"]=thread
                db.execute('DELETE FROM msg WHERE file=? AND thread=?',(key,thread))
                continue
            if role=='user':hide[thread]=bool(skip.search(s) or sensitive.search(s))
            if not s or hide.get(thread) or sensitive.search(s) or skip.search(s) or len(s)>16000:continue
            quoted=bool(re.search(r'(?m)^\s*>|```|以下是.{0,8}(回答|原文)|转发|引用|ChatGPT 说|@\[(?:Quote|引用)\]|<quoted',s))
            norm=re.sub(r'\s+','',s).casefold()
            fp=sha(norm.encode())
            db.execute('INSERT OR REPLACE INTO msg VALUES(?,?,?,?,?,?,?,?,?)',(key,source,thread,pos,str(stamp or ''),role,s[:600],fp,quoted))
        if live:
            with p.open('rb') as f:
                if hasher is None:hasher=prefix_hash(f,stat.st_size)
                else:
                    f.seek(cur['size'])
                    hasher.update(f.read(stat.st_size-cur['size']))
                f.seek(max(0,stat.st_size-1))
                complete=f.read(1)==b'\n'
            current=p.stat()
            if (current.st_size,current.st_mtime_ns)!=(stat.st_size,stat.st_mtime_ns):raise ValueError('file changing')
            if complete:
                cur.update(hide=hide,checksum=hasher.hexdigest(),size=stat.st_size)
                db.execute('INSERT OR REPLACE INTO tails VALUES(?,?)',(key,json.dumps(cur)))
            else:db.execute('DELETE FROM tails WHERE id=?',(key,))
    return key,True

def roots():
    ag=HOME/'.gemini/antigravity/brain'
    for folder in ['sessions','archived_sessions']:
        yield 'codex',CODEX/folder,'**/*.jsonl'
    yield 'antigravity',ag,'*/.system_generated/logs/transcript_full.jsonl'
    for name in ['chatgpt','claude','cursor','generic']:
        yield name,DATA/'imports'/name,'**/conversations*.json' if name=='chatgpt' else '**/*.jsonl'
    if WIKI:yield 'wiki',WIKI/'wiki','**/*.md'

def refresh(db,sources=None,channels=None):
    stats=dict(updated=0,unchanged=0,removed=0,errors=[],time=now())
    active=set();seen=set()
    agdb=HOME/'.gemini/antigravity/conversation_summaries.db'
    allowed=None
    if sources is None and (not channels or 'antigravity' in channels) and agdb.is_file():
        with contextlib.closing(sqlite3.connect(agdb.as_uri()+'?mode=ro',uri=True)) as catalog:
            allowed={r[0] for r in catalog.execute('SELECT conversation_id FROM conversation_summaries WHERE nesting_depth=0')}
    for name,root,pattern in sources if sources is not None else roots():
        if channels and name not in channels:continue
        if not root.is_dir():continue
        active.add(name)
        for p in root.glob(pattern):
            if name=='antigravity' and allowed is not None and p.parents[2].name not in allowed:continue
            if not p.is_file() or not p.resolve().is_relative_to(root.resolve()):continue
            try:
                key,changed=add(db,name,p)
                seen.add(key);stats['updated' if changed else 'unchanged']+=1
            except (ValueError,KeyError,IndexError,TypeError,AttributeError,OSError,sqlite3.Error,OverflowError) as e:
                seen.add(sha((name+str(p)).encode()))
                stats['errors'].append([name,sha(str(p).encode())[:8],type(e).__name__])
    with db:
        db.execute('CREATE TABLE IF NOT EXISTS tails(id TEXT PRIMARY KEY,state TEXT)')
        for key,name in db.execute('SELECT id,source FROM files').fetchall():
            if name in active and key not in seen:
                db.execute('DELETE FROM msg WHERE file=?',(key,))
                db.execute('DELETE FROM tails WHERE id=?',(key,))
                db.execute('DELETE FROM files WHERE id=?',(key,));stats['removed']+=1
    return stats

def forget(db,source,thread):
    with db:
        db.execute('INSERT OR IGNORE INTO ignored VALUES(?,?)',(source,thread))
        db.execute('DELETE FROM msg WHERE channel=? AND thread=?',(source,thread))
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='vec'").fetchone():
            db.execute('DELETE FROM vec WHERE fp NOT IN (SELECT fingerprint FROM msg)')

def search(db,q,sources,limit=5,role='user'):
    if len(q.strip())<2 or not sources or role not in ['user','assistant','note','any']:return []
    marks=','.join('?' for _ in sources)
    sql=f"""SELECT * FROM msg WHERE channel IN ({marks}) AND instr(lower(body),lower(?))>0
          AND (role=? OR ?='any') ORDER BY quoted,stamp DESC LIMIT 300"""
    hits={}; limit=max(1,min(limit,12))
    for row in db.execute(sql,(*sources,q.strip(),role,role)):
        fp=row['fingerprint']
        if fp not in hits and len(hits)>=limit:continue
        text=row['body'];i=max(0,text.lower().find(q.strip().lower())- 60)
        item=hits.setdefault(fp,dict(snippet=text[i:i+180],sources=[]))
        if len(item['sources'])<6:item['sources'].append({k:row[k] for k in ('channel','thread','pos','stamp','role','quoted')})
    return list(hits.values())

def counts(db):
    return [dict(x) for x in db.execute('SELECT channel,count(distinct thread) threads,count(*) records,count(distinct fingerprint) unique_texts FROM msg GROUP BY channel')]

def bookmarks():
    p=PRIVATE/'study-bookmarks.sqlite'
    if not p.exists():return []
    with contextlib.closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row
        return [dict(x) for x in db.execute("SELECT topic,question,saved,state FROM items WHERE state IN ('open','shown') ORDER BY saved")]
