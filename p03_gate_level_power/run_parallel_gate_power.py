#!/usr/bin/env python3
import os
import subprocess
import time
import re
import csv
import json
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE_DIR = "/mnt/d/vlsipak/research_paces_p0_rigorous/p03_gate_level_power"
FW_DIR = "/mnt/d/vlsipak/research_paces_p0_rigorous/p02_crossover_audit/build_fw"
VCD_DIR = "/home/kanish/vcd_gate_tmp"
ORFS_DIR = "/mnt/d/vlsipak/VLSI_COMPLETE_BACKUP (1)/OpenROAD-flow-scripts/flow"

SIM_EXE = os.path.join(BASE_DIR, "sim_p03_gate")
VVP_BIN = "/home/kanish/bin/vvp"
OPENROAD_BIN = "/home/kanish/bin/openroad"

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
    # INT2 cases for complete crossover analysis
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
    },
    {
        "tag": "conv1_single_int2_full",
        "kernel": "single",
        "precision": "INT2",
        "pressure": "FULL",
        "fw": "fw_conv1_single_int2_full.hex",
        "expected_checksum": -477
    },
    {
        "tag": "conv1_single_int2_p4",
        "kernel": "single",
        "precision": "INT2",
        "pressure": "P4",
        "fw": "fw_conv1_single_int2_p4.hex",
        "expected_checksum": -477
    }
]

os.makedirs(VCD_DIR, exist_ok=True)

openroad_lock = threading.Lock()
save_lock = threading.Lock()
results_dict = {}

def parse_existing_result(c):
    tag = c["tag"]
    events_csv = os.path.join(BASE_DIR, f"events_{tag}.csv")
    power_log = os.path.join(BASE_DIR, f"openroad_power_{tag}.log")
    
    if not (os.path.exists(events_csv) and os.path.exists(power_log)):
        return None
        
    try:
        with open(events_csv, "r") as fp:
            reader = csv.DictReader(fp)
            events = next(reader)
            
        with open(power_log, "r") as fp:
            openroad_output = fp.read()
            
        m_pins = re.search(r"Annotated\s+(\d+)\s+pin activities", openroad_output)
        if not m_pins:
            return None
        annotated_pins = int(m_pins.group(1))
        converged = "power activity propagation through registers did not converge" not in openroad_output
        
        m_pwr = re.search(r"Total\s+([0-9.e+-]+)\s+([0-9.e+-]+)\s+([0-9.e+-]+)\s+([0-9.e+-]+)", openroad_output)
        if not m_pwr:
            return None
            
        p_internal = float(m_pwr.group(1))
        p_switching = float(m_pwr.group(2))
        p_leakage = float(m_pwr.group(3))
        p_total = float(m_pwr.group(4))
        
        m_seq = re.search(r"Sequential\s+([0-9.e+-]+)\s+([0-9.e+-]+)\s+([0-9.e+-]+)\s+([0-9.e+-]+)", openroad_output)
        m_comb = re.search(r"Combinational\s+([0-9.e+-]+)\s+([0-9.e+-]+)\s+([0-9.e+-]+)\s+([0-9.e+-]+)", openroad_output)
        m_clk = re.search(r"Clock\s+([0-9.e+-]+)\s+([0-9.e+-]+)\s+([0-9.e+-]+)\s+([0-9.e+-]+)", openroad_output)
        
        p_seq = float(m_seq.group(4)) if m_seq else 0.0
        p_comb = float(m_comb.group(4)) if m_comb else 0.0
        p_clock = float(m_clk.group(4)) if m_clk else 0.0
        
        roi_cycles = int(events["roi_cycles"])
        roi_fetches = int(events["roi_insn_fetches"])
        roi_reads = int(events["roi_dmem_reads"])
        roi_writes = int(events["roi_dmem_writes"])
        roi_sram_accesses = roi_fetches + roi_reads + roi_writes
        
        e_logic_uj = p_total * roi_cycles * 10e-9 * 1e6
        e_sram_uj = roi_sram_accesses * 1.25e-6
        e_total_uj = e_logic_uj + e_sram_uj
        
        return {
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
        }
    except Exception as e:
        print(f"Error parsing existing {tag}: {e}")
        return None

def save_all_results():
    with save_lock:
        ordered_results = []
        for c in CASES:
            if c["tag"] in results_dict:
                ordered_results.append(results_dict[c["tag"]])
                
        if not ordered_results:
            return
            
        csv_out = os.path.join(BASE_DIR, "gate_power_summary.csv")
        with open(csv_out, "w", newline="") as fp:
            writer = csv.DictWriter(fp, fieldnames=list(ordered_results[0].keys()))
            writer.writeheader()
            writer.writerows(ordered_results)

        json_out = os.path.join(BASE_DIR, "gate_power_summary.json")
        with open(json_out, "w") as fp:
            json.dump(ordered_results, fp, indent=2)

