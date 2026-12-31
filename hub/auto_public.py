"""Opt-in publisher for a user's public checkout. No model calls or private imports."""
import json, os, re, subprocess, sys, tempfile, time
from pathlib import Path
from versions import DATA, ROOT, git, save, now, sha, safe, build
from release import guard

STATE = DATA / 'auto-public.json'
POLICY = DATA / 'public-repo.json'
ALLOWED = re.compile(
    r'(?:companion|skills)/[a-z0-9-]+/(?:SKILL\.md|agents/openai\.yaml|scripts/[a-z0-9_-]+\.py)'
    r'|tests/test_[a-z0-9_]+\.py|hub/(?:[a-z0-9_]+\.py|dashboard\.html|guide\.md)|manifest\.json')
PROTECTED = {'app','release','monitor','auto_public','versions','maintenance','bridge','memory','portable','runtime','live','worker'}
RISK = re.compile(
    r'(?i)(?:[A-Z]:[\\/]|/(?:Users|home)/|\\\\[a-z]+\\|private-reviews|\.env\b|'
    r'仅本机|不得公开|不要上传|不上传|私人笔记|聊天原文|<\|.*?\|>|'
    r'听写记录|学号\s*[:：]|身份证|(?:sk|ghp|gho)[_-][\w-]{10,}|'
    r'(?:https?|ssh)://[^\s/]+@|[A-Za-z0-9_-]{48,}|'
    r'权限变更|新增权限|允许写入|管理员权限|可写权限|无需授权|无需确认|'
    r'\b(?:chmod|sudo|runas|subprocess|os\.system|requests\.|socket\.|eval\(|exec\())')

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def check_path(name):
    require(ALLOWED.fullmatch(name) and Path(name).stem not in PROTECTED, 'scope')

def inspect_change(name, raw, added):
    check_path(name)
    guard(name, raw)
    if name != 'manifest.json':
        require(not RISK.search(added), 'privacy-or-permissions')
    if name.endswith('.py'):
        compile(raw, name, 'exec')
    if name.endswith('/SKILL.md'):
        text = raw.decode('utf-8-sig')
        require(text.startswith('---\n') and '\nname: '+name.split('/')[1]+'\n' in text
                and '\ndescription:' in text, 'metadata')

def stable(previous, key, current, delay):
    return (previous.get('state') == 'waiting' and previous.get('key') == key
            and current - previous['since'] >= delay)

