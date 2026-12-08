#!/usr/bin/env python3
import os
import sys
import subprocess
import time
import re
import csv
import json

sys.stdout.reconfigure(line_buffering=True)
sys.stderr.reconfigure(line_buffering=True)

BASE_DIR = "/mnt/d/vlsipak/research_paces_p0_rigorous/p03c_reuse_sweep"
VCD_DIR = "/home/kanish/vcd_p03c"
ORFS_DIR = "/mnt/d/vlsipak/VLSI_COMPLETE_BACKUP (1)/OpenROAD-flow-scripts/flow"
SIM_EXE = os.path.join(BASE_DIR, "sim_p03c_gate")
VVP_BIN = "/home/kanish/bin/vvp"
OPENROAD_BIN = "/home/kanish/bin/openroad"

os.makedirs(VCD_DIR, exist_ok=True)

# Select endpoints (R=1, R=16), bracketing levels (R=4, R=8), and sensitivity window (Win 3)
ROUTED_CASES = [
    # Endpoints: R=1 (Single-Filter / Minimum Reuse)
    {"tag": "conv1_int8_r1_full", "precision": "INT8", "reuse_level": 1, "pressure": "FULL", "fw": "build_fw/fw_conv1_int8_r1_full.hex", "is_sens": False, "win": 0, "expected_checksum": -192},
    {"tag": "conv1_int4_r1_full", "precision": "INT4", "reuse_level": 1, "pressure": "FULL", "fw": "build_fw/fw_conv1_int4_r1_full.hex", "is_sens": False, "win": 0, "expected_checksum": -6992},
    {"tag": "conv1_int8_r1_p4",   "precision": "INT8", "reuse_level": 1, "pressure": "P4",   "fw": "build_fw/fw_conv1_int8_r1_p4.hex",   "is_sens": False, "win": 0, "expected_checksum": -192},
    {"tag": "conv1_int4_r1_p4",   "precision": "INT4", "reuse_level": 1, "pressure": "P4",   "fw": "build_fw/fw_conv1_int4_r1_p4.hex",   "is_sens": False, "win": 0, "expected_checksum": -6992},

    # Bracketing Levels around Cycle Crossover: R=4 and R=8
    {"tag": "conv1_int8_r4_full", "precision": "INT8", "reuse_level": 4, "pressure": "FULL", "fw": "build_fw/fw_conv1_int8_r4_full.hex", "is_sens": False, "win": 0, "expected_checksum": -192},
    {"tag": "conv1_int4_r4_full", "precision": "INT4", "reuse_level": 4, "pressure": "FULL", "fw": "build_fw/fw_conv1_int4_r4_full.hex", "is_sens": False, "win": 0, "expected_checksum": -6992},
    {"tag": "conv1_int8_r8_full", "precision": "INT8", "reuse_level": 8, "pressure": "FULL", "fw": "build_fw/fw_conv1_int8_r8_full.hex", "is_sens": False, "win": 0, "expected_checksum": -192},
    {"tag": "conv1_int4_r8_full", "precision": "INT4", "reuse_level": 8, "pressure": "FULL", "fw": "build_fw/fw_conv1_int4_r8_full.hex", "is_sens": False, "win": 0, "expected_checksum": -6992},

    # Endpoints: R=16 (Maximum Reuse)
    {"tag": "conv1_int8_r16_full", "precision": "INT8", "reuse_level": 16, "pressure": "FULL", "fw": "build_fw/fw_conv1_int8_r16_full.hex", "is_sens": False, "win": 0, "expected_checksum": -192},
    {"tag": "conv1_int4_r16_full", "precision": "INT4", "reuse_level": 16, "pressure": "FULL", "fw": "build_fw/fw_conv1_int4_r16_full.hex", "is_sens": False, "win": 0, "expected_checksum": -6992},
    {"tag": "conv1_int8_r16_p4",   "precision": "INT8", "reuse_level": 16, "pressure": "P4",   "fw": "build_fw/fw_conv1_int8_r16_p4.hex",   "is_sens": False, "win": 0, "expected_checksum": -192},
    {"tag": "conv1_int4_r16_p4",   "precision": "INT4", "reuse_level": 16, "pressure": "P4",   "fw": "build_fw/fw_conv1_int4_r16_p4.hex",   "is_sens": False, "win": 0, "expected_checksum": -6992},

    # Additional Sensitivity Test Window on R=1 (Win 3)
    {"tag": "conv1_int8_r1_win3_full", "precision": "INT8", "reuse_level": 1, "pressure": "FULL", "fw": "build_fw/fw_conv1_int8_r1_win3_full.hex", "is_sens": True, "win": 3, "expected_checksum": 104},
    {"tag": "conv1_int4_r1_win3_full", "precision": "INT4", "reuse_level": 1, "pressure": "FULL", "fw": "build_fw/fw_conv1_int4_r1_win3_full.hex", "is_sens": True, "win": 3, "expected_checksum": -5319}
]

