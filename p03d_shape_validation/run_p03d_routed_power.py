import os, sys, subprocess, json, csv, time, re
import concurrent.futures

sys.stdout.reconfigure(line_buffering=True)
sys.stderr.reconfigure(line_buffering=True)

BASE_DIR = "/mnt/d/vlsipak/research_paces_p0_rigorous/p03d_shape_validation"
VCD_DIR = "/home/kanish/vcd_p03d"
ORFS_DIR = "/mnt/d/vlsipak/VLSI_COMPLETE_BACKUP (1)/OpenROAD-flow-scripts/flow"
SIM_EXE = os.path.join(BASE_DIR, "sim_p03d_gate")
VVP_BIN = "/home/kanish/bin/vvp"
OPENROAD_BIN = "/home/kanish/bin/openroad"

os.makedirs(VCD_DIR, exist_ok=True)

ROUTED_CASES = [
    {"shape": "shape2", "tag": "shape2_int8_r4_full", "precision": "INT8", "reuse_level": 4, "k_length": 32, "output_steps": 8, "expected_checksum": 364},
    {"shape": "shape2", "tag": "shape2_int8_r8_full", "precision": "INT8", "reuse_level": 8, "k_length": 32, "output_steps": 8, "expected_checksum": 364},
    {"shape": "shape2", "tag": "shape2_int4_r4_full", "precision": "INT4", "reuse_level": 4, "k_length": 32, "output_steps": 8, "expected_checksum": 80},
    {"shape": "shape2", "tag": "shape2_int4_r8_full", "precision": "INT4", "reuse_level": 8, "k_length": 32, "output_steps": 8, "expected_checksum": 80},
]

CLOCK_PERIOD_NS = 10.0
SRAM_ENERGY_PER_TX_PJ = 1.25

def run_gate_sim(c):
    tag = c["tag"]
    fw_path = os.path.join(BASE_DIR, f"build_fw/fw_{tag}.hex")
    events_csv = os.path.join(BASE_DIR, f"events_gate_{tag}.csv")
    vcd_path = os.path.join(VCD_DIR, f"gate_{tag}.vcd")
    sim_log = os.path.join(BASE_DIR, f"sim_gate_{tag}.log")

    print(f"  [START SIM] {tag} (Reuse={c['reuse_level']}, Prec={c['precision']})...")
    cmd_sim = f"{VVP_BIN} {SIM_EXE} +firmware={fw_path} +events={events_csv} +vcd={vcd_path} +expected_checksum={c['expected_checksum']} > {sim_log} 2>&1"
    t0 = time.time()
    res = subprocess.run(cmd_sim, shell=True)
    dt = time.time() - t0
    if res.returncode != 0:
        print(f"  [ERROR SIM] {tag} failed (rc={res.returncode}). See {sim_log}")
        return tag, False, dt
    print(f"  [DONE SIM] {tag} completed in {dt:.1f}s")
    return tag, True, dt

