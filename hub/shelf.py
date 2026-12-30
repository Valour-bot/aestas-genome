"""Local bookmark review. A keyword never creates an active reminder."""
import sqlite3,re,contextlib
from datetime import datetime
from memory import PRIVATE,sha,sensitive

def connect_shelf():
    PRIVATE.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(PRIVATE/'study-bookmarks.sqlite')
    db.row_factory=sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS items (id INTEGER PRIMARY KEY AUTOINCREMENT,topic TEXT,question TEXT,source TEXT,saved TEXT,due TEXT,state TEXT,UNIQUE(topic,question));
    CREATE TABLE IF NOT EXISTS judgement (item INTEGER PRIMARY KEY,reason TEXT,action TEXT);
    CREATE TABLE IF NOT EXISTS reviewed (ref TEXT PRIMARY KEY);
    CREATE TRIGGER IF NOT EXISTS clear_note AFTER DELETE ON items BEGIN DELETE FROM judgement WHERE item=OLD.id; END;
    """)
    return db

def intent(s):
    s=s.strip()
    if not s or len(s)>240 or sensitive.search(s):return None
    if re.search(r'不必保留|不需要保留|不用保留|不保留|不要保留|别保留|不用记|不要记|别记|保留了什么|保留的东西|工作台|书签|技能|配置|原版|原件|原图|初版|样式|界面|代码文件|保留.{0,5}位小数|保留意见|都留着|[“「]保留|是否保留|保留吗|保留的|[Ss]kill',s):return None
    if re.search(r'^(?:好[的啊]?[,， ]*)?(?:这个|这题|这块|这里|先|帮我|暂时|这点)*(?:保留|留着|先放一放|之后再讲|回头再看|留到以后|以后再讲)',s):
        return '明确要求留存，需确认前文所指'
    if re.search(r'这个问题先保留|这个问题留着|这点保留|先记住|先记下|记一下这个问题|等我考完|考完再|回头再学|以后再研究|下次再看|以后有时间看|之后再学|留个坑|先跳过这',s):
        return '可能想以后继续，未安排提醒'
    return None

def ref(row):
    return sha('|'.join(str(row[k]) for k in ['channel','thread','pos','stamp']).encode())[:18]

def review(index,db):
    items=[dict(r) for r in db.execute("""SELECT i.*,j.reason,j.action FROM items i LEFT JOIN judgement j ON i.id=j.item
     ORDER BY CASE i.state WHEN 'open' THEN 0 WHEN 'shown' THEN 1 ELSE 2 END,i.saved DESC,i.id DESC""")]
    seen=set(r[0] for r in db.execute('SELECT ref FROM reviewed'))
    for row in index.execute("""SELECT channel,thread,pos,stamp,body FROM msg WHERE role='user' AND quoted=0
        AND length(body)<=240 ORDER BY stamp DESC"""):
        if ref(row) in seen:continue
        why=intent(row['body'])
        if not why:continue
        stamp=row['stamp']
        try:stamp=datetime.fromisoformat(stamp).astimezone().date().isoformat()
        except ValueError:stamp=stamp[:10] or '日期待核对'
        # Keep source text out of the HTML. Context is retrieved on demand.
        items.append(dict(id=ref(row),topic=row['channel'],state='candidate',saved=stamp,
            question='待核对的留存请求',source=f"{row['channel']} · {row['thread'][:8]} · {row['pos']}",
            reason=why,action='先读相邻对话，区分上一问和下一问。'))
    return items

def dashboard_items(index):
    with contextlib.closing(connect_shelf()) as db:return review(index,db)

def context(index,key):
    for row in index.execute("SELECT * FROM msg WHERE role='user' AND quoted=0"):
        if ref(row)!=key or not intent(row['body']):continue
        prev=index.execute("""SELECT role,body,pos FROM msg WHERE thread=? AND channel=? AND file=? AND
            (stamp<? OR (stamp=? AND rowid<(SELECT rowid FROM msg WHERE file=? AND thread=? AND pos=?)))
            ORDER BY stamp DESC,rowid DESC LIMIT 3""",(row['thread'],row['channel'],row['file'],row['stamp'],row['stamp'],row['file'],row['thread'],row['pos'])).fetchall()
        return {'context':[dict(x) for x in reversed(prev)],'request':row['body'],'source':row['channel']+' '+row['thread'][:8]+' #'+row['pos']}
    raise ValueError('candidate not found')

def resolve(db,key,day,source,state,topic,question,reason,action):
    if state not in ('open','someday','mute','done'):raise ValueError('unsupported state')
    if any(not v.strip() or len(v)>260 or sensitive.search(v) for v in (source,topic,question,reason,action)):raise ValueError('short non-sensitive summaries required')
    from datetime import date,timedelta
    due=str(date.fromisoformat(day)+timedelta(days=1))
    with db:
        db.execute('INSERT OR IGNORE INTO items(topic,question,source,saved,due,state) VALUES(?,?,?,?,?,?)',(topic,question,source,day,due,state))
        item=db.execute('SELECT id FROM items WHERE topic=? AND question=?',(topic,question)).fetchone()[0]
        db.execute('INSERT OR REPLACE INTO judgement VALUES(?,?,?)',(item,reason,action))
        db.execute('INSERT OR IGNORE INTO reviewed VALUES(?)',(key,))
    return item

def handle(index,*args):
    with contextlib.closing(connect_shelf()) as db:
        if not args:return review(index,db)
        op,key,*rest=args
        if op=='context':return context(index,key)
        item=next((r for r in review(index,db) if r['id']==key and r['state']=='candidate'),None)
        if not item:raise ValueError('candidate no longer pending')
        if op=='ignore':
            with db:db.execute('INSERT OR IGNORE INTO reviewed VALUES(?)',(key,))
            return 'ignored'
        if op=='save':return resolve(db,key,item['saved'],item['source'],*rest)
        raise ValueError(op)
