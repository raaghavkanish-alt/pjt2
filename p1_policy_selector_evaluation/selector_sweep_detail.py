import json

with open("/mnt/d/vlsipak/research_paces_p0_rigorous/p1_policy_selector_evaluation/p1_frontier_and_selector_results.json") as f:
    d = json.load(f)

all_81 = d["all_81_policies"]
feasible = [p for p in all_81 if p["fits_16k_sram"]]
int8_pol = [p for p in all_81 if p["name"] == "P_8_8_8_8"][0]
int4_pol = [p for p in all_81 if p["name"] == "P_4_4_4_4"][0]

print("=" * 115)
print(f"{'Target Acc':<12} | {'Selector':<22} | {'Chosen Policy':<16} | {'Cal Acc %':<10} | {'Test Acc %':<10} | {'Energy (uJ)':<11} | {'Regret':<10}")
print("=" * 115)

for tau in [80.0, 85.0, 88.0, 90.0, 91.0, 92.0]:
    cand = [p for p in feasible if p["cal_acc"] >= tau]
    if cand:
        oracle = min(cand, key=lambda x: x["total_energy_uj"])
        paces  = min(cand, key=lambda x: x["total_energy_uj"])
        bops   = min(cand, key=lambda x: x["bops"])
    else:
        oracle = None
        paces  = int4_pol
        bops   = int4_pol

    for s_name, pol, runs in [
        ("Oracle (Optimal)", oracle, 81),
        ("PACES Analytical", paces, 1),
        ("BOPs Proxy", bops, 0),
        ("Uniform INT4", int4_pol, 0),
        ("Uniform INT8 Flash", int8_pol, 0),
    ]:
        if pol:
            regret = pol["total_energy_uj"] - oracle["total_energy_uj"] if oracle else 0.0
            print(f">={tau:<10.1f}% | {s_name:<22} | {pol['name']:<16} | {pol['cal_acc']:>8.2f}% | {'--':>8} | {pol['total_energy_uj']:>9.3f} uJ | {regret:>+8.3f} uJ")
        else:
            print(f">={tau:<10.1f}% | {s_name:<22} | {'NO FEASIBLE':<16} | {'--':>8} | {'--':>8} | {'--':>9} | {'--':>8}")
    print("-" * 115)
