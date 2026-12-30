"""Local hybrid retrieval. An absent optional encoder degrades to lexical search."""
import sys,re,math,time,collections,functools
from memory import DATA,sha,save,now
MODEL=DATA/'models/bge-small-zh'
FILES={'model_quantized.onnx':'15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc',
       'tokenizer.json':'48cea5d44424912a6fd1ea647bf4fe50b55ab8b1e5879c3275f80e339e8fae26'}
REV='75c43b069aac4d136ba6bc1122f995fedcfd2781'
def download():
    import urllib.request
    MODEL.mkdir(parents=True,exist_ok=True)
    for name,expected in FILES.items():
        dst=MODEL/name
        if dst.is_file() and sha(dst.read_bytes())==expected:continue
        relative='onnx/'+name if name.endswith('.onnx') else name
        raw=urllib.request.urlopen('https://huggingface.co/Xenova/bge-small-zh-v1.5/resolve/'+REV+'/'+relative,timeout=70).read()
        if sha(raw)!=expected:raise ValueError('unexpected model checksum')
        dst.write_bytes(raw)

@functools.lru_cache(maxsize=1)
def encoder():
    for f,h in FILES.items():
        if sha((MODEL/f).read_bytes())!=h:raise ValueError('model integrity check failed')
    sys.path.insert(0,str(DATA/'encoder-lib'))
    import numpy as np,onnxruntime as rt
    from tokenizers import Tokenizer
    tok=Tokenizer.from_file(str(MODEL/'tokenizer.json'))
    if not hasattr(tok,'encode'):tok=tok.compile()
    options=rt.SessionOptions();options.intra_op_num_threads=2;options.inter_op_num_threads=1
    session=rt.InferenceSession(str(MODEL/'model_quantized.onnx'),options,providers=['CPUExecutionProvider'])
    def encode(texts):
        ids=[list(tok.encode(t).ids) for t in texts]
        ids=[v if len(v)<=128 else v[:127]+[102] for v in ids]
        width=max(map(len,ids))
        x=np.array([v+[0]*(width-len(v)) for v in ids],dtype=np.int64)
        y=session.run(None,{'input_ids':x,'attention_mask':(x!=0).astype(np.int64),'token_type_ids':np.zeros_like(x)})[0][:,0,:]
        return y/np.maximum(np.linalg.norm(y,axis=1,keepdims=True),1e-9)
    return np,encode

def setup(db):
    db.execute('CREATE TABLE IF NOT EXISTS vec(fp TEXT,chunk INTEGER,v BLOB,PRIMARY KEY(fp,chunk))')
def index(db,write=True):
    setup(db)
    start=time.monotonic()
    with db:db.execute('DELETE FROM vec WHERE fp NOT IN (SELECT fingerprint FROM msg)')
    total=db.execute('SELECT COUNT(*) FROM vec').fetchone()[0]
    pending=db.execute('SELECT DISTINCT fingerprint,body FROM msg WHERE NOT EXISTS(SELECT 1 FROM vec WHERE fp=fingerprint)').fetchall()
    info=dict(model='BGE small zh · int8',time=now(),texts=len(pending),chunks=total,state='ready')
    try:
        if not (MODEL/'model_quantized.onnx').is_file():raise FileNotFoundError()
        if pending:
            np,encode=encoder()
            todo=[]
            for fp,body in pending:
                for i in range(0,len(body),98):
                    todo.append((fp,i,body[i:i+114]))
                    if i+114>=len(body):break
            todo.sort(key=lambda a:len(a[-1]))
            encoded=[]
            for i in range(0,len(todo),16):
                part=todo[i:i+16];vs=encode([t[2] for t in part])
                encoded.extend((fp,n,v.astype('<f4').tobytes()) for (fp,n,_),v in zip(part,vs))
            with db:
                db.executemany('INSERT OR REPLACE INTO vec SELECT ?,?,? WHERE EXISTS(SELECT 1 FROM msg WHERE fingerprint=?)',
                               ((fp,n,v,fp) for fp,n,v in encoded))
            info['chunks']=db.execute('SELECT COUNT(*) FROM vec').fetchone()[0]
    except Exception as exc:
        info.update(state='lexical',error=type(exc).__name__)
    info['seconds']=round(time.monotonic()-start,3)
    if write:save(DATA/'vectors.json',info)
    return info

