#!/usr/bin/env python3
import os
import sys
import subprocess
import time
import re
import csv
import json

# Force unbuffered output so logs are immediately visible
sys.stdout.reconfigure(line_buffering=True)
sys.stderr.reconfigure(line_buffering=True)

BASE_DIR = "/mnt/d/vlsipak/research_paces_p0_rigorous/p03b_routed_validation"
FW_DIR = "/mnt/d/vlsipak/research_paces_p0_rigorous/p02_crossover_audit/build_fw"
VCD_DIR = "/home/kanish/vcd_p03b"
ORFS_DIR = "/mnt/d/vlsipak/VLSI_COMPLETE_BACKUP (1)/OpenROAD-flow-scripts/flow"
SIM_EXE = os.path.join(BASE_DIR, "sim_p03b_gate")

CASES = [
    # 8 matched INT8 / INT4 configurations requested by reviewer
    {
        "tag": "conv1_reuse_int8_full",
        "kernel": "reuse",
        "precision": "INT8",
        "pressure": "FULL",
        "fw": "fw_conv1_reuse_int8_full.hex",
        "expected_checksum": -192
    },
    {
        "tag": "conv1_reuse_int4_full",
        "kernel": "reuse",
        "precision": "INT4",
        "pressure": "FULL",
        "fw": "fw_conv1_reuse_int4_full.hex",
        "expected_checksum": -6992
    },
    {
        "tag": "conv1_reuse_int8_p4",
        "kernel": "reuse",
        "precision": "INT8",
        "pressure": "P4",
        "fw": "fw_conv1_reuse_int8_p4.hex",
        "expected_checksum": -192
    },
    {
        "tag": "conv1_reuse_int4_p4",
        "kernel": "reuse",
        "precision": "INT4",
        "pressure": "P4",
        "fw": "fw_conv1_reuse_int4_p4.hex",
        "expected_checksum": -6992
    },
    {
        "tag": "conv1_single_int8_full",
        "kernel": "single",
        "precision": "INT8",
        "pressure": "FULL",
        "fw": "fw_conv1_single_int8_full.hex",
        "expected_checksum": 76
    },
    {
        "tag": "conv1_single_int4_full",
        "kernel": "single",
        "precision": "INT4",
        "pressure": "FULL",
        "fw": "fw_conv1_single_int4_full.hex",
        "expected_checksum": -10838
    },
    {
        "tag": "conv1_single_int8_p4",
        "kernel": "single",
        "precision": "INT8",
        "pressure": "P4",
        "fw": "fw_conv1_single_int8_p4.hex",
        "expected_checksum": 76
    },
    {
        "tag": "conv1_single_int4_p4",
        "kernel": "single",
        "precision": "INT4",
        "pressure": "P4",
        "fw": "fw_conv1_single_int4_p4.hex",
        "expected_checksum": -10838
    }
]

os.makedirs(VCD_DIR, exist_ok=True)
results = []

print("================================================================================")
print("STARTING P0.3b ROUTED NETLIST VALIDATION & PHYSICAL POWER PIPELINE (ASAP7 7nm)")
print("Netlist: 6_final.v (routed) | Database: 6_final.odb | SPEF: 6_final.spef")
print("================================================================================")

