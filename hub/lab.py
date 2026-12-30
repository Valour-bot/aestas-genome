import json,re,sqlite3,uuid
from memory import DATA,PRIVATE,now,sensitive
import evaluation
def trials():
    DATA.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(DATA/'trials.sqlite')
    db.row_factory=sqlite3.Row
    db.executescript("""CREATE TABLE IF NOT EXISTS pending(id TEXT PRIMARY KEY,week TEXT UNIQUE,why TEXT,stop TEXT);
        CREATE TABLE IF NOT EXISTS trial(id TEXT PRIMARY KEY,name TEXT,proposal TEXT,measure TEXT,stage TEXT);
        CREATE TABLE IF NOT EXISTS evidence(id TEXT,task TEXT,kind TEXT,outcome TEXT,stamp TEXT,PRIMARY KEY(id,task));
        CREATE TABLE IF NOT EXISTS changes(id TEXT,was TEXT,stage TEXT,reason TEXT,stamp TEXT);""")
    db.executescript(evaluation.SCHEMA)
    return db
def new(db,name,proposal,measure):
    if any(not s.strip() or len(s)>300 or sensitive.search(s) for s in (name,proposal,measure)):raise ValueError('short non-sensitive text required')
    key='E'+uuid.uuid4().hex[:8]
    with db:db.execute('INSERT INTO trial VALUES(?,?,?,?,?)',(key,name,proposal,measure,'试用'))
    return key
def record(db,key,task,kind,outcome):
    if kind not in ('independent','transfer','counter','simulation','feedback') or not task.strip() or not outcome.strip() or sensitive.search(task+outcome):raise ValueError('invalid evidence')
    with db:
        if not db.execute('SELECT 1 FROM trial WHERE id=?',(key,)).fetchone():raise ValueError('unknown trial')
        db.execute('INSERT INTO evidence VALUES(?,?,?,?,?)',(key,task,kind,outcome,now()))
def decide(db,key,stage,reason):
    if stage not in ('采纳','停用','试用','休眠','条件采纳') or not reason.strip():raise ValueError('decision and reason required')
    with db:
        old=db.execute('SELECT stage FROM trial WHERE id=?',(key,)).fetchone()
        if not old:raise ValueError('unknown trial')
        kinds=[e[0] for e in db.execute('SELECT kind FROM evidence WHERE id=?',(key,))]
        if stage=='条件采纳':
            metrics=evaluation.report(db,key)
            if old[0]!='试用' or metrics['advice']!='可条件采纳' or reason not in metrics['eligible']:
                raise ValueError('supply the exact qualifying scenario')
        if stage=='采纳' and db.execute("SELECT 1 FROM sample WHERE id=? AND source='real'",(key,)).fetchone():
            raise ValueError('paired trials require a scoped decision')
        if stage=='采纳' and old[0]!='试用':raise ValueError('trial must be active')
        if stage=='采纳' and (sum(k in ('independent','transfer') for k in kinds)<2 or 'transfer' not in kinds or 'counter' in kinds):raise ValueError('need independent evidence, transfer and no unresolved counterexample')
        db.execute('UPDATE trial SET stage=? WHERE id=?',(stage,key))
        db.execute('INSERT INTO changes VALUES(?,?,?,?,?)',(key,old[0],stage,reason,now()))
def overview():
    db=trials()
    try:
        rows=queue(db)
    finally:db.close()
    p=PRIVATE/'learning-lab.md'
    if p.is_file():
        for m in re.finditer(r'(?m)^\|\s*(L\d+)\s*\|\s*([^|\n]+)\|\s*(试用|正式|停用)\s*\|',p.read_text('utf8')):
            rows.append(dict(id=m[1],name=m[2].strip(),stage=m[3]))
    return rows


def stage(db,name,proposal,measure,why,stop,*,today=None):
    from datetime import date
    week=(today or date.today()).isoformat()
    day=date.fromisoformat(week).isocalendar()
    week=f'{day.year}-W{day.week:02d}'
    fields=[s.strip() for s in (name,proposal,measure,why,stop)]
    if any(not s or len(s)>240 or sensitive.search(s) for s in fields):raise ValueError('missing or unsafe proposal')
    key='E'+uuid.uuid4().hex[:8]
    with db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM trial WHERE name=? OR proposal=?',fields[:2]).fetchone():raise ValueError('duplicate trial')
        if db.execute('SELECT 1 FROM pending WHERE week=?',(week,)).fetchone():raise ValueError('one proposal per week')
        db.execute('INSERT INTO trial VALUES(?,?,?,?,?)',(key,*fields[:3],'暂存'))
        db.execute('INSERT INTO pending VALUES(?,?,?,?)',(key,week,*fields[3:]))
        db.execute('INSERT INTO changes VALUES(?,?,?,?,?)',(key,'','暂存',fields[3],now()))
    return key

def queue(db):
    return [dict(r) for r in db.execute('''SELECT t.*,(SELECT reason FROM changes c WHERE c.id=t.id ORDER BY c.rowid DESC LIMIT 1) AS decision,p.why,p.stop,p.week,
        (SELECT count(*) FROM evidence e WHERE e.id=t.id AND e.kind IN ('independent','transfer')) AS verified
        FROM trial t LEFT JOIN pending p ON p.id=t.id ORDER BY t.rowid DESC''')]
