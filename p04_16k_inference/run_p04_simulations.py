#!/usr/bin/env python3
import subprocess
import sys
import json
import csv
from pathlib import Path

WORKDIR = Path("/mnt/d/vlsipak/research_paces_p0_rigorous/p04_16k_inference")
CONFIGS = [
    {
        "name": "mixed1",
        "desc": "Mixed-1 (8/4/4/8) SRAM-Resident",
        "hex": "build_fw/fw_infer_mixed1.hex",
        "csv": "events_mixed1.csv",
        "log": "sim_mixed1.log",
        "placement": "SRAM-Resident",
        "weights_bytes": 8448,
        "params_bytes": 8680,
        "sram_bytes": 13544,
        "sram_bound": "<= 16384 B (PASS)"
    },
    {
        "name": "int4",
        "desc": "Uniform INT4 (4/4/4/4) SRAM-Resident",
        "hex": "build_fw/fw_infer_int4.hex",
        "csv": "events_int4.csv",
        "log": "sim_int4.log",
        "placement": "SRAM-Resident",
        "weights_bytes": 7808,
        "params_bytes": 8040,
        "sram_bytes": 12904,
        "sram_bound": "<= 16384 B (PASS)"
    },
    {
        "name": "int2",
        "desc": "Uniform INT2 (2/2/2/2) SRAM-Resident",
        "hex": "build_fw/fw_infer_int2.hex",
        "csv": "events_int2.csv",
        "log": "sim_int2.log",
        "placement": "SRAM-Resident",
        "weights_bytes": 3904,
        "params_bytes": 4136,
        "sram_bytes": 9000,
        "sram_bound": "<= 16384 B (PASS)"
    },
    {
        "name": "int8_flash",
        "desc": "Uniform INT8 (8/8/8/8) Flash-Resident Baseline",
        "hex": "build_fw/fw_infer_int8_flash.hex",
        "csv": "events_int8_flash.csv",
        "log": "sim_int8_flash.log",
        "placement": "Flash-Resident Weights",
        "weights_bytes": 15616,
        "params_bytes": 15848,
        "sram_bytes": 4864,
        "sram_bound": "Weights exceed 16K SRAM; mapped to Flash"
    }
]

def run_simulation(cfg):
    print("=" * 80)
    print(f"RUNNING: {cfg['desc']}")
    print("=" * 80)

    cmd = [
        "docker", "run", "--rm",
        "-u", "1000:1000",
        "-v", "/mnt/d:/mnt/d",
        "-w", str(WORKDIR),
        "eda/spice:latest",
        "vvp", "sim_p04_infer",
        f"+fw={cfg['hex']}",
        f"+out={cfg['csv']}"
    ]

    log_path = WORKDIR / cfg["log"]
    with open(log_path, "w") as log_file:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        log_file.write(res.stdout)

    print(res.stdout)
    if res.returncode != 0:
        print(f"ERROR: Simulation failed for {cfg['name']} with code {res.returncode}")
        return False

    csv_path = WORKDIR / cfg["csv"]
    if not csv_path.exists():
        print(f"ERROR: Output CSV {cfg['csv']} was not produced! Check {cfg['log']}")
        return False

    return True

def parse_results(cfg):
    csv_path = WORKDIR / cfg["csv"]
    log_path = WORKDIR / cfg["log"]

    if not csv_path.exists() or not log_path.exists():
        return None

    log_content = log_path.read_text()
    canary_intact = ("INTACT (PASS)" in log_content)
    sram_oob = ("SRAM OOB Violations     : 0" in log_content)
    flash_write_ok = ("Flash Write Violations  : 0" in log_content)

    row = {}
    with open(csv_path, "r") as f:
        reader = csv.DictReader(f)
        for r in reader:
            row = {k: int(v) if v.isdigit() or (v.startswith('-') and v[1:].isdigit()) else v for k, v in r.items()}
            break

    return {
        "config": cfg["name"],
        "description": cfg["desc"],
        "placement": cfg["placement"],
        "weights_bytes": cfg["weights_bytes"],
        "sram_bytes": cfg["sram_bytes"],
        "sram_bound": cfg["sram_bound"],
        "canary_intact": canary_intact,
        "sram_oob_clean": sram_oob,
        "flash_write_clean": flash_write_ok,
        "pred_class": row.get("pred_class", -1),
        "expected_class": row.get("expected_class", 0),
        "total_cycles": row.get("total_cycles", 0),
        "infer_cycles": row.get("infer_cycles", 0),
        "conv1_cycles": row.get("conv1_cycles", 0),
        "conv2_cycles": row.get("conv2_cycles", 0),
        "conv3_cycles": row.get("conv3_cycles", 0),
        "gap_fc_cycles": row.get("gap_fc_cycles", 0),
        "insn_fetches": row.get("insn_fetches", 0),
        "sram_reads": row.get("sram_reads", 0),
        "sram_writes": row.get("sram_writes", 0),
        "flash_dreads": row.get("flash_dreads", 0),
        "stack_loads": row.get("stack_loads", 0),
        "stack_stores": row.get("stack_stores", 0),
        "custom_int2": row.get("custom_int2", 0),
        "custom_int4": row.get("custom_int4", 0),
        "custom_int8": row.get("custom_int8", 0),
        "total_custom_ops": row.get("custom_int2", 0) + row.get("custom_int4", 0) + row.get("custom_int8", 0),
        "stack_watermark_bytes": row.get("stack_watermark_bytes", 0)
    }

def main():
    all_results = []
    for cfg in CONFIGS:
        ok = run_simulation(cfg)
        if not ok:
            print(f"Aborting due to simulation failure on {cfg['name']}")
            sys.exit(1)
        res = parse_results(cfg)
        if res:
            all_results.append(res)

    summary_json_path = WORKDIR / "p04_inference_summary.json"
    with open(summary_json_path, "w") as f:
        json.dump(all_results, f, indent=2)
    print(f"Saved summary JSON to {summary_json_path}")

    summary_csv_path = WORKDIR / "p04_inference_summary.csv"
    with open(summary_csv_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "config", "placement", "weights_bytes", "sram_alloc_bytes", "stack_watermark_bytes",
            "canary_pass", "sram_clean", "infer_cycles", "conv1_cycles", "conv2_cycles", "conv3_cycles",
            "gap_fc_cycles", "sram_reads", "sram_writes", "flash_dreads", "custom_ops", "pred_class"
        ])
        for r in all_results:
            writer.writerow([
                r["config"], r["placement"], r["weights_bytes"], r["sram_bytes"],
                r["stack_watermark_bytes"], r["canary_intact"], r["sram_oob_clean"],
                r["infer_cycles"], r["conv1_cycles"], r["conv2_cycles"], r["conv3_cycles"],
                r["gap_fc_cycles"], r["sram_reads"], r["sram_writes"],
                r["flash_dreads"], r["total_custom_ops"], r["pred_class"]
            ])
    print(f"Saved summary CSV to {summary_csv_path}")

if __name__ == "__main__":
    main()
