"""Local model process with an idle lifetime. No shell, network or open port."""
import sys,subprocess,threading,queue,json,os
from pathlib import Path

class Worker:
    def __init__(self,idle=900):
        self.idle=idle
        self.proc=None
        self.lock=threading.Lock()
        self.starts=0

    def active(self):
        return self.proc is not None and self.proc.poll() is None

    def close(self):
        p=self.proc
        if p is None:return
        self.proc=None
        if p.poll() is None:p.terminate()
        p.wait(timeout=5)
        p.stdin.close()
        p.stdout.close()

    def call(self,op,*args):
        with self.lock:
            for attempt in range(2):
                if not self.active():
                    self.close()
                    exe=Path(sys.executable)
                    if exe.name.lower()=='pythonw.exe':exe=exe.with_name('python.exe')
                    self.proc=subprocess.Popen([str(exe),'-B','-X','utf8',str(Path(__file__).resolve()),str(self.idle)],
                        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                    self.starts+=1
                try:
                    self.proc.stdin.write((json.dumps([op,*args])+'\n').encode())
                    self.proc.stdin.flush()
                    answer=queue.Queue()
                    threading.Thread(target=lambda stream:answer.put(stream.readline()),
                                     args=(self.proc.stdout,),daemon=True).start()
                    try:line=answer.get(timeout=120 if op=='index' else 12)
                    except queue.Empty:
                        self.close()
                        raise RuntimeError('model timeout')
                    if not line:raise EOFError()
                    reply=json.loads(line)
                    if 'error' in reply:raise RuntimeError(reply['error'])
                    return reply['result']
                except (EOFError,OSError):
                    self.close()
                    if attempt:raise

def serve(idle):
    import memory,retrieval
    try:retrieval.encoder()
    except Exception:pass
    pending=queue.Queue()
    def reader():
        for line in sys.stdin.buffer:pending.put(line)
        pending.put(None)
    threading.Thread(target=reader,daemon=True).start()
    while True:
        try:line=pending.get(timeout=idle)
        except queue.Empty:return
        if line is None:return
        try:
            cmd,*args=json.loads(line)
            db=memory.connect()
            try:
                if cmd=='index':result=retrieval.index(db,False)
                elif cmd=='search':result=retrieval.find(db,*args)
                else:raise ValueError('bad request')
            finally:db.close()
            reply={'result':result}
        except Exception as e:reply={'error':type(e).__name__}
        print(json.dumps(reply),flush=True)

if __name__=='__main__':
    serve(float(sys.argv[1]))
    # The daemon reader may still be blocked on a pipe at idle expiry.
    os._exit(0)
