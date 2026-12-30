"""Run locally with the MCP interpreter. Only inspect explicitly named test threads."""
import sys,json,asyncio,re
from pathlib import Path
from memory import HOME,connect
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client

def evidence(thread):
    if not re.fullmatch('[a-f0-9-]{36}',thread):raise ValueError('full test thread required')
    path=HOME/'.gemini/antigravity/brain'/thread/'.system_generated/logs/transcript_full.jsonl'
    records=[json.loads(line) for line in path.read_text('utf8').splitlines() if line.strip()]
    first=next(r for r in records if r['type']=='USER_INPUT')
    if not re.search(r'<USER[_]REQUEST>\s*\[AESTAS-CHECK\]',first['content']):
        raise ValueError('not a test')
    db=connect()
    try:
        if db.execute("SELECT 1 FROM msg WHERE channel='antigravity' AND thread=?",(thread,)).fetchone():
            raise ValueError('test entered index')
    finally:db.close()
    calls=[c for r in records if r['type']=='PLANNER_RESPONSE' for c in r.get('tool_calls',[])]
    skills=[Path(c['args']['Path']).parent.name for c in calls if c['name']=='read_file'
            and c.get('args',{}).get('Path','').endswith('SKILL.md')]
    invoked=any(c['name']=='call_mcp_tool' and c['args'].get('ServerName')=='aestas_memory'
                and c['args'].get('ToolName')=='search_memory' for c in calls)
    # Match a returned excerpt to its indexed source and the final reply.
    last=next((r.get('content','') for r in reversed(records) if r['type']=='PLANNER_RESPONSE' and r.get('content')),'')
    verified=False
    if invoked:
        db=connect()
        try:
            for r in records:
                if r['type']!='GENERIC':continue
                body=r.get('content','')
                try:obj=json.loads(body[body.index('{'):])
                except ValueError:continue
                if not isinstance(obj,dict) or not obj.get('snippet') or obj['snippet'] not in last:continue
                for ref in obj.get('sources',[]):
                    if db.execute("SELECT 1 FROM msg WHERE channel=? AND substr(thread,1,8)=? AND pos=? AND role='user' AND instr(body,?)",
                                  (ref['channel'],ref['thread'],ref['pos'],obj['snippet'])).fetchone():
                        verified=True
        finally:db.close()
    return dict(thread=thread[:8],excluded=True,skills=skills,invoked=invoked,reply_matches_stored_excerpt=verified)

async def check():
    config=HOME/'.gemini/config'
    spec=json.loads((config/'mcp_config.json').read_text('utf-8-sig'))['mcpServers']['aestas_memory']
    # Only launch the current process interpreter and this checkout's read-only bridge.
    if Path(spec['command']).resolve()!=Path(sys.executable).resolve():raise ValueError('wrong MCP interpreter')
    args=['-B','-X','utf8',str(Path(__file__).resolve().with_name('bridge.py')),'--allow','codex','antigravity','bookmarks','learning']
    if spec['args']!=args:raise ValueError('unexpected arguments')
    params=StdioServerParameters(command=sys.executable,args=args)
    async with stdio_client(params) as (a,b),ClientSession(a,b) as client:
        await client.initialize()
        names=sorted(t.name for t in (await client.list_tools()).tools)
        if names!=['access_scope','get_learning_state','get_open_questions','search_memory']:
            raise ValueError('scope mismatch')
        print('read-only tools',names)
        db=connect()
        try:
            for ch in ('codex','antigravity'):
                match=db.execute("""SELECT body FROM msg WHERE role='user' AND channel=? AND quoted=0
                    AND length(body) BETWEEN 12 AND 40 ORDER BY stamp DESC LIMIT 1""",(ch,)).fetchone()
                if not match:raise ValueError('need user sample')
                result=await client.call_tool('search_memory',dict(query=match[0],source=ch,role='user',limit=1))
                row=json.loads(result.content[0].text)
                if result.isError or row['snippet']!=match[0] or any(
                    s['role']!='user' or s['channel']!=ch for s in row['sources']):raise ValueError('source mismatch')
                print(ch,'user top 1 PASS')
        finally:db.close()

if __name__=='__main__':
    asyncio.run(asyncio.wait_for(check(),timeout=25))
    for key in sys.argv[1:]:print(json.dumps(evidence(key)))
