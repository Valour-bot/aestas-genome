import json,re,os,shutil,sqlite3,subprocess,tempfile,time,zipfile
from pathlib import Path,PurePosixPath
from memory import DATA,PRIVATE,CODEX,WIKI,sha,save,now,connect,sensitive
ROOT=Path(__file__).resolve().parents[1]
SKILLS=CODEX/'skills'
BASE=DATA/'installed.json'
AREAS=('companion','skills','experiments','external','learning')
def digest(p):return sha(p.read_bytes().replace(b'\r\n',b'\n')) if p.is_file() else None
def safe(root,name):
    parts=PurePosixPath(name).parts
    if any(x.endswith(('.', ' ')) for x in parts) or not parts or '\\' in name or ':' in name or name.startswith('/') or '..' in parts or '.' in parts:raise ValueError('invalid path')
    p=root.joinpath(*parts)
    if not p.resolve().is_relative_to(root.resolve()) or any(q.is_symlink() for q in (p,*p.parents) if q!=root):raise ValueError('outside root')
    return p
def git(*args,root=ROOT):
    return subprocess.run(['git','-C',str(root),*args],creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),capture_output=True,check=True,text=True,encoding='utf8',timeout=35,env={**os.environ,'GIT_TERMINAL_PROMPT':'0','GCM_INTERACTIVE':'never'}).stdout.strip()

def build(root=ROOT):
    result={}
    for area in AREAS:
        for d in sorted((root/area).glob('*/SKILL.md')):
            name=d.parent.name
            if not re.fullmatch('[a-z0-9-]+',name) or name in result:raise ValueError(name)
            if not re.search('(?m)^name: '+re.escape(name)+' *$',d.read_text('utf-8-sig')):raise ValueError(name)
            files={}
            for f in d.parent.rglob('*'):
                if f.is_dir() or '__pycache__' in f.parts:continue
                rel=f.relative_to(d.parent).as_posix()
                safe(d.parent,rel)
                if f.is_symlink() or f.stat().st_size>500000 or f.suffix not in ('.md','.py','.yaml','.json','.txt') and f.name!='LICENSE':raise ValueError(rel)
                files[rel]=digest(f)
            result[name]={'area':area,'files':files}
    return {'format':1,'skills':result}
def catalog():
    m=json.loads((ROOT/'manifest.json').read_text('utf8'))
    if m!=build():raise ValueError('manifest mismatch; review changes before releasing')
    return m['skills']
def classify(base,local,remote):
    if local==remote:return 'same'
    if not remote or base and not local:return 'conflict'
    if not local and not base:return 'missing'
    if base==local:return 'incoming'
    if base==remote:return 'local'
    return 'conflict'
def status():
    base=json.loads(BASE.read_text('utf8')) if BASE.exists() else {}
    table={}
    for n,item in catalog().items():
        files=item['files'];loc=SKILLS/n
        observed={k:digest(safe(loc,k)) for k in files if safe(loc,k).is_file()}
        extra=[f.relative_to(loc).as_posix() for f in loc.rglob('*') if f.is_file() and '__pycache__' not in f.parts and f.relative_to(loc).as_posix() not in files]
        state=classify(base.get(n),observed,files)
        table[n]=dict(area=item['area'],state=state,extra=len(extra))
    return table
def snapshot(names):
    stamp=time.strftime('%Y%m%d-%H%M%S')+'-'+str(time.time_ns()%1000000)
    folder=DATA/'backups'/stamp
    folder.mkdir(parents=True)
    for n in names:
        src=safe(SKILLS,n)
        if src.exists():shutil.copytree(src,folder/n,ignore=shutil.ignore_patterns('__pycache__','.git'))
    if BASE.is_file():shutil.copyfile(BASE,folder/'installed.json')
    save(folder/'names.json',names)
    return stamp
def install(names):
    table=status();cat=catalog()
    names=names or [k for k,v in table.items() if v['area'] not in ('external','learning')]
    if not all(k in cat for k in names):raise ValueError('unknown skill')
    blocked=[n for n in names if table[n]['state'] in ('conflict','local')]
    if blocked:raise ValueError('kept local edits: '+str(blocked))
    base=json.loads(BASE.read_text('utf8')) if BASE.exists() else {}
    stamp=snapshot(names)
    for n in names:
        item=cat[n]
        for k,h in item['files'].items():
            dst=safe(SKILLS,n+'/'+k);src=ROOT/item['area']/n/k
            if digest(dst)!=h:
                dst.parent.mkdir(parents=True,exist_ok=True)
                tmp=dst.with_name('.'+dst.name+'.stage')
                if tmp.exists() or tmp.is_symlink():raise ValueError('existing stage')
                shutil.copyfile(src,tmp)
                if digest(tmp)!=h:raise ValueError('copy mismatch')
                tmp.replace(dst)
        base[n]=item['files']
    save(BASE,base)
    return stamp
def rollback(stamp):
    if not re.fullmatch(r'\d{8}-\d{6}-\d+',stamp):raise ValueError('backup id required')
    folder=safe(DATA/'backups',stamp)
    names=json.loads((folder/'names.json').read_text('utf8'))
    if not all(n in catalog() for n in names):raise ValueError('unexpected skill')
    rescue=snapshot(names)
    for n in names:
        dst=safe(SKILLS,n)
        if dst.exists():shutil.move(dst,DATA/'backups'/rescue/(n+'.previous'))
        if (folder/n).exists():shutil.copytree(folder/n,dst)
    save(BASE,json.loads((folder/'installed.json').read_text('utf8')) if (folder/'installed.json').exists() else {})
    return rescue

