import os, sys, subprocess, json, csv

BASE_DIR = "/mnt/d/vlsipak/research_paces_p0_rigorous/p03d_shape_validation"
SIM_EXE = os.path.join(BASE_DIR, "sim_p03d_pipeline")
VVP_BIN = "/home/kanish/bin/vvp"

CASES = [
    # Shape 2: K=32, S=8 (Narrower Filter: 128 dots * 32 = 4,096 MACs)
    {"shape": "shape2", "k_length": 32, "output_steps": 8, "precision": 8, "reuse_level": 4, "pressure": "full"},
    {"shape": "shape2", "k_length": 32, "output_steps": 8, "precision": 8, "reuse_level": 8, "pressure": "full"},
    {"shape": "shape2", "k_length": 32, "output_steps": 8, "precision": 4, "reuse_level": 4, "pressure": "full"},
    {"shape": "shape2", "k_length": 32, "output_steps": 8, "precision": 4, "reuse_level": 8, "pressure": "full"},
    # Shape 3: K=128, S=2 (Wider Filter / 2 Channels: 32 dots * 128 = 4,096 MACs)
    {"shape": "shape3", "k_length": 128, "output_steps": 2, "precision": 8, "reuse_level": 4, "pressure": "full"},
    {"shape": "shape3", "k_length": 128, "output_steps": 2, "precision": 8, "reuse_level": 8, "pressure": "full"},
    {"shape": "shape3", "k_length": 128, "output_steps": 2, "precision": 4, "reuse_level": 4, "pressure": "full"},
    {"shape": "shape3", "k_length": 128, "output_steps": 2, "precision": 4, "reuse_level": 8, "pressure": "full"},
]

results = []

print("================================================================================")
print("STARTING P0.3d SHAPE VALIDATION RTL SWEEP")
print("================================================================================")

for c in CASES:
    tag = f"{c['shape']}_int{c['precision']}_r{c['reuse_level']}_{c['pressure']}"
    fw_path = os.path.join(BASE_DIR, f"build_fw/fw_{tag}.hex")
    events_csv = os.path.join(BASE_DIR, f"events_{tag}.csv")
    sim_log = os.path.join(BASE_DIR, f"sim_{tag}.log")
    
    print(f"\nRunning {tag} ({c['shape']}, K={c['k_length']}, S={c['output_steps']}, Prec={c['precision']}, Reuse={c['reuse_level']})...")
    cmd = f"{VVP_BIN} {SIM_EXE} +firmware={fw_path} +events={events_csv} > {sim_log} 2>&1"
    res = subprocess.run(cmd, shell=True)
    
    if res.returncode != 0:
        print(f"  [ERROR] Simulation failed with returncode {res.returncode}. Log: {sim_log}")
        continue
        
    # Read metrics from events CSV
    ev_data = {}
    if os.path.exists(events_csv):
        with open(events_csv, 'r') as f:
            reader = csv.DictReader(f)
            for row in reader:
                ev_data = row
                break
                
    oracle_pass = False
    with open(sim_log, 'r') as f:
        log_txt = f.read()
        if "0xC0DEC0DE" in log_txt and "ORACLE VERIFICATION: PASS" in log_txt:
            oracle_pass = True
            
    res_entry = {
        "tag": tag,
        "shape": c["shape"],
        "k_length": c["k_length"],
        "output_steps": c["output_steps"],
        "precision": f"INT{c['precision']}",
        "reuse_level": c["reuse_level"],
        "pressure": c["pressure"].upper(),
        "packing_invocations": int(ev_data.get("roi_packing_invocations", 0)),
        "roi_cycles": int(ev_data.get("roi_cycles", 0)),
        "total_cycles": int(ev_data.get("total_cycles", 0)),
        "roi_mem_tx": int(ev_data.get("roi_mem_tx", 0)),
        "roi_insn_fetches": int(ev_data.get("roi_insn_fetches", 0)),
        "roi_dmem_reads": int(ev_data.get("roi_dmem_reads", 0)),
        "roi_dmem_writes": int(ev_data.get("roi_dmem_writes", 0)),
        "roi_custom_dots": int(ev_data.get("roi_custom_dots", 0)),
        "checksum": int(ev_data.get("checksum", 0)),
        "oracle_status_code": ev_data.get("oracle_status_code", ""),
        "oracle_pass": oracle_pass
    }
    results.append(res_entry)
    print(f"  [RESULT] ROI Cycles={res_entry['roi_cycles']}, Mem Tx={res_entry['roi_mem_tx']}, Oracle Pass={oracle_pass} ({res_entry['oracle_status_code']})")

# Save summary
summary_csv = os.path.join(BASE_DIR, "p03d_rtl_sweep_summary.csv")
with open(summary_csv, 'w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
    writer.writeheader()
    writer.writerows(results)

summary_json = os.path.join(BASE_DIR, "p03d_rtl_sweep_summary.json")
with open(summary_json, 'w') as f:
    json.dump(results, f, indent=2)

print(f"\nWrote summary to {summary_csv}")
