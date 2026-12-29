from app import cli
from memory import DATA,now,save
if __name__=='__main__':
    try:
        result=cli('daily')
        save(DATA/'last-run.json',dict(time=now(),result=result))
        if result['scan']['errors'] or result['sync'].get('error'):raise SystemExit(2)
    except Exception as e:
        save(DATA/'last-run.json',dict(time=now(),error=type(e).__name__))
        raise