def run(*args, timeout=180):
    exe = Path(sys.executable).with_name('python.exe') if os.name == 'nt' else sys.executable
    result = subprocess.run([str(exe),'-B','-X','utf8',*args],cwd=ROOT,
                            capture_output=True,timeout=timeout,
                            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    require(result.returncode == 0, 'failed-'+args[0])

def paths():
    require(not git('diff','--cached','--name-only'), 'user-index')
    new = list(filter(None,git('ls-files','--others','--exclude-standard','-z').split('\0')))
    require(all(re.fullmatch(r'(?:tests/test_[a-z0-9_]+\.py|(?:companion|skills)/[a-z0-9-]+/(?:SKILL\.md|agents/openai\.yaml))',p) for p in new),'new-files-review')
    require(not git('diff','--diff-filter=ADRTUXB','--name-only'), 'structural-change')
    require(not git('diff','--summary'), 'mode-change')
    return sorted(new + list(filter(None,git('diff','--name-only','-z').split('\0'))))

def snapshot(names):
    items = {}
    for name in names:
        check_path(name)
        raw = safe(ROOT,name).read_bytes().replace(b'\r\n',b'\n')
        diff = git('diff','--no-ext-diff','--no-textconv','-U0','--',name)
        added = '\n'.join(s[1:] for s in diff.splitlines() if s.startswith('+'))
        inspect_change(name,raw,added if diff else raw.decode('utf8'))
        items[name] = sha(raw)
    # Only regenerate the deterministic catalogue when the user did not edit it.
    expected = build()
    if json.loads((ROOT/'manifest.json').read_text('utf8')) != expected:
        require('manifest.json' not in names and any(n.startswith(('skills/','companion/')) for n in names),'manifest-review')
        original = json.loads(git('show','HEAD:manifest.json'))['skills']
        changed = {k for k,v in expected['skills'].items() if original.get(k)!=v}
        require(changed and not original.keys()-expected['skills'].keys(),'manifest-review')
        for k in changed:
            item = expected['skills'][k]
            prefix = item['area']+'/'+k+'/'
            old = original.get(k,{}).get('files',{})
            require(not old.keys()-item['files'].keys() and all(prefix+f in names
                    for f,h in item['files'].items() if h!=old.get(f)),'manifest-review')
        items['manifest.json'] = sha(json.dumps(expected,ensure_ascii=False,indent=2).encode())
    return items

def remote(url):
    require(all(git('remote','get-url',*opt,'--all','origin') == url
                for opt in [(),('--push',)]), 'wrong-origin')
    return git('ls-remote','origin','refs/heads/main').split()[0]

def publish(head,url):
    require(git('rev-parse','HEAD') == head and not git('status','--porcelain'), 'changed')
    require(remote(url) == git('rev-parse',head+'^'), 'remote-changed')
    run('hub/app.py','approve','publish',head)
    run('hub/maintenance.py',timeout=420)
    require(remote(url) == head == git('rev-parse','HEAD'), 'unconfirmed')
    return dict(state='published',head=head)

def tick(policy,previous):
    require('GIT_INDEX_FILE' not in os.environ,'custom-index')
    require(policy['root'] == str(ROOT) and policy['enabled'] is True, 'disabled')
    url = policy['origin']
    require(git('branch','--show-current') == 'main','branch')
    gd = Path(git('rev-parse','--absolute-git-dir'))
    require(not any((gd/x).exists() for x in ['MERGE_HEAD','CHERRY_PICK_HEAD','REVERT_HEAD',
                 'rebase-apply','rebase-merge','index.lock','BISECT_START','sequencer']), 'git-busy')
    if any((DATA/n).exists() for n in ('publish-head','approved-head')):
        return dict(state='queued')
    base = git('rev-parse','HEAD')
    if previous.get('state') == 'prepared' and previous['base'] == base and git('diff','--cached','--name-only'):
        raise ValueError('review-index')
    if previous.get('state') == 'prepared' and previous['base'] != base:
        require(git('rev-parse','HEAD^') == previous['base'] and
                git('rev-parse','HEAD^{tree}') == previous['tree'] and
                git('log','-1','--format=%s') == previous['subject'], 'review-head')
        return publish(base,url)
    names = paths()
    if not names:
        if previous.get('state')=='published' and previous.get('head')==base:
            return previous
        require(base == git('rev-parse','origin/main'),'review-head')
        return dict(state='clean',head=base)
    items = snapshot(names)
    key = sha(json.dumps([base,items],sort_keys=True).encode())
    if not stable(previous,key,time.time(),max(60,policy['delay'])):
        if previous.get('state') == 'waiting' and previous['key'] == key:
            return previous
        return dict(state='waiting',since=time.time(),key=key,count=len(names))
    require(remote(url) == base == git('rev-parse','origin/main'),'remote-changed')
    if 'manifest.json' in items and 'manifest.json' not in names:
        require(paths()==names and snapshot(names)==items,'changed')
        save(ROOT/'manifest.json',build())
        names = paths()
        require(snapshot(names)==items,'changed')
    # Test and inspect an isolated index. Never consume the user's staging area.
    with tempfile.TemporaryDirectory() as tmp:
        os.environ['GIT_INDEX_FILE'] = str(Path(tmp)/'candidate')
        try:
            git('read-tree',base)
            git('add','--',*names)
            tree = git('write-tree')
            git('diff','--cached','--check')
            for name,digest in items.items():
                require(sha(git_blob(tree,name)) == digest,'filtered-file')
            run('hub/app.py','check')
        finally:
            os.environ.pop('GIT_INDEX_FILE',None)
    run('-m','unittest','discover','-s','tests')
    require(paths()==names and snapshot(names)==items and git('rev-parse','HEAD')==base, 'changed')
    subject = 'Update verified public files ('+key[:12]+')'
    record = dict(state='prepared',tree=tree,base=base,subject=subject)
    save(STATE,record)
    require(not git('diff','--cached','--name-only'), 'user-index')
    git('add','--',*names)
    require(git('write-tree') == tree,'changed')
    git('commit','--only','-m',subject,'--',*names)
    require(git('rev-parse','HEAD^{tree}')==tree and git('rev-parse','HEAD^')==base,'changed')
    return publish(git('rev-parse','HEAD'),url)

def git_blob(tree,name):
    return subprocess.check_output(['git','show',tree+':'+name],cwd=ROOT,timeout=15,
                                   creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))

if __name__ == '__main__' and POLICY.exists():
    prior = json.loads(STATE.read_text('utf8')) if STATE.exists() else {}
    try:
        result = tick(json.loads(POLICY.read_text('utf8')),prior)
    except Exception as exc:
        reason = str(exc) if type(exc) is ValueError else type(exc).__name__
        if not re.fullmatch('[a-zA-Z0-9_./-]{1,64}',reason): reason='review'
        result = dict(state='blocked',reason=reason)
        if STATE.exists() and json.loads(STATE.read_text('utf8')).get('state')=='prepared':
            result = dict(json.loads(STATE.read_text('utf8')),reason=reason)
    if result != {k:v for k,v in prior.items() if k!='time'} and result != prior:
        save(STATE,dict(result,time=now()))
    if sys.stdout: print(result)
    if 'reason' in result: sys.exit(1)