def run_single_case(c):
    tag = c["tag"]
    fw_path = os.path.join(FW_DIR, c["fw"])
    vcd_path = os.path.join(VCD_DIR, f"gate_{tag}.vcd")
    events_csv = os.path.join(BASE_DIR, f"events_{tag}.csv")
    sim_log = os.path.join(BASE_DIR, f"sim_{tag}.log")
    tcl_path = os.path.join(BASE_DIR, f"power_{tag}.tcl")
    power_log = os.path.join(BASE_DIR, f"openroad_power_{tag}.log")
    
    t0 = time.time()
    print(f"[{tag}] Starting gate-level simulation...")
    
    sim_cmd = [
        VVP_BIN, SIM_EXE,
        f"+firmware={fw_path}",
        f"+events={events_csv}",
        f"+expected_checksum={c['expected_checksum']}",
        f"+vcd={vcd_path}"
    ]
    
    with open(sim_log, "w") as fp:
        res = subprocess.run(sim_cmd, stdout=fp, stderr=subprocess.STDOUT)
        
    if res.returncode != 0:
        print(f"[{tag}] ERROR: Simulation failed with code {res.returncode}. See {sim_log}")
        return None
        
    with open(sim_log, "r") as fp:
        sim_output = fp.read()
        
    if "ORACLE VERIFICATION: PASS" not in sim_output:
        print(f"[{tag}] ERROR: Oracle verification failed! See {sim_log}")
        return None
        
    vcd_size_mb = os.path.getsize(vcd_path) / (1024 * 1024) if os.path.exists(vcd_path) else 0
    print(f"[{tag}] Gate simulation PASS! ({vcd_size_mb:.1f} MB VCD). Waiting for OpenROAD slot...")
    
    # Run OpenROAD under lock
    with openroad_lock:
        print(f"[{tag}] Running OpenROAD physical power analysis...")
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
            
        openroad_cmd = [OPENROAD_BIN, tcl_path]
        with open(power_log, "w") as fp:
            res_or = subprocess.run(openroad_cmd, stdout=fp, stderr=subprocess.STDOUT)
            
        if res_or.returncode != 0:
            print(f"[{tag}] ERROR: OpenROAD failed with code {res_or.returncode}! See {power_log}")
            
        # Clean up VCD to save disk space
        if res_or.returncode == 0 and os.path.exists(vcd_path):
            try:
                os.remove(vcd_path)
            except Exception:
                pass
                
    # Parse result
    parsed = parse_existing_result(c)
    if parsed:
        results_dict[tag] = parsed
        save_all_results()
        elapsed = time.time() - t0
        print(f"[{tag}] COMPLETE in {elapsed:.1f}s | Pins: {parsed['annotated_pins']} | Power: {parsed['p_total_mw']:.4f} mW | E_total: {parsed['e_total_uj']:.4f} uJ")
    else:
        print(f"[{tag}] ERROR: Failed to parse OpenROAD power output!")
    return parsed

def main():
    print("================================================================================")
    print("PARALLEL GATE-LEVEL SIMULATION & PHYSICAL POWER PIPELINE (ASAP7 7nm)")
    print("================================================================================")
    
    # Check completed cases first
    pending = []
    for c in CASES:
        tag = c["tag"]
        res = parse_existing_result(c)
        if res:
            results_dict[tag] = res
            print(f"[CACHED] {tag:25s} | Pins: {res['annotated_pins']} | Power: {res['p_total_mw']:.4f} mW | E_total: {res['e_total_uj']:.4f} uJ")
        else:
            pending.append(c)
            
    save_all_results()
    print(f"\nCached cases: {len(results_dict)}/{len(CASES)}. Pending cases to execute: {len(pending)}")
    
    if not pending:
        print("All cases already completed!")
        return

    # Execute pending cases in parallel
    workers = min(6, len(pending))
    print(f"Executing {len(pending)} pending cases with {workers} parallel workers...\n")
    
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(run_single_case, c): c["tag"] for c in pending}
        for future in as_completed(futures):
            tag = futures[future]
            try:
                future.result()
            except Exception as e:
                print(f"[{tag}] Exception occurred: {e}")
                
    save_all_results()
    print("\n================================================================================")
    print("ALL GATE-LEVEL POWER SIMULATIONS AND ANALYSES COMPLETED!")
    print(f"Total results recorded: {len(results_dict)}/{len(CASES)}")
    print("================================================================================")

if __name__ == "__main__":
    main()