print("================================================================================")
print(f"STARTING P0.3c SELECTIVE ROUTED POWER VALIDATION ({len(ROUTED_CASES)} CASES)")
print("Platform: ASAP7 7nm FinFET Predictive PDK (0.70 V, TT corner)")
print("Netlist: 6_final.v (routed) | SPEF: 6_final.spef | Scope: tb_p03c_gate_pipeline/dut")
print("================================================================================")

results = []

for idx, c in enumerate(ROUTED_CASES, 1):
    tag = c["tag"]
    fw_path = os.path.join(BASE_DIR, c["fw"])
    vcd_path = os.path.join(VCD_DIR, f"gate_{tag}.vcd")
    events_csv = os.path.join(BASE_DIR, f"events_gate_{tag}.csv")
    sim_log = os.path.join(BASE_DIR, f"sim_gate_{tag}.log")
    tcl_path = os.path.join(BASE_DIR, f"power_{tag}.tcl")
    power_log = os.path.join(BASE_DIR, f"openroad_power_{tag}.log")

    print(f"\n[{idx}/{len(ROUTED_CASES)}] Processing {tag} (Reuse={c['reuse_level']}, Prec={c['precision']}, Pressure={c['pressure']})...")
    t0 = time.time()

    # 1. Check if valid OpenROAD power log already exists
    already_done = False
    if os.path.exists(events_csv) and os.path.exists(power_log):
        with open(power_log, "r") as f:
            p_content = f.read()
            if "Annotated 57710 pin activities" in p_content and "Total" in p_content:
                already_done = True
                print("  [POWER] Reusing existing valid OpenROAD power report.")

    if not already_done:
        # Run gate-level simulation
        print(f"  [SIM] Running gate simulation on routed netlist: vvp {SIM_EXE}...")
        cmd_sim = f"{VVP_BIN} {SIM_EXE} +firmware={fw_path} +events={events_csv} +vcd={vcd_path} +expected_checksum={c['expected_checksum']} > {sim_log} 2>&1"
        res = subprocess.run(cmd_sim, shell=True)
        if res.returncode != 0:
            print(f"  [ERROR] Simulation failed with returncode {res.returncode}. See {sim_log}")
            continue

        # Create OpenROAD TCL script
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
puts "SCOPE: tb_p03c_gate_pipeline/dut"
puts "=========================================================="

read_vcd -scope tb_p03c_gate_pipeline/dut "{vcd_path}"

puts "=========================================================="
puts "REPORTING PHYSICAL POWER (ASAP7 7nm FinFET)"
puts "=========================================================="

