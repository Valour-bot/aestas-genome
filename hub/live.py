"""Windows event listener. Local indexing; only approved release jobs contact the remote."""
import ctypes,threading,queue,time,os
from memory import now,roots,refresh,connect
from versions import SKILLS
from runtime import Runtime

def listen(folder,kind,events):
    from ctypes import wintypes as w
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    first=k.FindFirstChangeNotificationW
    first.restype=w.HANDLE;first.argtypes=[w.LPCWSTR,w.BOOL,w.DWORD]
    k.WaitForSingleObject.argtypes=[w.HANDLE,w.DWORD]
    k.FindNextChangeNotification.argtypes=[w.HANDLE]
    k.FindCloseChangeNotification.argtypes=[w.HANDLE]
    handle=first(str(folder),True,1|2|8|16)
    if handle in (None,ctypes.c_void_p(-1).value):raise ctypes.WinError(ctypes.get_last_error())
    try:
        while k.WaitForSingleObject(handle,0xffffffff)==0:
            if not k.FindNextChangeNotification(handle):break
            events.put((kind,time.monotonic()))
    finally:k.FindCloseChangeNotification(handle)

def batch(events,until,quiet=5,maximum=14):
    try:kind,start=events.get(timeout=max(0,until-time.monotonic()))
    except queue.Empty:return {'check'},time.monotonic()
    kinds={kind};last=start
    while True:
        left=min(start+maximum,last+quiet,until)-time.monotonic()
        if left<=0:break
        try:kind,last=events.get(timeout=left)
        except queue.Empty:break
        kinds.add(kind)
    if time.monotonic()>=until:kinds.add('check')
    return kinds,start

def run():
    events=queue.Queue();threads={};dirs=[];deadline=0
    db=connect();runtime=Runtime()
    while True:
        kinds,start=batch(events,min(deadline,time.monotonic()+60))
        if 'check' in kinds and time.monotonic()<deadline:kinds.discard('check')
        if not kinds:
            runtime.finish()
            continue
        info=dict(time=now(),events=sorted(kinds),pid=os.getpid())
        try:
            if 'check' in kinds:
                deadline=time.monotonic()+3600
                dirs=[(p,ch) for ch,p,_ in roots() if ch in ('codex','antigravity')]+[(SKILLS,'skills')]
                for p,ch in dirs:
                    if p.is_dir() and (p not in threads or not threads[p].is_alive()):
                        t=threading.Thread(target=listen,args=(p,ch,events),daemon=True)
                        t.start();threads[p]=t
            if kinds & {'skills','check'}:
                info['changed']=runtime.skills('check' in kinds)
            if kinds-{'skills'}:
                channels={'codex','antigravity'} if kinds & {'retry','check'} else kinds & {'codex','antigravity'}
                stats=refresh(db,channels=channels)
                info.update(updated=stats['updated'],removed=stats['removed'],errors=len(stats['errors']),skipped=stats['unchanged'])
                if stats['errors'] and 'retry' not in kinds:events.put(('retry',time.monotonic()))
                if stats['updated'] or stats['removed'] or 'check' in kinds:
                    runtime.index(db,stats,info)
                else:runtime.stats['idle_batches']+=1
        except Exception as e:info['error']=type(e).__name__
        info.update(watching=[ch for p,ch in dirs if p in threads and threads[p].is_alive()],
                    seconds=round(max(0,time.monotonic()-start),3),finished=now())
        runtime.finish(info)

if __name__=='__main__':run()