def run_power_analysis(c):
    tag = c["tag"]
    vcd_path = os.path.join(VCD_DIR, f"gate_{tag}.vcd")
    tcl_path = os.path.join(BASE_DIR, f"power_{tag}.tcl")
    power_log = os.path.join(BASE_DIR, f"openroad_power_{tag}.log")
    events_csv = os.path.join(BASE_DIR, f"events_gate_{tag}.csv")
    sim_log = os.path.join(BASE_DIR, f"sim_gate_{tag}.log")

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

    print(f"  [START POWER] {tag} on OpenROAD...")
    t0 = time.time()
    cmd_power = f"{OPENROAD_BIN} {tcl_path} > {power_log} 2>&1"
    res_power = subprocess.run(cmd_power, shell=True)
    dt = time.time() - t0

    # Clean up VCD immediately to conserve disk space
    if os.path.exists(vcd_path):
        os.remove(vcd_path)

    if res_power.returncode != 0:
        print(f"  [ERROR POWER] OpenROAD failed for {tag} (rc={res_power.returncode}). See {power_log}")
        return None

    # Parse events CSV
    ev = {}
    with open(events_csv, "r") as f:
        reader = list(csv.DictReader(f))
        if reader:
            ev = reader[0]

    roi_cycles = int(ev["roi_cycles"])
    total_cycles = int(ev["total_cycles"])
    roi_insn_fetches = int(ev["roi_insn_fetches"])
    roi_dmem_reads = int(ev["roi_dmem_reads"])
    roi_dmem_writes = int(ev["roi_dmem_writes"])
    roi_total_mem_tx = int(ev.get("roi_total_mem_tx", roi_insn_fetches + roi_dmem_reads + roi_dmem_writes))
    packing_invocations = int(ev.get("captured_packing_invocations", 0))
    checksum = int(ev.get("checksum", 0))

    oracle_pass = False
    with open(sim_log, "r") as f:
        s_txt = f.read()
        if "0xC0DEC0DE" in s_txt and "ORACLE VERIFICATION: PASS" in s_txt:
            oracle_pass = True

    # Parse OpenROAD power log
    p_seq, p_comb, p_clk, p_leak, p_total = 0.0, 0.0, 0.0, 0.0, 0.0
    annotated_pins = 0
    sta_2402_warning = False

    with open(power_log, "r") as f:
        for line in f:
            if "Annotated" in line and "pin activities" in line:
                m = re.search(r"Annotated\s+(\d+)\s+pin activities", line)
                if m:
                    annotated_pins = int(m.group(1))
            if "STA-2402" in line:
                sta_2402_warning = True
            if line.strip().startswith("Sequential"):
                parts = line.split()
                p_seq = float(parts[1]) * 1000.0
            elif line.strip().startswith("Combinational"):
                parts = line.split()
                p_comb = float(parts[1]) * 1000.0
            elif line.strip().startswith("Clock"):
                parts = line.split()
                p_clk = float(parts[1]) * 1000.0
            elif line.strip().startswith("Total"):
                parts = line.split()
                p_leak = float(parts[2]) * 1000.0
                p_total = float(parts[3]) * 1000.0

    time_s = roi_cycles * (CLOCK_PERIOD_NS * 1e-9)
    energy_logic_uj = (p_total * 1e-3) * time_s * 1e6
    energy_sram_uj = (roi_total_mem_tx * SRAM_ENERGY_PER_TX_PJ) * 1e-6
    energy_total_uj = energy_logic_uj + energy_sram_uj

    print(f"  [DONE POWER] {tag} in {dt:.1f}s: P_total={p_total:.4f} mW, E_logic={energy_logic_uj:.4f} uJ, E_sram={energy_sram_uj:.5f} uJ, E_total={energy_total_uj:.4f} uJ, Oracle={oracle_pass} ({annotated_pins} pins, STA-2402={sta_2402_warning})")

    return {
        "tag": tag,
        "shape": c["shape"],
        "k_length": c["k_length"],
        "output_steps": c["output_steps"],
        "precision": c["precision"],
        "reuse_level": c["reuse_level"],
        "packing_invocations": packing_invocations,
        "oracle_pass": oracle_pass,
        "checksum": checksum,
        "roi_cycles": roi_cycles,
        "total_cycles": total_cycles,
        "roi_insn_fetches": roi_insn_fetches,
        "roi_dmem_reads": roi_dmem_reads,
        "roi_dmem_writes": roi_dmem_writes,
        "roi_total_mem_tx": roi_total_mem_tx,
        "annotated_pins": annotated_pins,
        "sta_2402_warning": sta_2402_warning,
        "power_seq_mw": p_seq,
        "power_comb_mw": p_comb,
        "power_clk_mw": p_clk,
        "power_leak_mw": p_leak,
        "power_total_mw": p_total,
        "energy_logic_uj": energy_logic_uj,
        "energy_sram_uj": energy_sram_uj,
        "energy_total_uj": energy_total_uj
    }

def main():
    print("================================================================================")
    print("STARTING P0.3d SHAPE 2 (K=32, S=8, 4096 MACs) SELECTIVE ROUTED POWER ANALYSIS")
    print("ASAP7 7nm FinFET Standard-Cell Analysis via OpenROAD + Gate VCD Replay")
    print("Parallel Gate Simulation (4 workers) + Sequential OpenROAD Power Analysis")
    print("================================================================================")

    t_start = time.time()

    # Step 1: Run 4 gate simulations in parallel
    print("\n>>> PHASE 1: Launching 4 gate simulations concurrently...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = {executor.submit(run_gate_sim, c): c for c in ROUTED_CASES}
        for future in concurrent.futures.as_completed(futures):
            c = futures[future]
            try:
                tag, success, dt = future.result()
            except Exception as e:
                print(f"Exception during simulation of {c['tag']}: {e}")

    # Step 2: Run OpenROAD power analysis sequentially (to ensure clean memory usage)
    print("\n>>> PHASE 2: Running OpenROAD physical power analysis sequentially...")
    summary_data = []
    for c in ROUTED_CASES:
        res = run_power_analysis(c)
        if res:
            summary_data.append(res)

    # Write summary files
    summary_csv = os.path.join(BASE_DIR, "p03d_routed_power_summary.csv")
    with open(summary_csv, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(summary_data[0].keys()))
        writer.writeheader()
        writer.writerows(summary_data)

    summary_json = os.path.join(BASE_DIR, "p03d_routed_power_summary.json")
    with open(summary_json, "w") as f:
        json.dump(summary_data, f, indent=2)

    total_time = time.time() - t_start
    print(f"\n================================================================================")
    print(f"P0.3d Routed Power Complete in {total_time:.1f}s ({total_time/60.0:.2f} min)!")
    print(f"Wrote summary to {summary_csv}")
    print(f"================================================================================")

if __name__ == "__main__":
    main()
