#!/usr/bin/env python3
import os
import subprocess
import time
import re
import csv
import json

BASE_DIR = "/mnt/d/vlsipak/research_paces_p0_rigorous/p03_gate_level_power"
FW_DIR = "/mnt/d/vlsipak/research_paces_p0_rigorous/p02_crossover_audit/build_fw"
VCD_DIR = "/home/kanish/vcd_gate_tmp"
ORFS_DIR = "/mnt/d/vlsipak/VLSI_COMPLETE_BACKUP (1)/OpenROAD-flow-scripts/flow"

SIM_EXE = os.path.join(BASE_DIR, "sim_p03_gate")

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
    },
    # Also include INT2 reuse cases for complete crossover analysis
    {
        "tag": "conv1_reuse_int2_full",
        "kernel": "reuse",
        "precision": "INT2",
        "pressure": "FULL",
        "fw": "fw_conv1_reuse_int2_full.hex",
        "expected_checksum": 474
    },
    {
        "tag": "conv1_reuse_int2_p4",
        "kernel": "reuse",
        "precision": "INT2",
        "pressure": "P4",
        "fw": "fw_conv1_reuse_int2_p4.hex",
        "expected_checksum": 474
    }
]

os.makedirs(VCD_DIR, exist_ok=True)
results = []

print("================================================================================")
print("STARTING GATE-LEVEL SIMULATION & PHYSICAL POWER PIPELINE (ASAP7 7nm)")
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
    
    # -------------------------------------------------------------
    # Step 1: Gate-Level Netlist Simulation with Icarus Verilog
    # -------------------------------------------------------------
    sim_cmd = [
        "vvp", SIM_EXE,
        f"+firmware={fw_path}",
        f"+events={events_csv}",
        f"+expected_checksum={c['expected_checksum']}",
        f"+vcd={vcd_path}"
    ]
    
    print(f"  -> Simulating routed netlist to generate gate VCD...")
    with open(sim_log, "w") as fp:
        res = subprocess.run(sim_cmd, stdout=fp, stderr=subprocess.STDOUT)
    
    if res.returncode != 0:
        print(f"  [ERROR] Simulation failed with code {res.returncode}. See {sim_log}")
        continue
    
    with open(sim_log, "r") as fp:
        sim_output = fp.read()
    
    if "ORACLE VERIFICATION: PASS" not in sim_output:
        print(f"  [ERROR] Oracle verification failed for {tag}! See {sim_log}")
        continue
    
    # Parse event metrics from events_csv
    with open(events_csv, "r") as fp:
        reader = csv.DictReader(fp)
        events = next(reader)
    
    roi_cycles = int(events["roi_cycles"])
    roi_fetches = int(events["roi_insn_fetches"])
    roi_reads = int(events["roi_dmem_reads"])
    roi_writes = int(events["roi_dmem_writes"])
    roi_sram_accesses = roi_fetches + roi_reads + roi_writes
    
    vcd_size_mb = os.path.getsize(vcd_path) / (1024 * 1024)
    print(f"  [PASS] Gate simulation verified! ROI cycles: {roi_cycles:,}, VCD: {vcd_size_mb:.1f} MB")
    
    # -------------------------------------------------------------
    # Step 2: Generate Dedicated OpenROAD Power TCL Script
    # -------------------------------------------------------------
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
puts "SCOPE: tb_p03_gate_pipeline/dut"
puts "=========================================================="

read_vcd -scope tb_p03_gate_pipeline/dut "{vcd_path}"

puts "=========================================================="
puts "REPORTING PHYSICAL POWER (ASAP7 7nm FinFET)"
puts "=========================================================="

