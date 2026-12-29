import json,re,sqlite3,uuid
from memory import DATA,PRIVATE,now,sensitive
def trials():
    DATA.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(DATA/'trials.sqlite')
    db.row_factory=sqlite3.Row
    db.executescript("""CREATE TABLE IF NOT EXISTS trial(id TEXT PRIMARY KEY,name TEXT,proposal TEXT,measure TEXT,stage TEXT);
        CREATE TABLE IF NOT EXISTS evidence(id TEXT,task TEXT,kind TEXT,outcome TEXT,stamp TEXT,PRIMARY KEY(id,task));
        CREATE TABLE IF NOT EXISTS changes(id TEXT,was TEXT,stage TEXT,reason TEXT,stamp TEXT);""")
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
    if stage not in ('采纳','停用','试用') or not reason.strip():raise ValueError('decision and reason required')
    with db:
        old=db.execute('SELECT stage FROM trial WHERE id=?',(key,)).fetchone()
        if not old:raise ValueError('unknown trial')
        kinds=[e[0] for e in db.execute('SELECT kind FROM evidence WHERE id=?',(key,))]
        if stage=='采纳' and (sum(k in ('independent','transfer') for k in kinds)<2 or 'transfer' not in kinds or 'counter' in kinds):raise ValueError('need independent evidence, transfer and no unresolved counterexample')
        db.execute('UPDATE trial SET stage=? WHERE id=?',(stage,key))
        db.execute('INSERT INTO changes VALUES(?,?,?,?,?)',(key,old[0],stage,reason,now()))
def overview():
    db=trials()
    try:
        rows=[dict(r) for r in db.execute('SELECT id,name,stage,proposal,measure FROM trial')]
    finally:db.close()
    p=PRIVATE/'learning-lab.md'
    if p.is_file():
        for m in re.finditer(r'(?m)^\|\s*(L\d+)\s*\|\s*([^|\n]+)\|\s*(试用|正式|停用)\s*\|',p.read_text('utf8')):
            rows.append(dict(id=m[1],name=m[2].strip(),stage=m[3]))
    return rows
