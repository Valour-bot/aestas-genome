"""Coalesce local maintenance, track actual events and retry reviewed jobs."""
import os,time,threading
from datetime import date
from memory import DATA,PRIVATE,now,save,SETTINGS
from versions import ROOT
from monitor import read
import release,monitor,portable,retrieval
from worker import Worker

def stamp(p):
    try:return p.stat().st_mtime_ns
    except FileNotFoundError:return 0

def signals():
    return tuple(stamp(p) for p in (
        PRIVATE/'study-bookmarks.sqlite',PRIVATE/'learning-lab.md',DATA/'trials.sqlite',DATA/'gate-day.json',DATA/'gate-week.json',
        DATA/'sync.json',DATA/'watch.json',DATA/'portable.json',DATA/'vectors.json',
        DATA/'commit-status.json',DATA/'publish-head',DATA/'approved-head',
        ROOT/'manifest.json',ROOT/'hub/dashboard.html'))

def pending():
    return tuple(stamp(DATA/n) for n in ('publish-head','approved-head'))

def retry_delay(failures):
    return min(3600,60*2**min(6,max(0,failures-1)))

def resources(worker):
    try:
        import psutil
        me=psutil.Process()
        rss=me.memory_info().rss
        other=psutil.Process(worker.proc.pid).memory_info().rss if worker.active() else 0
        return dict(main_mb=round(rss/1048576,1),model_mb=round(other/1048576,1))
    except Exception:return dict(main_mb=None,model_mb=None)

class Runtime:
    def __init__(self):
        self.worker=Worker()
        self.cache={}
        self.last_cpu=time.process_time()
        self.last_wall=time.monotonic()
        self.flags=signals()
        self.dirty=True
        self.last_render=0
        self.stats=read(DATA/'resources.json')
        self.day()
        self.active=False
        self.thread=None
        self.retry=read(DATA/'retry.json')
        self.page=SETTINGS.get('page') or DATA/'dashboard.html'

    def day(self):
        day=str(date.today())
        if self.stats.get('day')!=day:
            self.stats=dict(day=day,batches=0,files=0,skipped=0,encoded=0,
                            idle_batches=0,renders=0,starts=0,failures=0,retries=0)
            self.dirty=True

    def sync(self):
        if self.thread and self.thread.is_alive():return
        key=pending()
        if not any(key):
            if self.retry:
                self.retry={}
                (DATA/'retry.json').unlink(missing_ok=True)
                self.dirty=True
            return
        if tuple(self.retry.get('key',[]))!=key:self.retry=dict(key=key,attempts=0,due=time.time()+45)
        if self.retry['due']>time.time():return
        def send():
            try:state=release.daily()['sync']
            except Exception as e:state=type(e).__name__
            n=self.retry['attempts']+1
            self.retry=dict(key=key,state=state,attempts=n,due=time.time()+retry_delay(n))
            save(DATA/'retry.json',self.retry)
        self.stats['retries']+=1
        self.thread=threading.Thread(target=send,daemon=True)
        self.thread.start()

    def index(self,db,stats,info):
        retrieval.setup(db)
        more=db.execute('SELECT 1 FROM msg WHERE NOT EXISTS (SELECT 1 FROM vec WHERE fp=fingerprint) LIMIT 1').fetchone()
        if more:
            before=self.worker.starts
            result=self.worker.call('index')
            self.stats['starts']+=self.worker.starts-before
            self.stats['encoded']+=result['texts'] if result['state']=='ready' else 0
            info.update(texts=result['texts'],state=result['state'])
            save(DATA/'vectors.json',result)
            self.dirty=True
        elif stats['removed'] or stats['updated']:
            with db:
                deleted=db.execute('DELETE FROM vec WHERE fp NOT IN (SELECT fingerprint FROM msg)').rowcount
            if deleted:
                old=read(DATA/'vectors.json')
                old.update(chunks=db.execute('SELECT count(*) FROM vec').fetchone()[0],time=now(),texts=0)
                save(DATA/'vectors.json',old)
                self.dirty=True
            else:self.stats['idle_batches']+=1

    def skills(self,force=False):
        if force:self.cache.clear()
        changed=monitor.scan(cache=self.cache)['changed']
        if changed or force:
            status=portable.update()
            old=read(DATA/'watch-run.json').get('portable',{})
            if changed or status.get('changed') or status.get('conflicts')!=old.get('conflicts') or old.get('error'):
                save(DATA/'watch-run.json',dict(time=now(),changed=changed,portable=status))
                self.dirty=True
        return changed

    def finish(self,info=None):
        self.day()
        self.sync()
        active=self.worker.active()
        current=signals()
        if current!=self.flags or active!=self.active:self.dirty=True
        self.flags=current
        self.active=active
        if info:
            self.stats['batches']+=1
            self.stats['files']+=info.get('updated',0)
            self.stats['skipped']+=info.get('skipped',0)
            if info.get('error') or info.get('errors'):
                self.stats['failures']+=1
                self.stats['last_error']=dict(time=now(),reason=info.get('error','index'))
                self.dirty=True
            save(DATA/'live.json',info)
        wall=time.monotonic()
        draw=self.dirty and (not self.last_render or wall-self.last_render>=60)
        if not info and not draw:return
        cpu=time.process_time()
        duration=wall-self.last_wall
        if duration>=1:
            self.stats['cpu']=round(100*(cpu-self.last_cpu)/duration/(os.cpu_count() or 1),3)
            self.stats['span']=round(duration,1)
            self.last_cpu=cpu;self.last_wall=wall
        self.stats.update(**resources(self.worker),time=now(),model=active,retry=self.retry)
        if draw:self.stats['renders']+=1
        save(DATA/'resources.json',self.stats)
        if draw:
            from app import dashboard
            try:dashboard(self.page)
            except Exception as exc:
                self.stats['renders']-=1
                self.stats['failures']+=1
                self.stats['last_error']=dict(time=now(),reason=type(exc).__name__)
                save(DATA/'resources.json',self.stats)
                self.last_render=wall
                return
            (DATA/'commit-status.json').unlink(missing_ok=True)
            self.dirty=False
            self.flags=signals()
            self.last_render=wall
