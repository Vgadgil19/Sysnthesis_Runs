from fastmcp import FastMCP
from typing import Literal, Annotated
from db import get_conn, init_db
from pydantic import Field

mcp = FastMCP("PPA Run Logger")
init_db()

Metric = Literal["area_um2", "power_mw", "wns_ns", "tns_ns", "freq_mhz"]

BEST_ORDER = {
    "area_um2" : "ASC", 
    "power_mw" : "ASC", 
    "wns_ns" : "DESC", 
    "tns_ns" : "DESC", 
    "freq_mhz" : "DESC",
}

@mcp.tool
def log_run(
    design : str,
    run_config: str, 
    wns_ns : float, 
    tns_ns : float,
    area_um2 : float,
    power_mw : float,
    freq_mhz : float,
)->dict:
    """ 
    Save the results of one synthesis run/ P&R run.
    Units : wns_ns & tns_ns in Nano-seconds (ns & if negative then timing violation happens.), area in um^2, power in mw, frequency in Mhz. design is design name and config describes what was varied in the design from previous version e.g. "dadda tree, 2-stage pipeline, clk=1.0ns". 
    """
    with get_conn() as conn:
        cur = conn.execute(
            """ 
            INSERT INTO runs(design, config, wns_ns, tns_ns, area_um2, power_mw, freq_mhz) VALUES (?,?,?,?,?,?,?)
            """, (design, run_config, wns_ns, tns_ns, area_um2, power_mw, freq_mhz)
        )
    return{"status" : "logged", "run_id" : cur.lastrowid}


@mcp.tool
def best_run(
    design : str, 
    metric : Metric,
    min_wns_ns : float | None = None, 
    max_area_um2 : float | None = None,
    max_power_mw : float | None = None,
) -> dict:
    """ 
    Find the best run of given design for provided metric, optioanlly under constriants.
    e.g. smallest area with timing met -> metric = "area_um2", min_wns_ns = 0
    """
    sql = "SELECT * FROM runs WHERE design = ?"
    params : list = [design]
    
    if min_wns_ns is not None:
        sql += "AND wns_ns >= ?"
        params.append(min_wns_ns)
    if max_area_um2 is not None:
        sql += "AND area_um2 <= ?"
        params.append(max_area_um2)
    if max_power_mw is not None:
        sql += "AND power_mw <= ?"
        params.append(max_power_mw)
    
    sql += f"ORDER BY {metric} {BEST_ORDER[metric]} LIMIT 1"
    
    with get_conn() as conn:
        row = conn.execute(sql, params).fetchone()
    return dict(row) if row else {'message' : 'No Run matches these constraints'}

@mcp.tool(annotations={"readOnlyHint" : True})
def list_runs(
    design : str | None = None,
    limit : Annotated[int, Field(ge=1, le=100)] = 20,
)-> dict : 
    """ 
    List down the runs (newest first) present in the database as per provided design name and limit from the user. 
    """
    where, params = "", []
    
    if design is not None:
        where = " WHERE design = ?"
        params.append(design)
    
    with get_conn() as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM runs {where}", params).fetchone()[0]
        rows = conn.execute(f"SELECT * FROM runs {where} ORDER BY id DESC LIMIT ? ", params + [limit]).fetchall()
        
    return{
        "total_matching : " : total,
        "returned : " : len(rows),
        "runs" : [dict(r) for r in rows],
    }

@mcp.tool(annotations={"destructiveHint" : True})
def delete_run(
    run_ids : list[int] | None = None,
    design : str | None = None,
    confirm : bool = False,
)->dict:
    """Delete runs, either by a list of run IDs OR all runs of one design (give exactly one).

    Two-step safety:
    1. Call with confirm=False -> returns a preview of what would be deleted.
    2. Show the preview to the user. Only after they explicitly agree,
       call again with the same arguments and confirm=True.
    """
    if (run_ids is None) == (design is None):
        return {"error" : "Provide one of run ids or design "}
    
    if run_ids is not None:
        if not run_ids:
            return{"error" : "run_ids is empty"}
        where = f"id IN ({ ','.join("?" * len(run_ids))})"
        params = list(run_ids)
    else:
        where = "design = ?"
        params = [design]
    
    with get_conn() as conn:
        rows = conn.execute(f"SELECT id, design, config FROM runs WHERE {where}", params).fetchall()
        if not rows:
            return{"message" : "No matching ids and design found"}
        found_ids = [r['id'] for r in rows]
        result = {}
        if run_ids is not None:
            missing = sorted(set(run_ids) - set(found_ids))
            if missing:
                result["not_found"] = missing
        if not confirm:
            result.update({
                "status" : "preview",
                "will_update" : [dict(r) for r in rows],
                "next_step" : "Ask user to confirm and then call again with confirm = True"
            })
            return result
        conn.execute(f"DELETE FROM runs WHERE {where}", params)
    result.update({"status" : "Deleted", "ids" : found_ids})
    return result

@mcp.tool(annotations={"readOnlyHint":True})
def compare_runs(
    run_a:int,
    run_b : int,
)->dict:
    """ 
    Compare 2 runs side by side. For each metric : delta = run_b - run_a, percent changevs run_a, and which run is better ? (power/area : lower wins & wns/tns/freq : higher wins). If ou dont know the previous runs, run list_runs tool first to get the run ids
    """
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM runs WHERE id IN (?,?)", (run_a, run_b)
        ).fetchall()
    by_id = {r['id']:dict(r) for r in row}
    missing = [i for i in (run_a, run_b) if i not in by_id]
    if missing:
        return{"error" : f"Run(s) not found: {missing}"}
    
    a,b = by_id[run_a], by_id[run_b]
    comparison = {}
    
    for m, order in BEST_ORDER.items():
        va, vb = a[m], b[m]
        if va is None or vb is None:
            comparison[m] = {"run_a":va, "run_b" : vb, "delta" : None, "better" : None}
            continue
        delta = round(vb - va, 4)
        pct = round(delta / va * 100, 2) if va != 0 else None
        
        if delta == 0:
            better = "tie"
        elif (delta<0) == (order == "ASC"):
            better = f"run {run_b}"
        else:
            better = f"run {run_a}"
        
        comparison[m] = {"run_a" : va, "run_b" : vb, "delta" : delta, "pct_change" : pct, "better" : better}
    return{
        "run_a" : {"id" : run_a, "config" : a["config"]},
        "run_b" : {"id" : run_b, "config" : b["config"]},
        "comparison" : comparison
    }

if __name__ == "__main__":
    mcp.run(transport="http", host = "0.0.0.0", port = 8000)


    