from fastmcp import Client
import json
import asyncio

URL = "https://olympic-fuchsia-sole.fastmcp.app/mcp"

async def main():
    async with Client(URL, auth = "oauth") as client:
        tools = await client.list_tools()
        print("Tools : ", [t.name for t in tools])
        
        res = await client.call_tool("log_run", {"design": "booth_r4_16x16", "config": "dadda, 2-stage, clk=1.0ns",
            "wns_ns": 0.08, "tns_ns": 0.0, "area_um2": 4890, "power_mw": 2.3, "freq_mhz": 1000,})
        print("\nLogged : ", res.data)
        
        res = await client.call_tool("list_runs", {})
        print(json.dumps(res.data, indent=2))
asyncio.run(main())
