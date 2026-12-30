"""No model calls. Observe personal skills, preserve snapshots, enforce public release gates."""
import json,os,subprocess,sys,time,zipfile
from pathlib import Path
from versions import ROOT,SKILLS,DATA,sha,save,now,git
import release

def read(p):return json.loads(p.read_text('utf8')) if p.exists() else {}

def inventory(root,cache=None):
    found={};prior=dict(cache or {})
    if cache is not None:cache.clear()
    if not root.exists():return found
    for d in sorted(root.iterdir()):
        if d.name.startswith('.') or not d.is_dir() or d.is_symlink() or not d.resolve().is_relative_to(root.resolve()):continue
        for p in sorted(d.rglob('*')):
            if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(d.resolve()):continue
            if any(k.startswith('.') or k=='__pycache__' for k in p.relative_to(d).parts):continue
            if p.suffix not in {'.py','.md','.json','.txt','.yaml','.yml','.html','.ps1'} and p.name!='LICENSE':continue
            k=p.relative_to(root).as_posix()
            st=p.stat();key=[st.st_mtime_ns,st.st_size,st.st_ino]
            v=prior[k][-1] if k in prior and prior[k][:-1]==key else sha(p.read_bytes())
            found[k]=v
            if cache is not None:cache[k]=key+[v]
    return found

def scan(root=SKILLS,data=DATA,cache=None):
    data.mkdir(parents=True,exist_ok=True)
    record=data/'watch.json';old=read(record)
    before=old.get('files',{});after=inventory(root,cache)
    changes={k:'deleted' if k not in after else 'added' if k not in before else 'modified'
             for k in set(before)|set(after) if before.get(k)!=after.get(k)}
    if before and not root.is_dir():raise ValueError('skill root unavailable')
    if not changes and old:return {'changed':0}
    stamp=str(time.time_ns());folder=data/'backups'/'watch';folder.mkdir(parents=True,exist_ok=True)
    path=folder/(stamp+'.zip')
    with zipfile.ZipFile(path,'x',8) as z:
        for k,v in after.items():
            raw=(root/k).read_bytes()
            if sha(raw)!=v:raise ValueError('edited during snapshot')
            z.writestr(k,raw)
    with zipfile.ZipFile(path) as z:
        if z.testzip():raise ValueError('snapshot corrupt')
    checks={}
    for n in sorted({k.split('/')[0] for k in changes}):
        d=root/n
        if not d.exists():checks[n]='deleted';continue
        try:
            meta=(d/'SKILL.md').read_text('utf-8-sig').split('---',2)[1]
            if 'name: '+n not in meta or 'description:' not in meta:raise ValueError('metadata')
            for k in after:
                if not k.startswith(n+'/'):continue
                b=(root/k).read_bytes()
                release.guard(k,b)
                if k.endswith('.py'):compile(b,k,'exec')
                if k.endswith('.json'):json.loads(b)
            checks[n]='ok'
        except (SyntaxError,ValueError,IndexError,OSError):checks[n]='review'
    event={'time':now(),'snapshot':stamp,'changes':changes,'checks':checks}
    save(record,{'files':after,'last':event})
    with (data/'watch-history.jsonl').open('a',encoding='utf8') as f:
        f.write(json.dumps(event,ensure_ascii=False)+'\n')
    return {'changed':len(changes),'checks':checks,'snapshot':stamp}

def verify():
    release.audit()
    env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
    subprocess.run([sys.executable,'-B','-m','unittest','discover','-s','tests'],cwd=ROOT,
                   env=env,check=True,timeout=90)
    git('diff','--cached','--check')
    # Include staged content, not just the active files.
    for p in git('diff','--cached','--name-only','--diff-filter=ACMR','-z').split('\0'):
        if p:
            data=subprocess.check_output(['git','show',':'+p],cwd=ROOT)
            release.guard(p,data)

def enqueue(commit):
    if git('rev-parse','HEAD')!=commit or git('branch','--show-current')!='main' or git('status','--porcelain'):
        raise ValueError('require a clean main branch and exact HEAD')
    if git('rev-parse','HEAD^')!=git('rev-parse','origin/main') or len(git('rev-list','--parents','-n','1',commit).split())!=2:
        raise ValueError('only one linear publish at a time')
    release.audit()
    pending=DATA/'publish-head'
    if pending.exists() and pending.read_text().strip()!=commit:raise ValueError('prior queue needs review')
    temp=DATA/'publish-head.tmp';temp.write_text(commit);temp.replace(pending)

def after_commit():
    head=git('rev-parse','HEAD')
    subject=git('log','-1','--format=%B')
    approved='Aestas-Public: yes' in subject.splitlines()
    state='review'
    if approved:
        enqueue(head);state='queued'
    save(DATA/'commit-status.json',dict(head=head,state=state,time=now()))

def tick():
    from app import dashboard,SETTINGS
    info=scan()
    if (DATA/'portable.json').exists():
        try:
            import portable
            info['portable']=portable.update()
        except Exception as exc:
            info['portable']={'error':type(exc).__name__}
    waiting=any((DATA/k).exists() for k in ('publish-head','approved-head'))
    if waiting:info['sync']=release.daily()
    if info['changed'] or waiting or info.get('portable',{}).get('changed') or not (DATA/'watch-run.json').exists():
        save(DATA/'watch-run.json',dict(time=now(),**info))
    if waiting or info['changed'] or (DATA/'commit-status.json').exists() or info.get('portable',{}).get('changed'):
        dashboard(SETTINGS.get('page',DATA/'dashboard.html'))
        (DATA/'commit-status.json').unlink(missing_ok=True)
    return info

def install_hooks():
    if git('config','--list').lower().find('core.hookspath=')>=0:raise ValueError('custom hooksPath present')
    h=Path(git('rev-parse','--absolute-git-dir'))/'hooks';h.mkdir(exist_ok=True)
    for n in ('pre-commit','post-commit'):
        if (h/n).exists() and '# Aestas managed\n' not in (h/n).read_text():raise ValueError('existing hook')
    import shlex
    for n in ('pre-commit','post-commit'):
        path=h/n
        cmd=shlex.quote(Path(sys.executable).as_posix())+' -B -X utf8 hub/monitor.py '+n
        path.write_bytes(('#!/bin/sh\n# Aestas managed\nexec '+cmd+'\n').encode());path.chmod(0o755)

if __name__=='__main__':
    DATA.mkdir(parents=True,exist_ok=True)
    fn={'pre-commit':verify,'post-commit':after_commit,'install-hooks':install_hooks,'scan':scan,'tick':tick}[sys.argv[1]]
    try:
        result=fn()
        if sys.stdout:print(result)
    except Exception as exc:
        save(DATA/'monitor-error.json',dict(time=now(),error=type(exc).__name__,command=sys.argv[1]))
        raise
