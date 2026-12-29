"""Read-only checks. Exits nonzero on missing or inconsistent evidence."""
from __future__ import annotations
import argparse, hashlib, json, re, sys
from pathlib import Path
from typing import Literal, TypedDict

class Run(TypedDict):
    exit_code: int
    output: str
    sha256: str
    state: Literal["enabled","executed","verified"]

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def verify(record:Path):
    r: Run=json.loads(record.read_text(encoding='utf-8-sig'))
    need(isinstance(r,dict) and r.get("state") in ("executed","verified"),"启用不能证明已运行")
    need(type(r.get("exit_code")) is int and r["exit_code"]==0,"缺成功退出码")
    base=record.resolve().parent
    f=(base/r["output"]).resolve()
    need(f.is_relative_to(base) and f!=record.resolve(),"输出越界或指向记录自己")
    need(f.is_file() and f.stat().st_size and sha(f)==r["sha256"],"输出缺失、空白或摘要不符")

def lint(home):
    import yaml
    ds=[d for d in (home/'skills').iterdir() if d.is_dir() and not d.name.startswith('.')]
    need(ds,"未找到技能")
    for d in ds:
        text=(d/'SKILL.md').read_text(encoding='utf-8-sig')
        head,meta,body=text.split('---',2)
        data=yaml.safe_load(meta)
        need(not head.strip() and data['name']==d.name and re.fullmatch('[a-z0-9-]{1,64}',d.name),d.name+' 名称不符')
        need(data['description'].strip() and body.strip(),d.name+' 缺说明或正文')
        for href in re.findall(r'\]\(([^) \n]+)\)',body):
            if not href.startswith(('http:', 'https:', '#')):
                f=(d/href.split('#')[0]).resolve()
                need(f.is_relative_to(d.resolve()) and f.is_file(),d.name+' 引用缺失 '+href)
        m=d/'references'/'pstack.json'
        if m.exists():
            for name,hashcode in json.loads(m.read_text(encoding='utf8')).items():
                need(sha(m.parent/name)==hashcode,d.name+' 上游原件变更')
        if (d/'agents/openai.yaml').exists():
            ui=yaml.safe_load((d/'agents/openai.yaml').read_text(encoding='utf8'))
            need('$'+d.name in ui['interface']['default_prompt'],d.name+' 调用名不符')
    print('validated skills',len(ds))

def prose(a,b):
    def shape(path):
        t=path.read_text(encoding='utf-8-sig')
        blocks=re.split(r'\n\s*\n',t.strip())
        return ([re.findall(r'(?m)^(?:#{1,6} .*|[-*+] |\d+[.)] |> ?|\|)',x) for x in blocks],
          re.findall(r'(?s)\x60\x60\x60.*?\x60\x60\x60|\x60[^\x60\n]+\x60|https?://[^\s)]+|[-+]?\d+(?:\.\d+)?%?|可能|通常|有时|大约|至少|至多|仅在|不一定',t))
    need(a.resolve()!=b.resolve(),'必须保留原稿')
    need(shape(a)==shape(b),'结构、数值、代码、链接或限定词变化，请人工复核')

def study(folder,kind):
    import fitz
    src=folder/'源文件'
    need(src.is_dir(),'缺少源文件目录')
    files=list(folder.glob('*.pdf'))
    required=['知识清单','备考计划'] if kind=='plan' else ['紧凑','宽松']
    bodies=[]
    for tag in required:
        candidates=[p for p in files if tag in p.stem]
        need(len(candidates)==1,tag+' 文件缺失或不唯一')
        f=candidates[0]
        need((src/(f.stem+'.tex')).is_file(),f.name+' 缺同名 TeX 源文件')
        with fitz.open(f) as doc:
            parts=[p.get_text() for p in doc]
            need(parts and all(x.strip() and '\ufffd' not in x for x in parts),f.name+' 有空页或替代字符，请人工检查')
            bodies.append(re.sub(r'\s+','',''.join(re.sub(r'(?m)^\s*\d+\s*$','',x) for x in parts)))
    if kind=='daily':
        need(bodies[0] and bodies[0]==bodies[1],'两版可提取正文不一致，需要复核')
    else:
        need(all((src/(x+'.md')).exists() for x in required),'缺清单或计划的 Markdown')

def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest='op',required=True)
    sub.add_parser('lint').add_argument('home',type=Path,nargs='?',default=Path(__file__).resolve().parents[3])
    sub.add_parser('verify').add_argument('record',type=Path)
    sub.add_parser('prose').add_argument('pair',type=Path,nargs=2)
    s=sub.add_parser('study')
    s.add_argument('kind',choices=['plan','daily'])
    s.add_argument('folder',type=Path)
    args=p.parse_args()
    if args.op=='lint':lint(args.home)
    if args.op=='verify':verify(args.record)
    if args.op=='prose':prose(*args.pair)
    if args.op=='study':study(args.folder,args.kind)
    print('PASS',args.op)

if __name__=='__main__':
    try:main()
    except Exception as e:
        print('CHECK FAILED:',e,file=sys.stderr)
        sys.exit(1)