def terms(s):
    runs=re.findall(r'[a-z0-9_]+|[\u3400-\u9fff]+',s.casefold())
    return {t for w in runs for t in ([w] if w[0].isascii() or len(w)<2 else [w[i:i+2] for i in range(len(w)-1)])}

def find(db,q,sources,limit=5,role='any',mode='hybrid'):
    q=q.strip()[:250];sources=sorted(set(sources))
    if len(q)<2 or not sources or role not in ('user','assistant','any','note'):return []
    sql="SELECT * FROM msg WHERE channel IN ("+','.join('?' for _ in sources)+") AND (role=? OR ?='any') ORDER BY quoted,stamp DESC"
    rows=list(db.execute(sql,(*sources,role,role)))
    if not rows:return []
    by={}
    for r in rows:by.setdefault(r['fingerprint'],[]).append(r)
    tokens=terms(q)
    freq=collections.Counter()
    common={}
    for fp,rr in by.items():
        common[fp]=terms(rr[0]['body']) & tokens
        freq.update(common[fp])
    weights={t:math.log((len(by)+1)/(n+1))+1 for t,n in freq.items()}
    lexical={fp:sum(weights[t] for t in ts)/math.sqrt(1+len(by[fp][0]['body'])/100) for fp,ts in common.items()}
    mx=max(lexical.values(),default=0) or 1
    sem={};offsets={}
    if mode!='lexical' and db.execute("SELECT 1 FROM sqlite_master WHERE name='vec'").fetchone():
        try:
            np,encode=encoder()
            pairs=[x for x in db.execute('SELECT fp,chunk,v FROM vec') if x[0] in by]
            if pairs:
                mat=np.frombuffer(b''.join(x[2] for x in pairs),dtype='<f4').reshape(len(pairs),512)
                scores=np.einsum('ij,j->i',mat,encode([q])[0])
                for (fp,k,_),score in zip(pairs,scores):
                    if score>sem.get(fp,-1):sem[fp]=float(score);offsets[fp]=k
        except Exception:sem={}
    ranked=[]
    for fp,rr in by.items():
        r=rr[0];exact=q.casefold() in r['body'].casefold()
        lex=lexical[fp]/mx
        near=sem.get(fp,-1)
        if mode=='semantic':
            if near<0:continue
            score=near
        else:
            if not exact and not lex and near<0.56:continue
            score=(.68*near+.32*lex if sem and near>=0 else lex*.61)+.62*exact
        ranked.append((score,fp))
    graph={}
    if mode=='hybrid' and 'wiki' in sources:
        for _,fp in sorted(ranked,reverse=True)[:3]:
            for r in by[fp]:
                if r['channel']=='wiki':
                    for link in re.findall(r'\[\[([^|#\]]+)',r['body']):graph[link]=r['thread']
    ranked=[(s+.055*(by[fp][0]['channel']=='wiki' and by[fp][0]['thread'] in graph),fp) for s,fp in ranked]
    result=[]
    for score,fp in sorted(ranked,reverse=True)[:min(max(int(limit),1),12)]:
        rr=by[fp];row=rr[0];text=row['body'];i=text.casefold().find(q.casefold())
        start=max(0,i-60) if i>=0 else max(0,offsets.get(fp,0)-25)
        result.append(dict(snippet=text[start:start+190],match='exact' if i>=0 else 'hybrid' if fp in sem else 'terms',
          related_from=graph.get(row['thread']) if row['channel']=='wiki' else None,
          sources=[{k:r[k] for k in ('channel','thread','pos','stamp','role','quoted')} for r in rr[:6]]))
    return result