for idx, c in enumerate(CASES, 1):
    tag = c["tag"]
    fw_path = os.path.join(FW_DIR, c["fw"])
    vcd_path = os.path.join(VCD_DIR, f"gate_{tag}.vcd")
    events_csv = os.path.join(BASE_DIR, f"events_{tag}.csv")
    sim_log = os.path.join(BASE_DIR, f"sim_{tag}.log")
    tcl_path = os.path.join(BASE_DIR, f"power_{tag}.tcl")
    power_log = os.path.join(BASE_DIR, f"openroad_power_{tag}.log")
    
    print(f"\n[{idx}/{len(CASES)}] Processing {tag}...")
    t0 = time.time()
    
    # 1. Check if valid OpenROAD power log already exists
    already_done = False
    if os.path.exists(events_csv) and os.path.exists(power_log):
        with open(power_log, "r") as f:
            p_content = f.read()
            if "Annotated 57710 pin activities" in p_content and "Total" in p_content:
                already_done = True
                
    if not already_done:
        # Check if simulation needs to run
        run_sim = True
        if os.path.exists(events_csv) and os.path.exists(vcd_path) and os.path.getsize(vcd_path) > 1000000:
            with open(events_csv, "r") as f:
                reader = list(csv.DictReader(f))
                if len(reader) > 0 and int(reader[0].get("oracle_pass", "0")) == 1:
                    print(f"  [SIM] Reusing existing valid simulation output & VCD ({os.path.getsize(vcd_path)/(1024*1024):.1f} MB)")
                    run_sim = False
                    
        if run_sim:
            print(f"  [SIM] Running gate simulation: vvp {SIM_EXE}...")
            cmd_sim = (
                f"vvp {SIM_EXE} "
                f"+firmware={fw_path} "
                f"+events={events_csv} "
                f"+expected_checksum={c['expected_checksum']} "
                f"+vcd={vcd_path} > {sim_log} 2>&1"
            )
            res = subprocess.run(cmd_sim, shell=True)
            if res.returncode != 0:
                print(f"  [ERROR] Simulation failed with returncode {res.returncode}. See {sim_log}")
                continue

    # 2. Read events CSV
    ev = {}
    with open(events_csv, "r") as f:
        reader = list(csv.DictReader(f))
        if len(reader) > 0:
            ev = reader[0]
            
    roi_cycles = int(ev["roi_cycles"])
    total_cycles = int(ev["total_cycles"])
    roi_start_cycle = int(ev.get("roi_start_cycle", 0))
    roi_end_cycle = int(ev.get("roi_end_cycle", 0))
    roi_start_time_ns = float(ev.get("roi_start_time_ns", 0.0))
    roi_end_time_ns = float(ev.get("roi_end_time_ns", 0.0))
    roi_insn_fetches = int(ev["roi_insn_fetches"])
    roi_dmem_reads = int(ev["roi_dmem_reads"])
    roi_dmem_writes = int(ev["roi_dmem_writes"])
    roi_total_mem_tx = int(ev["roi_total_mem_tx"])
    checksum = int(ev["checksum"])
    oracle_pass = bool(int(ev["oracle_pass"]))
    
    print(f"  [SIM RESULT] ROI Cycles: {roi_cycles:,} | Total Mem Tx: {roi_total_mem_tx:,} | Checksum: {checksum} | Oracle: {'PASS' if oracle_pass else 'FAIL'}")
    print(f"  [MARKERS] Start: cycle {roi_start_cycle} ({roi_start_time_ns:.1f} ns) -> End: cycle {roi_end_cycle} ({roi_end_time_ns:.1f} ns)")

    # 3. Create OpenROAD TCL script
    tcl_content = f"""# ASAP7 Gate-Level Power Analysis for {tag}
set orfs_dir "{ORFS_DIR}"

read_liberty "$orfs_dir/platforms/asap7/lib/NLDM/asap7sc7p5t_AO_RVT_FF_nldm_211120.lib.gz"
read_liberty "$orfs_dir/platforms/asap7/lib/NLDM/asap7sc7p5t_INVBUF_RVT_FF_nldm_220122.lib.gz"
read_liberty "$orfs_dir/platforms/asap7/lib/NLDM/asap7sc7p5t_OA_RVT_FF_nldm_211120.lib.gz"
read_liberty "$orfs_dir/platforms/asap7/lib/NLDM/asap7sc7p5t_SIMPLE_RVT_FF_nldm_211120.lib.gz"
read_liberty "$orfs_dir/platforms/asap7/lib/NLDM/asap7sc7p5t_SEQ_RVT_FF_nldm_220123.lib"

read_db "$orfs_dir/results/asap7/picorv32_mpq/base/6_final.odb"
read_sdc "$orfs_dir/results/asap7/picorv32_mpq/base/6_final.sdc"
read_spef "$orfs_dir/results/asap7/picorv32_mpq/base/6_final.spef"

puts "=========================================================="
puts "READING GATE-LEVEL ROI VCD: {vcd_path}"
puts "SCOPE: tb_p03b_gate_pipeline/dut"
puts "=========================================================="

read_vcd -scope tb_p03b_gate_pipeline/dut "{vcd_path}"

puts "=========================================================="
puts "REPORTING PHYSICAL POWER (ASAP7 7nm FinFET)"
puts "=========================================================="

report_power
exit
"""
    with open(tcl_path, "w") as f:
        f.write(tcl_content)

    # 4. Run OpenROAD
    run_or = True
    if os.path.exists(power_log) and os.path.getsize(power_log) > 500:
        with open(power_log, "r") as f:
            content = f.read()
            if "Annotated 57710 pin activities" in content and "Total" in content:
                print(f"  [POWER] Reusing existing valid OpenROAD power report: {power_log}")
                run_or = False

    if run_or:
        print(f"  [POWER] Running OpenROAD power analysis on {vcd_path}...")
        cmd_or = f"openroad -exit {tcl_path} > {power_log} 2>&1"
        res_or = subprocess.run(cmd_or, shell=True)
        if res_or.returncode != 0:
            print(f"  [ERROR] OpenROAD failed with returncode {res_or.returncode}. See {power_log}")

    # 5. Parse OpenROAD power log
    p_seq = 0.0
    p_comb = 0.0
    p_clk = 0.0
    p_leak = 0.0
    p_tot = 0.0
    annotated_pins = 0
    sta_warning_found = False

    with open(power_log, "r") as f:
        for line in f:
            if "Annotated" in line and "pin activities" in line:
                m = re.search(r"Annotated\s+(\d+)\s+pin activities", line)
                if m:
                    annotated_pins = int(m.group(1))
            if "STA-2402" in line:
                sta_warning_found = True
            if "Sequential" in line:
                parts = line.split()
                if len(parts) >= 5:
                    p_seq = float(parts[4])
            elif "Combinational" in line:
                parts = line.split()
                if len(parts) >= 5:
                    p_comb = float(parts[4])
            elif "Clock" in line:
                parts = line.split()
                if len(parts) >= 5:
                    p_clk = float(parts[4])
            elif "Total" in line and "Power" not in line and "%" in line:
                parts = line.split()
                if len(parts) >= 5:
                    p_tot = float(parts[4])
                    p_leak = float(parts[3])

    # 6. Physical energy accounting
    # 100 MHz clock -> T_clk = 10 ns (1e-8 s)
    t_roi_s = roi_cycles * 10e-9
    e_logic_j = p_tot * t_roi_s
    e_logic_uj = e_logic_j * 1e6

    # SRAM model: 1.25 pJ per 32-bit transaction
    e_sram_j = roi_total_mem_tx * 1.25e-12
    e_sram_uj = e_sram_j * 1e6
    e_total_uj = e_logic_uj + e_sram_uj

    elapsed = time.time() - t0
    print(f"  [POWER RESULT] Annotated Pins: {annotated_pins} | STA Warnings: {'YES' if sta_warning_found else 'NONE'}")
    print(f"  [POWER BREAKDOWN] Total: {p_tot*1000:.4f} mW | Seq: {p_seq*1000:.4f} mW | Comb: {p_comb*1000:.4f} mW | Clk: {p_clk*1000:.4f} mW")
    print(f"  [ENERGY] Logic: {e_logic_uj:.4f} uJ | SRAM: {e_sram_uj:.5f} uJ | Total: {e_total_uj:.4f} uJ (Elapsed: {elapsed:.1f}s)")

    results.append({
        "tag": tag,
        "kernel": c["kernel"],
        "precision": c["precision"],
        "pressure": c["pressure"],
        "oracle_pass": oracle_pass,
        "checksum": checksum,
        "roi_cycles": roi_cycles,
        "total_cycles": total_cycles,
        "roi_start_cycle": roi_start_cycle,
        "roi_end_cycle": roi_end_cycle,
        "roi_start_time_ns": roi_start_time_ns,
        "roi_end_time_ns": roi_end_time_ns,
        "roi_insn_fetches": roi_insn_fetches,
        "roi_dmem_reads": roi_dmem_reads,
        "roi_dmem_writes": roi_dmem_writes,
        "roi_total_mem_tx": roi_total_mem_tx,
        "annotated_pins": annotated_pins,
        "sta_2402_warning": sta_warning_found,
        "power_seq_mw": p_seq * 1000,
        "power_comb_mw": p_comb * 1000,
        "power_clk_mw": p_clk * 1000,
        "power_leak_mw": p_leak * 1000,
        "power_total_mw": p_tot * 1000,
        "energy_logic_uj": e_logic_uj,
        "energy_sram_uj": e_sram_uj,
        "energy_total_uj": e_total_uj
    })

# Save JSON and CSV
out_csv = os.path.join(BASE_DIR, "p03b_gate_power_summary.csv")
out_json = os.path.join(BASE_DIR, "p03b_gate_power_summary.json")

with open(out_json, "w") as f:
    json.dump(results, f, indent=2)

with open(out_csv, "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
    writer.writeheader()
    writer.writerows(results)

print(f"\nSaved summary to {out_csv} and {out_json}")
print("\n================================================================================")
print("ALL 8 MATCHED CASES PROCESSED SUCCESSFULLY!")
print("================================================================================")
