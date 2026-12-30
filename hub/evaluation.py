"""Private matched comparisons. Never infer fatigue or success from the chat clock."""
from datetime import datetime
from memory import sensitive,now

SCHEMA="""CREATE TABLE IF NOT EXISTS sample(
 id TEXT, scenario TEXT, pair_id TEXT, arm TEXT, task TEXT, passed INTEGER,
 seconds INTEGER, effort INTEGER, source TEXT, stamp TEXT,
 PRIMARY KEY(id,task), UNIQUE(id,scenario,pair_id,arm,source));"""

def observe(db,key,scenario,pair,arm,task,result,seconds,effort,source):
    seconds,effort=int(seconds),int(effort)
    if arm not in ('A','B') or source not in ('real','simulation') or result not in ('pass','fail'):
        raise ValueError('A/B, real/simulation, pass/fail required')
    if not (0<seconds<=86400 and 1<=effort<=5):raise ValueError('active seconds and effort 1..5')
    if any(not x.strip() or len(x)>100 or sensitive.search(x) for x in (scenario,pair,task)):
        raise ValueError('short labels required')
    with db:
        db.execute('BEGIN IMMEDIATE')
        if not db.execute("SELECT 1 FROM trial WHERE id=? AND stage IN ('试用','条件采纳')",(key,)).fetchone():
            raise ValueError('activate a trial first')
        db.execute('INSERT INTO sample VALUES(?,?,?,?,?,?,?,?,?,?)',
            (key,scenario.strip(),pair.strip(),arm,task.strip(),int(result=='pass'),seconds,effort,source,now()))
    return report(db,key)

def report(db,key):
    groups={};sim=0
    for row in db.execute('SELECT * FROM sample WHERE id=?',(key,)):
        if row['source']!='real':sim+=1;continue
        groups.setdefault(row['scenario'],{}).setdefault(row['pair_id'],{})[row['arm']]=row
    kinds=[r[0] for r in db.execute('SELECT kind FROM evidence WHERE id=?',(key,))]
    evidence='transfer' in kinds and sum(k in ('transfer','independent') for k in kinds)>=2
    scopes=[]
    for label,pairs in groups.items():
        full=[p for p in pairs.values() if len(p)==2]
        n=len(full)
        delta={k:round(sum(p['B'][k]-p['A'][k] for p in full)/n,3) if n else None
               for k in ('passed','seconds','effort')}
        lost=any(p['B']['passed']<p['A']['passed'] for p in full)
        qualifies=(n>=2 and n==len(pairs) and evidence and 'counter' not in kinds and not lost
                   and all(p['B']['passed'] for p in full) and delta['effort']<=0 and delta['seconds']<=0
                   and (delta['passed']>0 or delta['seconds']<0 or delta['effort']<0))
        scopes.append(dict(scope=label,pairs=n,incomplete=len(pairs)-n,delta=delta,eligible=qualifies))
    stamps=[r[0] for t in ('changes','evidence','sample') for r in db.execute(
        'SELECT max(stamp) FROM '+t+' WHERE id=?'+(" AND source='real'" if t=='sample' else " AND kind!='simulation'" if t=='evidence' else ''),(key,)) if r[0]]
    idle=bool(stamps and (datetime.fromisoformat(now())-datetime.fromisoformat(max(stamps))).days>=60)
    eligible=[s['scope'] for s in scopes if s['eligible']]
    advice='检查反例' if 'counter' in kinds else '建议休眠' if idle else '可条件采纳' if eligible else '继续收集'
    return dict(id=key,scopes=scopes,eligible=eligible,simulations=sim,advice=advice)

def review(db):
    return [report(db,k) for k, in db.execute("SELECT id FROM trial WHERE stage IN ('暂存','试用','条件采纳')")]
