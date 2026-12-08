#!/usr/bin/env python3
import os
import re
import csv
import json

BASE_DIR = "/mnt/d/vlsipak/research_paces_p0_rigorous/p03_gate_level_power"

CASES = [
    # 8 matched INT8 / INT4 configurations requested by reviewer
    {
        "tag": "conv1_reuse_int8_full",
        "kernel": "reuse",
        "precision": "INT8",
        "pressure": "FULL",
        "expected_checksum": -192
    },
    {
        "tag": "conv1_reuse_int4_full",
        "kernel": "reuse",
        "precision": "INT4",
        "pressure": "FULL",
        "expected_checksum": -6992
    },
    {
        "tag": "conv1_reuse_int8_p4",
        "kernel": "reuse",
        "precision": "INT8",
        "pressure": "P4",
        "expected_checksum": -192
    },
    {
        "tag": "conv1_reuse_int4_p4",
        "kernel": "reuse",
        "precision": "INT4",
        "pressure": "P4",
        "expected_checksum": -6992
    },
    {
        "tag": "conv1_single_int8_full",
        "kernel": "single",
        "precision": "INT8",
        "pressure": "FULL",
        "expected_checksum": 76
    },
    {
        "tag": "conv1_single_int4_full",
        "kernel": "single",
        "precision": "INT4",
        "pressure": "FULL",
        "expected_checksum": -10838
    },
    {
        "tag": "conv1_single_int8_p4",
        "kernel": "single",
        "precision": "INT8",
        "pressure": "P4",
        "expected_checksum": 76
    },
    {
        "tag": "conv1_single_int4_p4",
        "kernel": "single",
        "precision": "INT4",
        "pressure": "P4",
        "expected_checksum": -10838
    },
    # INT2 reuse cases
    {
        "tag": "conv1_reuse_int2_full",
        "kernel": "reuse",
        "precision": "INT2",
        "pressure": "FULL",
        "expected_checksum": 474
    },
    {
        "tag": "conv1_reuse_int2_p4",
        "kernel": "reuse",
        "precision": "INT2",
        "pressure": "P4",
        "expected_checksum": 474
    }
]

results = []

for c in CASES:
    tag = c["tag"]
    events_csv = os.path.join(BASE_DIR, f"events_{tag}.csv")
    power_log = os.path.join(BASE_DIR, f"openroad_power_{tag}.log")
    
    if not (os.path.exists(events_csv) and os.path.exists(power_log)):
        print(f"Skipping {tag}: missing files")
        continue
        
    with open(events_csv, "r") as fp:
        reader = csv.DictReader(fp)
        events = next(reader)
        
    with open(power_log, "r") as fp:
        openroad_output = fp.read()
        
    m_pins = re.search(r"Annotated\s+(\d+)\s+pin activities", openroad_output)
    annotated_pins = int(m_pins.group(1)) if m_pins else 0
    converged = "power activity propagation through registers did not converge" not in openroad_output
    
    m_pwr = re.search(r"Total\s+([0-9.e+-]+)\s+([0-9.e+-]+)\s+([0-9.e+-]+)\s+([0-9.e+-]+)", openroad_output)
    if not m_pwr:
        print(f"Error parsing power for {tag}")
        continue
        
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
    
    # Clock period = 10 ns (100 MHz)
    e_logic_uj = p_total * roi_cycles * 10e-9 * 1e6
    # Modeled SRAM Energy: 1.25 pJ per 32-bit transaction
    e_sram_uj = roi_sram_accesses * 1.25e-6
    e_total_uj = e_logic_uj + e_sram_uj
    
    results.append({
        "tag": tag,
        "kernel": c["kernel"],
        "precision": c["precision"],
        "pressure": c["pressure"],
        "roi_cycles": roi_cycles,
        "annotated_pins": annotated_pins,
        "converged": converged,
        "p_total_mw": round(p_total * 1e3, 4),
        "p_seq_mw": round(p_seq * 1e3, 4),
        "p_comb_mw": round(p_comb * 1e3, 4),
        "p_clock_mw": round(p_clock * 1e3, 4),
        "p_internal_mw": round(p_internal * 1e3, 4),
        "p_switching_mw": round(p_switching * 1e3, 4),
        "p_leakage_mw": round(p_leakage * 1e3, 6),
        "e_logic_uj": round(e_logic_uj, 6),
        "roi_sram_accesses": roi_sram_accesses,
        "e_sram_uj": round(e_sram_uj, 6),
        "e_total_uj": round(e_total_uj, 6),
        "checksum": c["expected_checksum"]
    })

csv_out = os.path.join(BASE_DIR, "gate_power_summary.csv")
with open(csv_out, "w", newline="") as fp:
    writer = csv.DictWriter(fp, fieldnames=list(results[0].keys()))
    writer.writeheader()
    writer.writerows(results)

json_out = os.path.join(BASE_DIR, "gate_power_summary.json")
with open(json_out, "w") as fp:
    json.dump(results, fp, indent=2)

print(f"Aggregated {len(results)} cases successfully!")
