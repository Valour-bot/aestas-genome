from pathlib import Path
from datetime import date, timedelta
import json, sqlite3, sys, os

def run(db, action, *args, today=None):
    day = today or date.today()
    stamp = day.isoformat()
    with db:
        db.row_factory = sqlite3.Row
        db.execute("CREATE TABLE IF NOT EXISTS items (id INTEGER PRIMARY KEY AUTOINCREMENT, topic TEXT, question TEXT, source TEXT, saved TEXT, due TEXT, state TEXT, UNIQUE(topic,question))")
        if action == "add":
            topic, question, source = (x.strip() for x in args)
            if not all((topic,question,source)): raise ValueError("empty field")
            db.execute("INSERT OR IGNORE INTO items(topic,question,source,saved,due,state) VALUES(?,?,?,?,?,?)",(topic,question,source,stamp,str(day+timedelta(days=1)),"open"))
            return [dict(db.execute("SELECT * FROM items WHERE topic=? AND question=?",(topic,question)).fetchone())]
        if action in ("list","due"):
            condition = "state in ('open','shown')" if action=="list" else "state='open' AND due<=?"
            return [dict(x) for x in db.execute("SELECT * FROM items WHERE "+condition+" ORDER BY due,id", () if action=="list" else (stamp,))]
        key=int(args[0])
        if action=="forget":
            db.execute("DELETE FROM items WHERE id=?",(key,))
            return []
        if action=="later":
            db.execute("UPDATE items SET state='open',due=? WHERE id=?",(str(day+timedelta(days=1)),key))
        elif action=="remind":
            if not db.execute("UPDATE items SET state='shown' WHERE id=? AND state='open' AND due<=?",(key,stamp)).rowcount: return []
        elif action in ("mute","done","someday"):
            db.execute("UPDATE items SET state=? WHERE id=?",(action,key))
        else: raise ValueError(action)
        return [dict(x) for x in db.execute("SELECT * FROM items WHERE id=?",(key,))]

if __name__=="__main__":
    folder=Path(os.getenv("CODEX_HOME",Path.home()/".codex"))/"private-reviews"
    folder.mkdir(parents=True,exist_ok=True)
    print(json.dumps(run(sqlite3.connect(folder/"study-bookmarks.sqlite"),*sys.argv[1:]),ensure_ascii=False))
