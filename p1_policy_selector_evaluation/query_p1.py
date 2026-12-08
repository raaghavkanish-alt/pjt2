import json

with open("/mnt/d/vlsipak/research_paces_p0_rigorous/p1_policy_selector_evaluation/p1_frontier_and_selector_results.json") as f:
    d = json.load(f)

print("Layer Sensitivity:")
for s in d["layer_sensitivity"]:
    print(f"  {s['ablation']:<16} : Cal Acc = {s['cal_acc']:>6.2f}% (Delta = {s['delta_pct']:>+6.2f}%)")

print("\nPACES Mixed-1 vs P_8_4_4_4 vs P_4_4_4_4:")
for p in d["all_81_policies"]:
    if p["name"] in ["P_8_4_4_8", "P_8_4_4_4", "P_4_4_4_4", "P_8_8_8_8"]:
        print(f"  {p['name']:<12} : Cal Acc = {p['cal_acc']:>6.2f}%, SRAM = {p['total_sram_bytes']} B, Fits 16K = {p['fits_16k_sram']}, Energy = {p['total_energy_uj']:.3f} uJ, BOPs = {p['bops']:,}")