def export_private(path,include_index=False):
    """User-initiated offline package. Contains sensitive data. Never stored in code checkout."""
    if path.resolve().is_relative_to(ROOT):raise ValueError('private exports outside repository only')
    sums={}
    with zipfile.ZipFile(path,'x',8) as z, tempfile.TemporaryDirectory() as tmp:
        def put(name,data):
            sums[name]=sha(data);z.writestr(name,data)
        for root,area in [(PRIVATE,'reviews'),(DATA/'notes','notes')]+([(WIKI,'wiki')] if WIKI and WIKI.is_dir() else []):
            for f in root.rglob('*'):
                if not f.is_file() or f.is_symlink() or not f.resolve().is_relative_to(root.resolve()):continue
                rel=f.relative_to(root)
                if area=='wiki' and (rel.parts[0] not in ('wiki','00 联想树.md') or f.suffix!='.md'):continue
                if f.suffix in ('.md','.json'):put(area+'/'+rel.as_posix(),f.read_bytes())
        if (CODEX/'AGENTS.md').exists():put('profile/AGENTS.md',(CODEX/'AGENTS.md').read_bytes())
        for key,f in [('reviews/study-bookmarks.sqlite',PRIVATE/'study-bookmarks.sqlite'),('memory/trials.sqlite',DATA/'trials.sqlite'),('memory/index.db',DATA/'index.db')]:
            if f.is_file() and (include_index or key!='memory/index.db'):
                tmpfile=Path(tmp)/f.name
                src=sqlite3.connect(f.as_uri()+'?mode=ro',uri=True);dst=sqlite3.connect(tmpfile)
                try:src.backup(dst)
                finally:src.close();dst.close()
                put(key,tmpfile.read_bytes())
        z.writestr('checks.json',json.dumps(sums))
    return len(sums)
def restore_private(path,folder):
    if folder.exists() or folder.resolve().is_relative_to(ROOT):raise ValueError('use a new directory outside repo')
    with zipfile.ZipFile(path) as z:
        if sum(i.file_size for i in z.infolist())>512*1024**2:raise ValueError('archive too large')
        sums=json.loads(z.read('checks.json'))
        if len(z.namelist())!=len(sums)+1:raise ValueError('unexpected files')
        for k,h in sums.items():
            safe(folder,k)
            if not k.startswith(('wiki/','reviews/','memory/','profile/','notes/')) or not k.endswith(('.md','.json','.sqlite','.db')) or sha(z.read(k))!=h:raise ValueError('bad entry')
        folder.mkdir(parents=True)
        for k in sums:
            p=safe(folder,k);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(k))
    return len(sums)


def migrate(path,folder):
    # Create an isolated profile; never overwrite the active one.
    restore_private(path,folder)
    data=folder/'data';home=folder/'codex'
    home.mkdir()
    if (folder/'memory').exists():(folder/'memory').rename(data)
    data.mkdir(exist_ok=True)
    if (folder/'reviews').exists():(folder/'reviews').rename(home/'private-reviews')
    if (folder/'notes').exists():(folder/'notes').rename(data/'notes')
    if (folder/'profile/AGENTS.md').exists():(folder/'profile/AGENTS.md').rename(home/'AGENTS.md')
    if (data/'index.db').exists():
        # Retain migrated evidence even when this machine has different log paths.
        from contextlib import closing
        with closing(sqlite3.connect(data/'index.db')) as db, db:
            db.execute("UPDATE files SET source='snapshot' WHERE source!='snapshot'")
    settings={'hub':str(ROOT)}
    if (folder/'wiki').is_dir():settings['wiki']=str((folder/'wiki').resolve())
    save(data/'settings.json',settings)
    return dict(AESTAS_DATA=str(data.resolve()),CODEX_HOME=str(home.resolve()))

def stage_skill(name,area='experiments'):
    from release import guard
    if not re.fullmatch('[a-z0-9-]+',name) or area not in AREAS:raise ValueError('unknown name or area')
    if git('status','--porcelain'):raise ValueError('start with clean checkout')
    cat=catalog()
    if name in cat:
        area=cat[name]['area']
        if status()[name]['state']=='conflict':raise ValueError('conflict')
    src=safe(SKILLS,name);target=safe(ROOT,area+'/'+name)
    if not (src/'SKILL.md').is_file():raise ValueError('missing skill')
    selected=[]
    for p in src.rglob('*'):
        if not p.is_file():continue
        k=p.relative_to(src).as_posix()
        if k not in ('SKILL.md','LICENSE','agents/openai.yaml') and not (k.startswith('scripts/') and k.endswith('.py')):continue
        if p.is_symlink() or not p.resolve().is_relative_to(src.resolve()):raise ValueError('symlink')
        safe(target,k);guard(k,p.read_bytes());selected.append(k)
    for k in selected:
        dst=target/k;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src/k,dst)
    save(ROOT/'manifest.json',build())
    return {'review':selected,'automatic_upload':False}
