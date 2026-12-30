"""Sync approved skill releases. No personal files are staged."""
import time,re,os,shutil,json,subprocess,tempfile
from versions import ROOT,git,build,catalog,install,status,DATA,save,sha,now,digest
from memory import sensitive
def guard(path,data):
    if re.search(r'(?i)(?:^|/)(?:\.env|\.git/|private-reviews|sessions/|AGENTS\.md|raw/|\.codex/)|\.(?:jsonl|sqlite3?|db|pem|key|log|zip|html\.bak)$',path):raise ValueError('private path '+path)
    if len(data)>600000 or b'\0' in data:raise ValueError('non-source file '+path)
    text=data.decode('utf8').replace('/Users/you/proj','SAMPLE_PATH')
    if sensitive.search(text) or re.search(r'(?i)[a-z]:[\\/](?:users|documents and settings)[\\/]|/hom[e]/[^/\s]+/|/User[s]/[^/\s]+/|<USER[_]REQUEST>|"role"\s*:\s*"user"\s*,\s*"content"\s*:\s*"(?!SAMPLE)',text):raise ValueError('possible private data '+path)
def audit(root=ROOT):
    for name in git('ls-files','-z',root=root).split('\0'):
        if name:guard(name,(root/name).read_bytes())
    catalog()
    if git('ls-files','--others','--exclude-standard'):raise ValueError('untracked content')
    if git('diff','--name-only'):raise ValueError('unstaged changes')
def network(*args):
    # Only exact, idempotent ref operations. Never force or relax transport verification.
    for attempt in range(3):
        try:return git(*args)
        except (subprocess.CalledProcessError,subprocess.TimeoutExpired):
            if attempt==2:raise
            time.sleep(2**attempt)

def daily():
    # Serialize watcher retries and explicit or scheduled maintenance.
    if os.name!='nt':return _daily()
    import msvcrt
    with (DATA/'sync.lock').open('a+b') as lock:
        lock.seek(0)
        try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:return dict(sync='busy',time=now())
        try:return _daily()
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)

def _daily():
    out={'time':now(),'outgoing':[],'unknown':[],'conflicts':[]}
    table=status()
    from versions import SKILLS
    out['unknown']=[p.name for p in SKILLS.glob('*') if p.is_dir() and not p.name.startswith('.') and p.name not in table]
    out['outgoing']=[n for n,v in table.items() if v['state'] in ('local','conflict')]
    out['unmanaged_files']=sum(v['extra'] for v in table.values())
    try:
        network('fetch','--quiet','origin','refs/heads/main:refs/remotes/origin/main')
        head=git('rev-parse','HEAD'); remote=git('rev-parse','origin/main')
        out.update(head=head[:8],remote=remote[:8])
        if head==remote:out['sync']='aligned'
        else:
            diff=git('diff','--name-only',head,remote).splitlines()
            out['conflicts']=[n for n in out['outgoing'] if any('/'+n+'/' in p for p in diff)]
            out['sync']='review'
            # An approved, clean, skill-only fast-forward can be installed unattended.
            approval=DATA/'approved-head'
            if not out['conflicts'] and not git('status','--porcelain') and approval.exists() and approval.read_text().strip()==remote:
                git('merge','--ff-only',remote)
                audit()
                names=[n for n,v in status().items() if v['state']=='incoming']
                if names:out['backup']=install(names)
                out['sync']='updated';approval.unlink()
        queue=DATA/'publish-head'
        if queue.exists() and queue.read_text().strip()==head==remote:queue.unlink()
        if queue.exists() and queue.read_text().strip()==head and head!=remote and git('rev-parse','HEAD^')==remote and not git('status','--porcelain'):
            audit();network('push','origin',head+':refs/heads/main')
            if network('ls-remote','origin','refs/heads/main').split()[0]==head:
                queue.unlink();out['sync']='published';out['remote']=head[:8]
    except (subprocess.SubprocessError,OSError,ValueError) as exc:
        out['sync']='offline or blocked';out['error']=type(exc).__name__
    save(DATA/'sync.json',out)
    return out
