from app import cli
from memory import DATA,now,save
if __name__=='__main__':
    try:
        result=cli('scheduled')
        save(DATA/'last-run.json',dict(time=now(),result=result))
        if result['scan']['errors'] or (result['sync'].get('error') and any((DATA/n).exists() for n in ('publish-head','approved-head'))):raise SystemExit(2)
    except Exception as e:
        save(DATA/'last-run.json',dict(time=now(),error=type(e).__name__))
        raise
