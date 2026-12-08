#!/usr/bin/env python3
import os
import subprocess
import re
import json
import csv
import sys

base_dir = "/mnt/d/vlsipak/research_paces_p0_rigorous"
p02_dir = os.path.join(base_dir, "p02_crossover_audit")
p03_dir = os.path.join(base_dir, "p03_asap7_power")
orfs_dir = "/mnt/d/vlsipak/VLSI_COMPLETE_BACKUP (1)/OpenROAD-flow-scripts/flow"
vcd_dir = "/home/kanish/vcd_tmp"

os.makedirs(p03_dir, exist_ok=True)
os.makedirs(vcd_dir, exist_ok=True)

# 10 configurations covering matched reuse and single-filter
cases = [
    # 16-Filter Reuse (True Layer-1 Workload)
    {"kernel": "reuse", "prec": 8, "pressure": "full"},
    {"kernel": "reuse", "prec": 4, "pressure": "full"},
    {"kernel": "reuse", "prec": 8, "pressure": "p4"},
    {"kernel": "reuse", "prec": 4, "pressure": "p4"},
    {"kernel": "reuse", "prec": 2, "pressure": "full"},
    {"kernel": "reuse", "prec": 2, "pressure": "p4"},
    # Single-Filter (No Reuse Workload)
    {"kernel": "single", "prec": 8, "pressure": "full"},
    {"kernel": "single", "prec": 4, "pressure": "full"},
    {"kernel": "single", "prec": 8, "pressure": "p4"},
    {"kernel": "single", "prec": 4, "pressure": "p4"},
]

# Load P0.2 cycle and memory metrics
with open(os.path.join(p02_dir, "p02_summary.json"), "r") as f:
    p02_metrics = {r["tag"]: r for r in json.load(f)}

results = []

