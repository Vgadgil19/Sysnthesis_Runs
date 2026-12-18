from pathlib import Path

Path(__file__).with_name("ppa_runs.db").unlink(missing_ok=True)
import asyncio
from fastmcp import Client
from server import mcp


async def main():
    async with Client(mcp) as client:
        tools = await client.list_tools()
        print("Tools : ", [t.name for t in tools])
        sample_runs = [
            ("booth_r4_16x16", "wallace, no pipe, clk=1.0ns", -0.12, -3.40, 4520, 2.10, 1000),
            ("booth_r4_16x16", "dadda, no pipe, clk=1.0ns",   -0.05, -0.90, 4310, 1.95, 1000),
            ("booth_r4_16x16", "dadda, 2-stage, clk=1.0ns",    0.08,  0.00, 4890, 2.30, 1000),
            ("booth_r4_16x16", "wallace, 2-stage, clk=1.0ns",  0.03,  0.00, 4710, 2.20, 1000),
            ("booth_r8_16x16", "wallace, 3-stage, clk=1.0ns",  0.03,  0.00, 4650, 2.40, 1000),
            ("booth_r8_16x16", "wallace, 2-stage, clk=1.0ns",  0.03,  0.00, 4350, 2.40, 1000),
        ]
        
        keys = ["design",  "config", "wns_ns", "tns_ns", "area_um2", "power_mw", "freq_mhz"]
        
        for r in  sample_runs:
            res = await client.call_tool("log_run", dict(zip(keys, r)))
            print("Logged : ", res.data)
        
        res = await client.call_tool("best_run", {"design" : "booth_r4_16x16", "metric" : "wns_ns", "max_area_um2" : 4400})
        print("\n best timing with smallest area : ", res.data)
        
        res = await client.call_tool("list_runs", {"design" : "booth_r4_16x16"})
        print("\n All Runs of booth_r4_16x16 : ", res.data)
        
        res = await client.call_tool("delete_run", {"run_ids" : [1,2,99], "confirm" : True})
        print("\nDeleted : ", res.data)
        
        res = await client.call_tool("list_runs", {})
        print("\n All runs : ", res.data)
        
        res = await client.call_tool("delete_run", {"design" : "booth_r8_16x16", "confirm" : True})
        print("\nDeleted : ", res.data)
        
        res = await client.call_tool("list_runs", {})
        print("\n All runs : ", res.data)
        
        res = await client.call_tool("compare_runs", {"run_a" : 3, "run_b" : 4})
        print("\n Comparison : ",res.data['comparison'])
        
asyncio.run(main())