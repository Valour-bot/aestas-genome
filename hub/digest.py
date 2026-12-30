"""Bounded cross-client review. Store receipts, never duplicate message bodies."""
import json,re,sys,hashlib
from datetime import datetime,timezone,timedelta
from memory import connect,sensitive,skip,DATA,WIKI,PRIVATE,now,save
import struct,time

def diverse(db,group):
    # Use existing normalized vectors only to order candidates. Never drop a distinct claim.
    if len(group)<3:return group
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='vec'").fetchone():return group
    def vector(fp):
        row=db.execute('SELECT v FROM vec WHERE fp=? AND chunk=0',(fp,)).fetchone()
        if row and len(row[0])==2048:return struct.unpack('<512f',row[0])
    top=vector(group[0][1])
    if top is None:return group
    def rank(entry):
        other=vector(entry[1])
        return (not entry[0],bool(other and sum(a*b for a,b in zip(top,other))>.94))
    return group[:1]+sorted(group[1:12],key=rank)+group[12:]

def packet(db,period):
    result=select(db,period)
    extra=False
    if period=='week':
        paths=[DATA/'trials.sqlite',PRIVATE/'study-bookmarks.sqlite',PRIVATE/'learning-lab.md']
        if WIKI:paths.append(WIKI/'wiki/AI-Wiki-更新日志.md')
        extra=any(p.exists() and p.stat().st_mtime>time.time()-7*86400 for p in paths)
    run=bool(result['items'] or extra)
    save(DATA/('gate-'+period+'.json'),dict(time=now(),windows=result['threads'],
        candidates=sum(map(len,result['items'])),run=run))
    return dict(result,run=True) if run else dict(run=False)


def select(db,period,when=None):
    if period not in ('day','week'):raise ValueError('choose day or week')
    when=when or datetime.now(timezone.utc)
    db.execute('CREATE TABLE IF NOT EXISTS reviewed(period TEXT,fp TEXT,stamp TEXT,PRIMARY KEY(period,fp))')
    db.execute('CREATE TABLE IF NOT EXISTS batch(period TEXT PRIMARY KEY,token TEXT,refs TEXT)')
    last=db.execute('SELECT max(stamp) FROM reviewed WHERE period=?',(period,)).fetchone()[0]
    floor=when-timedelta(days=7 if period=='week' else 1)
    if period=='day' and last:floor=max(when-timedelta(days=7),min(floor,datetime.fromisoformat(last)))
    choices={}
    for ch in ('codex','antigravity'):
        rows=db.execute("""SELECT thread,pos,stamp,body,fingerprint FROM msg
         WHERE channel=? AND role='user' AND quoted=0 AND julianday(stamp) BETWEEN julianday(?) AND julianday(?)
         AND NOT EXISTS (SELECT 1 FROM reviewed WHERE period=? AND fp=fingerprint)
         ORDER BY julianday(stamp) DESC""",(ch,floor.isoformat(),when.isoformat(),period))
        by={}
        for t,pos,stamp,body,fp in rows:
            if len(body)<6 or sensitive.search(body) or skip.search(body):continue
            if re.fullmatch(r'(?:好[的吧]?|行|嗯+|收到|谢谢|继续|确定|可以|知道了|明白了|[，。、！! ]+)+',body):continue
            if re.search(r'\[AESTAS-CHECK\]|^跨端每日联想|^每周按本机时间|不要记录|不要存|不归档|不要复盘|模拟测试|^<|^# ',body):continue
            score=bool(re.search('为什么|理解|学会|反推|不对|不懂|改进|保留|推导|发现|这次|上次|做题|原理|举例|算出|纠正|验证',body))
            by.setdefault(t,[]).append((score,fp,dict(channel=ch,thread=t[:8],pos=pos,stamp=stamp,text=body[:220])))
        choices[ch]=[sorted(a,key=lambda x:-x[0]) for a in by.values()]
        choices[ch].sort(key=lambda a:-a[0][0])
    seen=set();items=[]
    for i in range(3):
        for ch in choices:
            if len(items)>=3 or i>=len(choices[ch]):continue
            group=[]
            for _,fp,item in diverse(db,choices[ch][i]):
                if fp in seen:continue
                seen.add(fp);group.append(item)
                if len(group)==2:break
            if group:items.append(group)
    token=hashlib.sha256(json.dumps([period,sorted(seen)]).encode()).hexdigest()[:20]
    with db:
        db.execute('INSERT OR REPLACE INTO batch VALUES(?,?,?)',(period,token,json.dumps(sorted(seen))))
    return dict(period=period,token=token,threads=len(items),items=items)

def ack(db,period,token):
    with db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute('SELECT refs FROM batch WHERE period=? AND token=?',(period,token)).fetchone()
        if not row:raise ValueError('batch changed or already processed')
        refs=json.loads(row[0])
        db.executemany('INSERT OR IGNORE INTO reviewed VALUES(?,?,?)',
            [(period,fp,datetime.now(timezone.utc).isoformat()) for fp in refs])
        db.execute('DELETE FROM batch WHERE period=?',(period,))
    return len(refs)

if __name__=='__main__':
    db=connect()
    print(json.dumps(ack(db,*sys.argv[2:]) if sys.argv[1]=='ack' else packet(db,*sys.argv[1:]),ensure_ascii=False))
