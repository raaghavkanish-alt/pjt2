#!/usr/bin/env python3
import os
import sys
import subprocess
import csv
import json
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.stdout.reconfigure(line_buffering=True)
sys.stderr.reconfigure(line_buffering=True)

BASE_DIR = "/mnt/d/vlsipak/research_paces_p0_rigorous/p03c_reuse_sweep"
SIM_EXE = os.path.join(BASE_DIR, "sim_p03c_pipeline")
VVP_BIN = "/home/kanish/bin/vvp"

# 20 fixed-work reuse sweep configurations (INT8 & INT4 x FULL & P4 x 5 reuse levels)
CASES = []
for prec in [8, 4]:
    for reuse in [1, 2, 4, 8, 16]:
        for pressure in ["full", "p4"]:
            tag = f"conv1_int{prec}_r{reuse}_{pressure}"
            CASES.append({
                "tag": tag,
                "precision": f"INT{prec}",
                "prec_bits": prec,
                "reuse_level": reuse,
                "pressure": pressure.upper(),
                "fw": f"build_fw/fw_{tag}.hex",
                "is_sensitivity": False,
                "window": 0
            })

# Additional sensitivity cases on single-filter (R=1) across different input data windows
for prec in [8, 4]:
    for win in [3, 7]:
        for pressure in ["full", "p4"]:
            tag = f"conv1_int{prec}_r1_win{win}_{pressure}"
            CASES.append({
                "tag": tag,
                "precision": f"INT{prec}",
                "prec_bits": prec,
                "reuse_level": 1,
                "pressure": pressure.upper(),
                "fw": f"build_fw/fw_{tag}.hex",
                "is_sensitivity": True,
                "window": win
            })

print("================================================================================")
print(f"STARTING P0.3c PARALLEL RTL REUSE SWEEP ({len(CASES)} CONFIGURATIONS, 4 WORKERS)")
print("Fixed Work: 16 filters x 4 output positions = 64 dot products = 4,096 MACs")
print("================================================================================")

results_dict = {}
lock = threading.Lock()

def process_case(c):
    tag = c["tag"]
    fw_path = os.path.join(BASE_DIR, c["fw"])
    events_csv = os.path.join(BASE_DIR, f"events_{tag}.csv")
    sim_log = os.path.join(BASE_DIR, f"sim_{tag}.log")
    
    # Check if already completed and valid
    if os.path.exists(events_csv) and os.path.getsize(events_csv) > 50:
        try:
            with open(events_csv, "r") as fp:
                rows = list(csv.DictReader(fp))
                if rows and int(rows[0].get("oracle_pass", 0)) == 1:
                    ev = rows[0]
                    roi_cycles = int(ev["roi_cycles"])
                    roi_mem_tx = int(ev["roi_total_mem_tx"])
                    packing_invocations = int(ev["captured_packing_invocations"])
                    checksum = int(ev["checksum"])
                    custom_dots = int(ev["roi_custom_int4"]) if c["prec_bits"] == 4 else int(ev["roi_custom_int8"])
                    
                    with lock:
                        print(f"  [REUSE] {tag:25s} | R={c['reuse_level']:2d} | ROI: {roi_cycles:6,d} cyc | MemTx: {roi_mem_tx:6,d} | PackOps: {packing_invocations:2d} | Checksum: {checksum:6d} | Oracle: PASS")
                    
                    return {
                        "tag": tag,
                        "precision": c["precision"],
                        "pressure": c["pressure"],
                        "reuse_level": c["reuse_level"],
                        "is_sensitivity": c["is_sensitivity"],
                        "window": c["window"],
                        "packing_invocations": packing_invocations,
                        "roi_cycles": roi_cycles,
                        "total_cycles": int(ev["total_cycles"]),
                        "roi_mem_tx": roi_mem_tx,
                        "roi_insn_fetches": int(ev["roi_insn_fetches"]),
                        "roi_dmem_reads": int(ev["roi_dmem_reads"]),
                        "roi_dmem_writes": int(ev["roi_dmem_writes"]),
                        "roi_rf_reads": int(ev["roi_rf_reads"]),
                        "roi_rf_writes": int(ev["roi_rf_writes"]),
                        "roi_custom_dots": custom_dots,
                        "roi_stack_loads": int(ev["roi_stack_loads"]),
                        "roi_stack_stores": int(ev["roi_stack_stores"]),
                        "checksum": checksum,
                        "oracle_status_code": ev["oracle_status_code"],
                        "oracle_pass": True
                    }
        except Exception:
            pass
            
    cmd = [
        VVP_BIN, SIM_EXE,
        f"+firmware={fw_path}",
        f"+events={events_csv}"
    ]
    
    t0 = time.time()
    with open(sim_log, "w") as fp:
        res = subprocess.run(cmd, stdout=fp, stderr=subprocess.STDOUT)
    elapsed = time.time() - t0
    
    if res.returncode != 0:
        with lock:
            print(f"  [ERROR] {tag:25s}: Simulation failed (code {res.returncode})! See {sim_log}")
        return None
        
    with open(events_csv, "r") as fp:
        reader = list(csv.DictReader(fp))
        if not reader:
            with lock:
                print(f"  [ERROR] {tag:25s}: Empty events CSV!")
            return None
        ev = reader[0]
        
    oracle_pass = int(ev.get("oracle_pass", 0)) == 1
    roi_cycles = int(ev["roi_cycles"])
    roi_mem_tx = int(ev["roi_total_mem_tx"])
    packing_invocations = int(ev["captured_packing_invocations"])
    checksum = int(ev["checksum"])
    oracle_code = ev["oracle_status_code"]
    custom_dots = int(ev["roi_custom_int4"]) if c["prec_bits"] == 4 else int(ev["roi_custom_int8"])
    
    status_str = "PASS" if oracle_pass else "FAIL"
    with lock:
        print(f"  [DONE]  {tag:25s} | R={c['reuse_level']:2d} | ROI: {roi_cycles:6,d} cyc | MemTx: {roi_mem_tx:6,d} | PackOps: {packing_invocations:2d} | Checksum: {checksum:6d} | Oracle: {status_str} ({elapsed:.1f}s)")
        
    return {
        "tag": tag,
        "precision": c["precision"],
        "pressure": c["pressure"],
        "reuse_level": c["reuse_level"],
        "is_sensitivity": c["is_sensitivity"],
        "window": c["window"],
        "packing_invocations": packing_invocations,
        "roi_cycles": roi_cycles,
        "total_cycles": int(ev["total_cycles"]),
        "roi_mem_tx": roi_mem_tx,
        "roi_insn_fetches": int(ev["roi_insn_fetches"]),
        "roi_dmem_reads": int(ev["roi_dmem_reads"]),
        "roi_dmem_writes": int(ev["roi_dmem_writes"]),
        "roi_rf_reads": int(ev["roi_rf_reads"]),
        "roi_rf_writes": int(ev["roi_rf_writes"]),
        "roi_custom_dots": custom_dots,
        "roi_stack_loads": int(ev["roi_stack_loads"]),
        "roi_stack_stores": int(ev["roi_stack_stores"]),
        "checksum": checksum,
        "oracle_status_code": oracle_code,
        "oracle_pass": oracle_pass
    }

