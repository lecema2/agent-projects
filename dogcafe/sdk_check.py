"""Optional integration with the separately installed MCP Python SDK."""
import asyncio,sys,json
from pathlib import Path

async def check():
    from mcp import ClientSession,StdioServerParameters
    from mcp.client.stdio import stdio_client
    server=StdioServerParameters(command=sys.executable,args=['-I',str(Path(__file__).with_name('bridge.py').resolve())])
    async with asyncio.timeout(25):
        async with stdio_client(server) as (reader,writer):
            async with ClientSession(reader,writer) as client:
                await client.initialize()
                listed=await client.list_tools()
                assert {'channels','reconcile'}=={t.name for t in listed.tools}
                result=await client.call_tool('channels',arguments={'facts':{'销售分':78000,'渠道分':{'搜索':42000,'直播':36000},'去重人数':3}})
                assert not result.is_error
                assert json.loads(result.content[0].text)['渠道分']['搜索']==42000
                print('PASS: SDK initialized, listed and called channels')
if __name__=='__main__':asyncio.run(check())


