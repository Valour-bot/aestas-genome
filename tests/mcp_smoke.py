"""Protocol smoke test with isolated non-personal records."""
import asyncio,sys,os,tempfile,sqlite3,json
from pathlib import Path
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client
async def check():
    root=Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as d:
        os.environ.update(AESTAS_DATA=d,CODEX_HOME=d)
        sys.path.insert(0,str(root/'hub'))
        import memory
        db=memory.connect()
        for source in ('codex','antigravity'):
            db.execute('INSERT INTO msg VALUES(?,?,?,?,?,?,?,?,?)',(source,source,'sample','1','today','user','example '+source,source,0))
        db.commit();db.close()
        for args in [[],['--allow','codex','learning','bookmarks','inbox','preferences']]:
            params=StdioServerParameters(command=sys.executable,args=['-B',str(root/'hub/bridge.py'),*args],env={**os.environ,'PYTHONUTF8':'1'})
            async with stdio_client(params) as (x,y),ClientSession(x,y) as client:
                await client.initialize()
                names=[t.name for t in (await client.list_tools()).tools]
                print(names)
                if not args:assert names==['access_scope'];continue
                r=await client.call_tool('search_memory',{'query':'example'})
                assert not r.isError and 'example codex' in str(r.content) and 'antigravity' not in str(r.content)
                blocked=await client.call_tool('search_memory',{'query':'example','source':'antigravity'})
                assert not blocked.isError and not blocked.content
                for n in ('get_learning_state','get_open_questions','get_preferences','access_scope'):
                    assert not (await client.call_tool(n,{})).isError
                assert not (await client.call_tool('record_evidence',{'summary':'test'})).isError
                assert len(list((Path(d)/'inbox').glob('*.json')))==1
                print('MCP PASS')
asyncio.run(check())
