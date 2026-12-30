"""Windows event listener. No cloud calls; backup scans catch missed notifications."""
import ctypes,threading,queue,time,os,sys
from pathlib import Path
from memory import DATA,now,save,roots,refresh,connect
from versions import SKILLS
import retrieval,portable,monitor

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
    db=connect()
    while True:
        kinds,start=batch(events,deadline)
        info=dict(time=now(),events=sorted(kinds),pid=os.getpid())
        try:
            if 'check' in kinds:
                deadline=time.monotonic()+600
                dirs=[(p,ch) for ch,p,_ in roots() if ch in ('codex','antigravity')]+[(SKILLS,'skills')]
                for p,ch in dirs:
                    if p.is_dir() and (p not in threads or not threads[p].is_alive()):
                        t=threading.Thread(target=listen,args=(p,ch,events),daemon=True)
                        t.start();threads[p]=t
            if 'skills' in kinds:
                info['changed']=monitor.scan()['changed']
                info['portable']=portable.update()
            if kinds-{'skills'}:
                stats=refresh(db,channels={"codex","antigravity"})
                info.update(updated=stats['updated'],removed=stats['removed'],errors=len(stats['errors']))
                if stats['errors'] and 'retry' not in kinds:events.put(('retry',time.monotonic()))
                if stats['updated'] or stats['removed'] or 'check' in kinds:
                    v=retrieval.index(db,False)
                    if v['texts'] or stats['removed']:save(DATA/'vectors.json',v)
                    info.update(texts=v['texts'],state=v['state'])
        except Exception as e:info['error']=type(e).__name__
        info.update(watching=[ch for p,ch in dirs if p in threads and threads[p].is_alive()],
                    seconds=round(max(0,time.monotonic()-start),3),finished=now())
        save(DATA/'live.json',info)

if __name__=='__main__':run()