for c in cases:
    tag = f"conv1_{c['kernel']}_int{c['prec']}_{c['pressure']}"
    fw_hex = os.path.join(p02_dir, f"build_fw/fw_{tag}.hex")
    vcd_path = os.path.join(vcd_dir, f"gate_{tag}.vcd")
    log_vcd = os.path.join(p03_dir, f"vcd_gen_{tag}.log")
    tcl_path = os.path.join(p03_dir, f"power_{tag}.tcl")
    openroad_log = os.path.join(p03_dir, f"openroad_power_{tag}.log")
    
    m = p02_metrics.get(tag, {})
    roi_cycles = m.get("roi_cycles", 0)
    roi_fetches = m.get("roi_insn_fetches", 0)
    roi_dreads = m.get("roi_dmem_reads", 0)
    roi_dwrites = m.get("roi_dmem_writes", 0)
    
    print(f"\n=======================================================", flush=True)
    print(f"P0.3 ASAP7 ANALYSIS: {tag}", flush=True)
    print(f"=======================================================", flush=True)
    
    # Step 1: Generate VCD if not already generated
    if not os.path.exists(vcd_path) or os.path.getsize(vcd_path) == 0:
        print(f"Generating ROI VCD: {vcd_path}...", flush=True)
        cmd_sim = [
            "vvp", os.path.join(p02_dir, "sim_p02_pipeline"),
            f"+firmware={fw_hex}",
            f"+vcd={vcd_path}"
        ]
        with open(log_vcd, "w") as out_f:
            subprocess.run(cmd_sim, stdout=out_f, stderr=subprocess.STDOUT)
    else:
        print(f"Using existing VCD ({os.path.getsize(vcd_path)/(1024*1024):.1f} MB): {vcd_path}", flush=True)
        
    # Step 2: Write dedicated per-tag TCL script with exact hardcoded VCD path
    tcl_content = f"""# ASAP7 Power Analysis for {tag}
set orfs_dir "{orfs_dir}"

read_liberty "$orfs_dir/platforms/asap7/lib/NLDM/asap7sc7p5t_AO_RVT_FF_nldm_211120.lib.gz"
read_liberty "$orfs_dir/platforms/asap7/lib/NLDM/asap7sc7p5t_INVBUF_RVT_FF_nldm_220122.lib.gz"
read_liberty "$orfs_dir/platforms/asap7/lib/NLDM/asap7sc7p5t_OA_RVT_FF_nldm_211120.lib.gz"
read_liberty "$orfs_dir/platforms/asap7/lib/NLDM/asap7sc7p5t_SIMPLE_RVT_FF_nldm_211120.lib.gz"
read_liberty "$orfs_dir/platforms/asap7/lib/NLDM/asap7sc7p5t_SEQ_RVT_FF_nldm_220123.lib"

read_db "$orfs_dir/results/asap7/picorv32_mpq/base/6_final.odb"
read_sdc "$orfs_dir/results/asap7/picorv32_mpq/base/6_final.sdc"
read_spef "$orfs_dir/results/asap7/picorv32_mpq/base/6_final.spef"

puts "=========================================================="
puts "READING APPLICATION ROI VCD: {vcd_path}"
puts "SCOPE: tb_p02_pipeline/dut"
puts "=========================================================="

read_vcd -scope tb_p02_pipeline/dut "{vcd_path}"

puts "=========================================================="
puts "REPORTING PHYSICAL POWER (ASAP7 7nm FinFET)"
puts "=========================================================="

report_power
exit
"""
    with open(tcl_path, "w") as f:
        f.write(tcl_content)

    # Step 3: Run OpenROAD power analysis
    print(f"Running OpenROAD ASAP7 Power Analysis...", flush=True)
    cmd_or = ["openroad", tcl_path]
    with open(openroad_log, "w") as out_f:
        subprocess.run(cmd_or, stdout=out_f, stderr=subprocess.STDOUT)
        
    # Step 4: Parse OpenROAD report
    annotated_pins = 0
    p_seq = 0.0
    p_comb = 0.0
    p_clock = 0.0
    p_total = 0.0
    p_internal = 0.0
    p_switching = 0.0
    p_leakage = 0.0
    
    with open(openroad_log, "r") as f:
        for line in f:
            if "Annotated" in line and "pin activities" in line:
                m_pin = re.search(r"Annotated\s+(\d+)\s+pin activities", line)
                if m_pin:
                    annotated_pins = int(m_pin.group(1))
            if line.startswith("Sequential"):
                parts = line.split()
                p_seq = float(parts[4])
            if line.startswith("Combinational"):
                parts = line.split()
                p_comb = float(parts[4])
            if line.startswith("Clock"):
                parts = line.split()
                p_clock = float(parts[4])
            if line.startswith("Total"):
                parts = line.split()
                if len(parts) >= 5 and "Power" not in line:
                    p_internal = float(parts[1])
                    p_switching = float(parts[2])
                    p_leakage = float(parts[3])
                    p_total = float(parts[4])
                    
    # Step 5: Energy calculations
    # Clock period = 10 ns (100 MHz from 6_final.sdc)
    t_roi_s = roi_cycles * 10e-9
    
    # Standard-cell logic energy (microJoules)
    e_logic_uj = (p_total * t_roi_s) * 1e6
    
    # Modeled SRAM energy: 1.25 pJ per 32-bit transaction
    sram_tx = roi_fetches + roi_dreads + roi_dwrites
    e_sram_uj = (sram_tx * 1.25e-12) * 1e6
    
    # Total physical energy
    e_total_uj = e_logic_uj + e_sram_uj
    
    res = {
        "tag": tag,
        "kernel": c["kernel"],
        "precision": f"INT{c['prec']}",
        "pressure": c["pressure"].upper(),
        "roi_cycles": roi_cycles,
        "sram_transactions": sram_tx,
        "annotated_pins": annotated_pins,
        "power_logic_total_mw": p_total * 1e3,
        "power_internal_mw": p_internal * 1e3,
        "power_switching_mw": p_switching * 1e3,
        "power_leakage_mw": p_leakage * 1e3,
        "power_seq_mw": p_seq * 1e3,
        "power_comb_mw": p_comb * 1e3,
        "power_clock_mw": p_clock * 1e3,
        "energy_stdcell_logic_uj": e_logic_uj,
        "energy_modeled_sram_uj": e_sram_uj,
        "energy_total_uj": e_total_uj
    }
    
    print(f"Results for {tag}:", flush=True)
    print(f"  Annotated Pins: {annotated_pins}", flush=True)
    print(f"  Logic Power:    {res['power_logic_total_mw']:.4f} mW (Leakage: {res['power_leakage_mw']:.6f} mW)", flush=True)
    print(f"  ROI Cycles:     {roi_cycles:,} ({t_roi_s*1e6:.2f} us)", flush=True)
    print(f"  Logic Energy:   {res['energy_stdcell_logic_uj']:.5f} uJ", flush=True)
    print(f"  SRAM Energy:    {res['energy_modeled_sram_uj']:.5f} uJ (tx: {sram_tx:,})", flush=True)
    print(f"  Total Energy:   {res['energy_total_uj']:.5f} uJ", flush=True)
    
    results.append(res)

# Save JSON and CSV
with open(os.path.join(p03_dir, "p03_energy_results.json"), "w") as f:
    json.dump(results, f, indent=2)

with open(os.path.join(p03_dir, "p03_energy_results.csv"), "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
    writer.writeheader()
    writer.writerows(results)

print("\n=======================================================", flush=True)
print("GATE P0.3 COMPLETE: Results saved to p03_energy_results.json and .csv", flush=True)
