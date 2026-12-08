import json
import csv
from pathlib import Path

WORKDIR = Path("/mnt/d/vlsipak/research_paces_p0_rigorous/p04_16k_inference")

def main():
    with open(WORKDIR / "p04_inference_summary.json") as f:
        data = json.load(f)

    p_logic = 0.65e-3      # 0.65 mW post-layout FinFET standard-cell power
    e_sram_acc = 1.25e-12  # 1.25 pJ per SRAM access
    e_flash_acc = 12.5e-12 # 12.5 pJ per Flash read (10x SRAM access)

    # First find baseline
    int8_total_e = None
    for r in data:
        cyc = r["infer_cycles"]
        e_logic = cyc * 10e-9 * p_logic
        sram_tx = r["sram_reads"] + r["sram_writes"]
        e_sram = sram_tx * e_sram_acc
        flash_tx = r["flash_dreads"]
        e_flash = flash_tx * e_flash_acc
        total_e = e_logic + e_sram + e_flash
        if r["config"] == "int8_flash":
            int8_total_e = total_e

    rows = []
    print("=" * 110)
    print(f"{'Config':<38} | {'Cycles':<10} | {'Logic (uJ)':<10} | {'SRAM (uJ)':<9} | {'Flash (uJ)':<10} | {'Total (uJ)':<10} | {'vs INT8':<8}")
    print("=" * 110)

    for r in data:
        cyc = r["infer_cycles"]
        e_logic = cyc * 10e-9 * p_logic
        sram_tx = r["sram_reads"] + r["sram_writes"]
        e_sram = sram_tx * e_sram_acc
        flash_tx = r["flash_dreads"]
        e_flash = flash_tx * e_flash_acc
        total_e = e_logic + e_sram + e_flash
        pct_diff = ((total_e - int8_total_e) / int8_total_e) * 100
        desc = r["description"]

        print(f"{desc:<38} | {cyc:<10,} | {e_logic*1e6:<10.3f} | {e_sram*1e6:<9.3f} | {e_flash*1e6:<10.3f} | {total_e*1e6:<10.3f} | {pct_diff:>+7.1f}%")

        rows.append({
            "config": r["config"],
            "description": r["description"],
            "placement": r["placement"],
            "sram_bytes": r["sram_bytes"],
            "infer_cycles": cyc,
            "logic_energy_uj": e_logic * 1e6,
            "sram_energy_uj": e_sram * 1e6,
            "flash_energy_uj": e_flash * 1e6,
            "total_energy_uj": total_e * 1e6,
            "diff_vs_int8_flash_pct": pct_diff
        })

    print("=" * 110)

    with open(WORKDIR / "p04_energy_breakdown.json", "w") as f:
        json.dump(rows, f, indent=2)
    print(f"Saved energy breakdown to {WORKDIR / 'p04_energy_breakdown.json'}")

if __name__ == "__main__":
    main()
