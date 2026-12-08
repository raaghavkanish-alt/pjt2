#!/usr/bin/env python3
import os
import glob
import csv
import json

base_dir = "/mnt/d/vlsipak/research_paces_p0_rigorous/p02_crossover_audit"

kernels = ["single", "reuse"]
precisions = [8, 4, 2]
pressures = ["full", "p4"]

rows = []

for kernel in kernels:
    for prec in precisions:
        for pressure in pressures:
            tag = f"conv1_{kernel}_int{prec}_{pressure}"
            log_file = os.path.join(base_dir, f"sim_{tag}.log")
            
            row = {
                "tag": tag,
                "kernel": kernel,
                "precision": f"INT{prec}",
                "pressure": pressure.upper(),
                "oracle_pass": False,
                "roi_cycles": 0,
                "roi_insn_fetches": 0,
                "roi_dmem_reads": 0,
                "roi_dmem_writes": 0,
                "roi_rf_reads": 0,
                "roi_rf_writes": 0,
                "roi_custom_int8": 0,
                "roi_custom_int4": 0,
                "roi_custom_int2": 0,
                "roi_stack_loads": 0,
                "roi_stack_stores": 0,
                "checksum": "0"
            }
            
            if os.path.exists(log_file):
                with open(log_file, "r") as f:
                    for line in f:
                        if "ORACLE VERIFICATION: PASS" in line:
                            row["oracle_pass"] = True
                        if "CHECKSUM =" in line:
                            row["checksum"] = line.split("=")[-1].strip()
                        if "ROI Marked Cycles:" in line:
                            row["roi_cycles"] = int(line.split(":")[-1].strip())
                        if "ROI Instruction Fetches:" in line:
                            row["roi_insn_fetches"] = int(line.split(":")[-1].strip())
                        if "ROI Data Reads/Writes:" in line:
                            parts = line.split(":")[-1].strip().split("/")
                            row["roi_dmem_reads"] = int(parts[0].strip())
                            row["roi_dmem_writes"] = int(parts[1].strip())
                        if "ROI RF Reads/Writes:" in line:
                            parts = line.split(":")[-1].strip().split("/")
                            row["roi_rf_reads"] = int(parts[0].strip())
                            row["roi_rf_writes"] = int(parts[1].strip())
                        if "ROI Custom 2/4/8 Dot:" in line:
                            parts = line.split(":")[-1].strip().split("/")
                            row["roi_custom_int2"] = int(parts[0].strip())
                            row["roi_custom_int4"] = int(parts[1].strip())
                            row["roi_custom_int8"] = int(parts[2].strip())
                        if "ROI Stack Loads/Stores:" in line:
                            parts = line.split(":")[-1].strip().split("/")
                            row["roi_stack_loads"] = int(parts[0].strip())
                            row["roi_stack_stores"] = int(parts[1].strip())
                            
            rows.append(row)

print("\n# Gate P0.2 Microbenchmark Results: Single-Filter vs 16-Filter Reuse\n")
header = "| Configuration | Precision | Pressure | Oracle | ROI Cycles | Custom Insns | DMEM Reads | DMEM Writes | Stack Loads | Stack Stores |"
sep    = "|:---|:---:|:---:|:---:|---:|---:|---:|---:|---:|---:|"
print(header)
print(sep)

for r in rows:
    custom = r["roi_custom_int8"] if r["precision"] == "INT8" else (r["roi_custom_int4"] if r["precision"] == "INT4" else r["roi_custom_int2"])
    print(f"| {r['kernel']} | {r['precision']} | {r['pressure']} | {'PASS' if r['oracle_pass'] else 'FAIL'} | {r['roi_cycles']:,} | {custom:,} | {r['roi_dmem_reads']:,} | {r['roi_dmem_writes']:,} | {r['roi_stack_loads']:,} | {r['roi_stack_stores']:,} |")

with open(os.path.join(base_dir, "p02_summary.json"), "w") as f:
    json.dump(rows, f, indent=2)

with open(os.path.join(base_dir, "p02_summary.csv"), "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
