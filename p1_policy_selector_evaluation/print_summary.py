import json

with open("/mnt/d/vlsipak/research_paces_p0_rigorous/p1_policy_selector_evaluation/p1_frontier_and_selector_results.json") as f:
    d = json.load(f)

print("=== 5 NON-DOMINATED PARETO CANDIDATES ===")
for p in d["pareto_candidates"]:
    print(f"Policy: {p['name']:<12} | Cal Acc: {p['cal_acc']:6.2f}% | Energy: {p['total_energy_uj']:6.3f} uJ | Cycles: {p['cycles']:9,d} | SRAM: {p['total_sram_bytes']:5d} B | Logic: {p['logic_energy_uj']:6.3f} uJ | SRAM En: {p['sram_energy_uj']:6.3f} uJ | Flash En: {p['flash_energy_uj']:6.3f} uJ")

print("\n=== LOCKED CANDIDATE EVALUATION (IN-DIST & OOD) ===")
for p in d["locked_candidate_evaluation"]:
    ci = p.get('in_dist_ci95', [0, 0])
    print(f"Policy: {p['name']:<18} | In-Dist: {p['in_dist_acc']:6.2f}% (95% CI: [{ci[0]:.2f}, {ci[1]:.2f}]%) | F1: {p['macro_f1']:.4f} | OOD (0 HP): {p['ood_0hp_acc']:6.2f}% | SRAM: {p['sram_bytes']:5d} B (Fits: {p['fits_16k_sram']}) | Energy: {p['total_energy_uj']:6.3f} uJ")

print("\n=== SELECTOR REGRET AUDIT ===")
for r in d["selector_regret_audit"]:
    print(f"Target: {r['target_accuracy']:5.1f}% | Selector: {r['selector']:<18} | Policy: {r['chosen_policy']:<12} | Fits: {r['fits_16k_sram']!s:<5} | Test Acc: {r['test_acc']:6.2f}% | Energy: {r['energy_uj']:6.3f} uJ | Regret: {r['oracle_regret_uj']:+6.3f} uJ | Runs: {r['profiling_runs']}")
