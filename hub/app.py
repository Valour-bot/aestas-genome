import sys,os,json,subprocess,re,shutil
from pathlib import Path
from datetime import datetime
from memory import SETTINGS,DATA,PRIVATE,WIKI,CODEX,connect,search,forget,refresh,bookmarks,counts,save,roots
from versions import ROOT,BASE,SKILLS,git,catalog,status,install,rollback,build,export_private,restore_private,migrate,stage_skill
from lab import trials,overview,new,record,decide
from release import daily,audit
from shelf import dashboard_items,handle
from lab import stage,queue
import retrieval,monitor,evaluation

def read(p):
    return json.loads(p.read_text('utf8')) if p.exists() else {}
def recent_log():
    cache=DATA/'history.json'
    try:
        base=ROOT/'.git'
        head=(base/'HEAD').read_text().strip()
        if head.startswith('ref: '):
            ref=base/head[5:]
            head=ref.read_text().strip() if ref.exists() else str((base/'packed-refs').stat().st_mtime_ns)+head
        prior=read(cache)
        if head==prior.get('head'):return prior['log']
        log=git('log','-4','--format=%h %s').splitlines()
        save(cache,dict(head=head,log=log))
        return log
    except (OSError,subprocess.SubprocessError):return []

def dashboard(out):
    table=status()
    skills=[]
    for n,v in table.items():
        text=(ROOT/v['area']/n/'SKILL.md').read_text('utf-8-sig')
        skills.append(dict(**v,name=n,desc=text.split('description:',1)[1].splitlines()[0].strip(),body=text.split('---',2)[2].strip()))
    log=recent_log()
    sync=read(DATA/'sync.json'); info=read(DATA/'refresh.json')
    db=connect()
    data=dict(installed=sum(1 for p in SKILLS.glob('*/SKILL.md') if not p.parent.name.startswith('.')),skills=skills,lab=overview(),counts=counts(db),book=dashboard_items(db),time=datetime.now().strftime('%Y-%m-%d %H:%M'),log=log,cmd='python "'+str(ROOT/'hub/app.py')+'"',
      syncText={'aligned':'GitHub 主分支与本地仓库一致。','review':'远端版本有差异，等待核对。','updated':'已安装核准版本。','published':'已发布。','offline or blocked':'远端检查未完成。'}.get(sync.get('sync'),''),details=json.dumps(sync,ensure_ascii=False),
      report='最近一次扫描 · 更新 {} 个文件，跳过未变 {} 个，异常 {} 个。'.format(info.get('updated',0),info.get('unchanged',0),len(info.get('errors',[]))))
    if sync.get('time'):data['syncText']+=' 上次核对 '+sync['time'][:10]+'。'
    data.update(gates=[read(DATA/('gate-'+k+'.json')) for k in ('day','week')],resources=read(DATA/'resources.json'),live=read(DATA/"live.json"),watch=read(DATA/'watch.json').get('last',{}),run=read(DATA/'watch-run.json'),
        error=read(DATA/'monitor-error.json'),queued=[k for k in ('publish-head','approved-head') if (DATA/k).exists()],
        vectors=read(DATA/'vectors.json'),bench=read(DATA/'benchmark.json'),comparisons=evaluation.review(trials()))
    db.close()
    html=(ROOT/'hub/dashboard.html').read_text('utf8').replace('__PAYLOAD__',json.dumps(data,ensure_ascii=False).replace('<',r'\u003c'))
    out=Path(out)
    if out.resolve().is_relative_to(ROOT):raise ValueError('dashboard must be outside checkout')
    out.parent.mkdir(parents=True,exist_ok=True)
    temp=out.with_suffix('.'+str(os.getpid())+'.tmp');temp.write_text(html,encoding='utf8');temp.replace(out)
    return str(out)
def scan():
    db=connect()
    try:
        info=refresh(db)
        info["vectors"]=retrieval.index(db)
        save(DATA/'refresh.json',info)
        return info
    finally:db.close()
def cli(cmd='status',*args):
    DATA.mkdir(parents=True,exist_ok=True)
    if cmd=='bookmarks':return handle(connect(),*args)
    if cmd=='lab-stage':return stage(trials(),*args)
    if cmd=='lab-queue':return queue(trials())
    if cmd=='status':return dict(skills=status(),sync=read(DATA/'sync.json'),sources=counts(connect()))
    if cmd=='refresh':return scan()
    if cmd in ('daily','scheduled'):
        sync=daily() if cmd=='daily' or any((DATA/k).exists() for k in ('publish-head','approved-head')) else read(DATA/'sync.json')
        stats=scan()
        stats['skills']=monitor.scan()
        stats['review']=evaluation.review(trials())
        out=dashboard(os.getenv('AESTAS_PAGE') or SETTINGS.get('page') or DATA/'dashboard.html')
        return dict(scan=stats,sync=sync,page=out)
    if cmd=='render':return dashboard(os.getenv('AESTAS_PAGE') or SETTINGS.get('page') or DATA/'dashboard.html')
    if cmd=='dashboard':return dashboard(args[0] if args else DATA/'dashboard.html')
    if cmd=='model-setup':retrieval.download();return retrieval.index(connect())
    if cmd=='index':return retrieval.index(connect())
    if cmd=='lab-sample':return evaluation.observe(trials(),*args)
    if cmd=='lab-compare':return evaluation.report(trials(),*args) if args else evaluation.review(trials())
    if cmd in ('search','search-exact','search-terms'):
        sources=list(args[1:]) or sorted(set(x[0] for x in roots()))
        if cmd=='search-exact':return search(connect(),args[0],sources,5,'any')
        return retrieval.find(connect(),args[0],sources,mode='lexical' if cmd=='search-terms' else 'hybrid')
    if cmd=='forget':return forget(connect(),*args)
    if cmd=='install':return install(list(args))
    if cmd=='rollback':return rollback(*args)
    if cmd=='export':return export_private(Path(args[0]),'--include-index' in args)
    if cmd=='migrate':return migrate(Path(args[0]),Path(args[1]))
    if cmd=='stage-skill':return stage_skill(*args)
    if cmd=='restore':return restore_private(Path(args[0]),Path(args[1]))
    if cmd=='manifest':save(ROOT/'manifest.json',build());return 'regenerated'
    if cmd=='check':audit();return 'pass'
    if cmd=='approve':
        action,commit=args
        if action not in ('publish','update') or not re.fullmatch('[0-9a-f]{40}',commit):raise ValueError('use publish/update and the full reviewed commit')
        if commit!=git('rev-parse','HEAD' if action=='publish' else 'origin/main'):raise ValueError('head changed')
        if action=='publish':monitor.enqueue(commit)
        else:(DATA/'approved-head').write_text(commit)
        return action
    if cmd=='lab-list':return overview()
    if cmd=='lab-new':return new(trials(),*args)
    if cmd=='lab-record':return record(trials(),*args)
    if cmd=='lab-decide':return decide(trials(),*args)
    if cmd=='lab-history':
        db=trials()
        return {t:[dict(x) for x in db.execute('SELECT * FROM '+t)] for t in ['trial','evidence','changes','sample']}
    if cmd=='lab-propose':
        key=args[0];db=trials()
        row=db.execute("SELECT * FROM trial WHERE id=? AND stage='采纳'",(key,)).fetchone()
        if not row:raise ValueError('no adopted trial')
        p=DATA/'proposals'/(key+'.json');save(p,dict(row));return str(p)
    raise ValueError('unknown command')
if __name__=='__main__':
    print(json.dumps(cli(*sys.argv[1:]),ensure_ascii=False,indent=2))