with ThreadPoolExecutor(max_workers=4) as executor:
    futures = {executor.submit(process_case, c): c["tag"] for c in CASES}
    for future in as_completed(futures):
        res = future.result()
        if res:
            results_dict[res["tag"]] = res

# Order results matching CASES
ordered_results = [results_dict[c["tag"]] for c in CASES if c["tag"] in results_dict]

out_csv = os.path.join(BASE_DIR, "p03c_rtl_sweep_summary.csv")
out_json = os.path.join(BASE_DIR, "p03c_rtl_sweep_summary.json")

with open(out_json, "w") as f:
    json.dump(ordered_results, f, indent=2)

with open(out_csv, "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(ordered_results[0].keys()))
    writer.writeheader()
    writer.writerows(ordered_results)

print(f"\nSaved sweep summary to {out_csv} and {out_json}")

# Print structured comparison table
print("\n" + "=" * 98)
print("P0.3c RTL SWEEP: INT8 vs. INT4 CYCLE COMPARISON BY REUSE LEVEL (FIXED WORK: 64 DOTS)")
print("=" * 98)
print(f"{'Reuse Level':^12} | {'Pressure':^10} | {'Pack Ops':^10} | {'INT8 Cycles':^13} | {'INT4 Cycles':^13} | {'Delta (INT4 vs INT8)':^22} | {'Ranking':^15}")
print("-" * 98)

for pressure in ["FULL", "P4"]:
    for r in [1, 2, 4, 8, 16]:
        int8_case = next((x for x in ordered_results if x["reuse_level"] == r and x["pressure"] == pressure and x["precision"] == "INT8" and not x["is_sensitivity"]), None)
        int4_case = next((x for x in ordered_results if x["reuse_level"] == r and x["pressure"] == pressure and x["precision"] == "INT4" and not x["is_sensitivity"]), None)
        
        if int8_case and int4_case:
            c8 = int8_case["roi_cycles"]
            c4 = int4_case["roi_cycles"]
            packs = int8_case["packing_invocations"]
            diff = c4 - c8
            pct = (diff / c8) * 100
            ranking = "INT8 faster" if diff > 0 else "INT4 faster"
            print(f"{r:^12d} | {pressure:^10s} | {packs:^10d} | {c8:^13,d} | {c4:^13,d} | {diff:+7,d} ({pct:+6.2f}%)   | {ranking:^15s}")
    print("-" * 98)

print("\n================================================================================")
print("SENSITIVITY TESTS ON R=1 (SINGLE FILTER) ACROSS DIFFERENT INPUT WINDOWS")
print("=" * 98)
print(f"{'Window':^10} | {'Pressure':^10} | {'INT8 Cycles':^13} | {'INT4 Cycles':^13} | {'Delta (INT4 vs INT8)':^22} | {'Ranking':^15}")
print("-" * 98)
for win in [0, 3, 7]:
    for pressure in ["FULL", "P4"]:
        int8_case = next((x for x in ordered_results if x["reuse_level"] == 1 and x["pressure"] == pressure and x["precision"] == "INT8" and x["window"] == win), None)
        int4_case = next((x for x in ordered_results if x["reuse_level"] == 1 and x["pressure"] == pressure and x["precision"] == "INT4" and x["window"] == win), None)
        if int8_case and int4_case:
            c8 = int8_case["roi_cycles"]
            c4 = int4_case["roi_cycles"]
            diff = c4 - c8
            pct = (diff / c8) * 100
            ranking = "INT8 faster" if diff > 0 else "INT4 faster"
            print(f"{'Win '+str(win):^10s} | {pressure:^10s} | {c8:^13,d} | {c4:^13,d} | {diff:+7,d} ({pct:+6.2f}%)   | {ranking:^15s}")

print("\n================================================================================")