report_power
exit
"""
    with open(tcl_path, "w") as fp:
        fp.write(tcl_content)
    
    # -------------------------------------------------------------
    # Step 3: Run OpenROAD Power Analysis via Docker
    # -------------------------------------------------------------
    print(f"  -> Annotating gate switching activity in OpenROAD...")
    openroad_cmd = ["openroad", tcl_path]
    with open(power_log, "w") as fp:
        res = subprocess.run(openroad_cmd, stdout=fp, stderr=subprocess.STDOUT)
    
    with open(power_log, "r") as fp:
        openroad_output = fp.read()
    
    # Parse annotated pin count
    m_pins = re.search(r"Annotated\s+(\d+)\s+pin activities", openroad_output)
    annotated_pins = int(m_pins.group(1)) if m_pins else 0
    
    # Check for STA convergence warning
    converged = "power activity propagation through registers did not converge" not in openroad_output
    
    # Parse power table
    # Format: Total                  5.19e-04   2.04e-04   1.47e-06   7.24e-04 100.0%
    m_pwr = re.search(r"Total\s+([0-9.e+-]+)\s+([0-9.e+-]+)\s+([0-9.e+-]+)\s+([0-9.e+-]+)", openroad_output)
    if not m_pwr:
        print(f"  [ERROR] Could not parse power table from {power_log}")
        continue
    
    p_internal = float(m_pwr.group(1))
    p_switching = float(m_pwr.group(2))
    p_leakage = float(m_pwr.group(3))
    p_total = float(m_pwr.group(4))
    
    # Parse Sequential, Combinational, Clock power
    m_seq = re.search(r"Sequential\s+([0-9.e+-]+)\s+([0-9.e+-]+)\s+([0-9.e+-]+)\s+([0-9.e+-]+)", openroad_output)
    m_comb = re.search(r"Combinational\s+([0-9.e+-]+)\s+([0-9.e+-]+)\s+([0-9.e+-]+)\s+([0-9.e+-]+)", openroad_output)
    m_clk = re.search(r"Clock\s+([0-9.e+-]+)\s+([0-9.e+-]+)\s+([0-9.e+-]+)\s+([0-9.e+-]+)", openroad_output)
    
    p_seq = float(m_seq.group(4)) if m_seq else 0.0
    p_comb = float(m_comb.group(4)) if m_comb else 0.0
    p_clock = float(m_clk.group(4)) if m_clk else 0.0
    
    # -------------------------------------------------------------
    # Step 4: Energy Accounting
    # -------------------------------------------------------------
    # Clock period = 10 ns (100 MHz)
    # E_logic = P_total (W) * roi_cycles * 10e-9 (s) = Joules
    # Convert to uJ: * 1e6
    e_logic_uj = p_total * roi_cycles * 10e-9 * 1e6
    
    # Modeled SRAM Energy: 1.25 pJ per 32-bit transaction
    # Convert to uJ: 1.25e-6 uJ per transaction
    e_sram_uj = roi_sram_accesses * 1.25e-6
    
    e_total_uj = e_logic_uj + e_sram_uj
    
    elapsed = time.time() - t0
    print(f"  [PASS] Annotated {annotated_pins:,} pins (Converged: {converged})")
    print(f"         Power: {p_total*1e3:.4f} mW (Seq: {p_seq*1e3:.4f}, Comb: {p_comb*1e3:.4f}, Clk: {p_clock*1e3:.4f})")
    print(f"         E_logic: {e_logic_uj:.4f} uJ | E_sram: {e_sram_uj:.4f} uJ | E_total: {e_total_uj:.4f} uJ ({elapsed:.1f}s)")
    
    results.append({
        "tag": tag,
        "kernel": c["kernel"],
        "precision": c["precision"],
        "pressure": c["pressure"],
        "roi_cycles": roi_cycles,
        "annotated_pins": annotated_pins,
        "converged": converged,
        "p_total_mw": p_total * 1e3,
        "p_seq_mw": p_seq * 1e3,
        "p_comb_mw": p_comb * 1e3,
        "p_clock_mw": p_clock * 1e3,
        "p_internal_mw": p_internal * 1e3,
        "p_switching_mw": p_switching * 1e3,
        "p_leakage_mw": p_leakage * 1e3,
        "e_logic_uj": e_logic_uj,
        "roi_sram_accesses": roi_sram_accesses,
        "e_sram_uj": e_sram_uj,
        "e_total_uj": e_total_uj,
        "checksum": c["expected_checksum"]
    })

# Save results to CSV and JSON
csv_out = os.path.join(BASE_DIR, "gate_power_summary.csv")
with open(csv_out, "w", newline="") as fp:
    writer = csv.DictWriter(fp, fieldnames=list(results[0].keys()))
    writer.writeheader()
    writer.writerows(results)

json_out = os.path.join(BASE_DIR, "gate_power_summary.json")
with open(json_out, "w") as fp:
    json.dump(results, fp, indent=2)

print("\n================================================================================")
print(f"GATE-LEVEL PHYSICAL POWER ANALYSIS COMPLETED SUCCESSFULLY!")
print(f"Saved summary to {csv_out} and {json_out}")
print("================================================================================")
