import json
from scipy.stats import spearmanr, kendalltau

with open("/mnt/d/vlsipak/research_paces_p0_rigorous/p1_policy_selector_evaluation/p1_frontier_and_selector_results.json") as f:
    d = json.load(f)

all_81 = d["all_81_policies"]
feasible = [p for p in all_81 if p["fits_16k_sram"]]

# Compare ranking of BOPs vs true physical energy
bops_vals = [p["bops"] for p in feasible]
energy_vals = [p["total_energy_uj"] for p in feasible]

# Correlation
from scipy.stats import spearmanr
rho, pval = spearmanr(bops_vals, energy_vals)
print(f"Spearman rank correlation between BOPs proxy and true physical energy: {rho:.4f} (p-value: {pval:.2e})")

# Look at inversions where BOPs predicts lower cost but physical energy is higher
inversions = 0
total_pairs = 0
for i in range(len(feasible)):
    for j in range(i + 1, len(feasible)):
        total_pairs += 1
        bops_diff = feasible[i]["bops"] - feasible[j]["bops"]
        e_diff = feasible[i]["total_energy_uj"] - feasible[j]["total_energy_uj"]
        if (bops_diff > 0 and e_diff < 0) or (bops_diff < 0 and e_diff > 0):
            inversions += 1

print(f"BOPs vs Physical Energy pairwise ranking inversions: {inversions} / {total_pairs} ({inversions/total_pairs*100:.2f}%)")