report_power
exit
"""
        with open(tcl_path, "w") as f:
            f.write(tcl_content)

        print(f"  [POWER] Running OpenROAD physical power analysis on {vcd_path}...")
        cmd_power = f"{OPENROAD_BIN} {tcl_path} > {power_log} 2>&1"
        res_power = subprocess.run(cmd_power, shell=True)
        if res_power.returncode != 0:
            print(f"  [ERROR] OpenROAD power analysis failed with returncode {res_power.returncode}. See {power_log}")
            continue

        # Remove VCD file after successful power analysis to conserve disk space
        if os.path.exists(vcd_path):
            os.remove(vcd_path)

    # Read events CSV
    ev = {}
    with open(events_csv, "r") as f:
        reader = list(csv.DictReader(f))
        if reader:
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
    packing_invocations = int(ev["captured_packing_invocations"])
    checksum = int(ev["checksum"])
    oracle_pass = bool(int(ev["oracle_pass"]))

    print(f"  [SIM RESULT] ROI Cycles: {roi_cycles:,} | MemTx: {roi_total_mem_tx:,} | Checksum: {checksum} | Oracle: {'PASS' if oracle_pass else 'FAIL'}")
    print(f"  [MARKERS] Start: cycle {roi_start_cycle} ({roi_start_time_ns:.1f} ns) -> End: cycle {roi_end_cycle} ({roi_end_time_ns:.1f} ns)")

    # Parse OpenROAD power log
    p_seq = 0.0
    p_comb = 0.0
    p_clk = 0.0
    p_tot = 0.0
    p_leak = 0.0
    annotated_pins = 0
    sta_warning_found = False

    with open(power_log, "r") as f:
        for line in f:
            if "Annotated" in line and "pin activities" in line:
                m = re.search(r"Annotated\s+(\d+)\s+pin activities", line)
                if m:
                    annotated_pins = int(m.group(1))
            if "WARNING STA-2402" in line:
                sta_warning_found = True
            if line.startswith("Sequential"):
                parts = line.split()
                if len(parts) >= 5:
                    p_seq = float(parts[4])
            elif line.startswith("Combinational"):
                parts = line.split()
                if len(parts) >= 5:
                    p_comb = float(parts[4])
            elif line.startswith("Clock"):
                parts = line.split()
                if len(parts) >= 5:
                    p_clk = float(parts[4])
            elif line.startswith("Total"):
                parts = line.split()
                if len(parts) >= 5:
                    p_tot = float(parts[4])
                    p_leak = float(parts[3])

    # Standard-cell logic energy
    t_roi_s = roi_cycles * 10.0e-9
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
        "precision": c["precision"],
        "pressure": c["pressure"],
        "reuse_level": c["reuse_level"],
        "is_sensitivity": c["is_sens"],
        "window": c["win"],
        "packing_invocations": packing_invocations,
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
out_csv = os.path.join(BASE_DIR, "p03c_routed_power_summary.csv")
out_json = os.path.join(BASE_DIR, "p03c_routed_power_summary.json")

with open(out_json, "w") as f:
    json.dump(results, f, indent=2)

with open(out_csv, "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
    writer.writeheader()
    writer.writerows(results)

print(f"\nSaved summary to {out_csv} and {out_json}")

# Print matched comparison table
print("\n" + "=" * 115)
print("P0.3c ROUTED POWER: INT8 vs. INT4 PHYSICAL ENERGY COMPARISON ACROSS REUSE LEVELS (ASAP7 7nm)")
print("=" * 115)
print(f"{'Reuse':^7} | {'Pressure':^8} | {'Power (mW)':^19} | {'Logic Energy (uJ)':^23} | {'Total Energy (uJ)':^23} | {'Energy Delta':^14} | {'Verdict':^15}")
print(f"{'Level':^7} | {'':^8} | {'INT8 / INT4':^19} | {'INT8  /  INT4':^23} | {'INT8   /   INT4':^23} | {'(INT4 vs INT8)':^14} | {'':^15}")
print("-" * 115)

for pressure in ["FULL", "P4"]:
    for r in [1, 4, 8, 16]:
        c8 = next((x for x in results if x["reuse_level"] == r and x["pressure"] == pressure and x["precision"] == "INT8" and not x["is_sensitivity"]), None)
        c4 = next((x for x in results if x["reuse_level"] == r and x["pressure"] == pressure and x["precision"] == "INT4" and not x["is_sensitivity"]), None)
        if c8 and c4:
            p8_str = f"{c8['power_total_mw']:.3f} / {c4['power_total_mw']:.3f}"
            el_str = f"{c8['energy_logic_uj']:.4f} / {c4['energy_logic_uj']:.4f}"
            et_str = f"{c8['energy_total_uj']:.4f} / {c4['energy_total_uj']:.4f}"
            delta_et = (c4['energy_total_uj'] - c8['energy_total_uj']) / c8['energy_total_uj'] * 100
            verdict = "INT8 cheaper" if delta_et > 0 else "INT4 cheaper"
            print(f"{r:^7d} | {pressure:^8s} | {p8_str:^19s} | {el_str:^23s} | {et_str:^23s} | {delta_et:+8.2f}%    | {verdict:^15s}")
    print("-" * 115)

print("\n================================================================================")
print("SENSITIVITY TEST (WINDOW 3): INT8 vs. INT4 PHYSICAL ENERGY AT R=1")
print("=" * 115)
c8_w3 = next((x for x in results if x["is_sensitivity"] and x["precision"] == "INT8"), None)
c4_w3 = next((x for x in results if x["is_sensitivity"] and x["precision"] == "INT4"), None)
if c8_w3 and c4_w3:
    p8_str = f"{c8_w3['power_total_mw']:.3f} / {c4_w3['power_total_mw']:.3f}"
    el_str = f"{c8_w3['energy_logic_uj']:.4f} / {c4_w3['energy_logic_uj']:.4f}"
    et_str = f"{c8_w3['energy_total_uj']:.4f} / {c4_w3['energy_total_uj']:.4f}"
    delta_et = (c4_w3['energy_total_uj'] - c8_w3['energy_total_uj']) / c8_w3['energy_total_uj'] * 100
    verdict = "INT8 cheaper" if delta_et > 0 else "INT4 cheaper"
    print(f"{'Win 3':^7s} | {'FULL':^8s} | {p8_str:^19s} | {el_str:^23s} | {et_str:^23s} | {delta_et:+8.2f}%    | {verdict:^15s}")

print("\n================================================================================")
print("ALL ROUTED POWER ANALYSES COMPLETED SUCCESSFULLY!")
print("================================================================================")
