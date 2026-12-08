#!/usr/bin/env python3
"""
Publication-Quality Figure Generator for PACES Research Paper
Generates high-resolution vector (PDF) and 300 DPI raster (PNG) figures:
  - Fig 1: Filter Reuse Crossover (Conv1 vs Conv2 across FULL/P4)
  - Fig 2: 81-Policy Pareto Frontier & 16 KiB Memory Boundary Cliff
  - Fig 3: BOPs Proxy vs. Physical Hardware Energy Inversion Scatter
  - Fig 4: Decision-Theoretic Selector Regret Benchmark
  - Fig 5: Locked Held-Out Confusion Matrices
"""

import json
from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib as mpl
import numpy as np

# Configure IEEE publication style
mpl.rcParams['font.family'] = 'serif'
mpl.rcParams['font.size'] = 10
mpl.rcParams['axes.labelsize'] = 11
mpl.rcParams['axes.titlesize'] = 11
mpl.rcParams['xtick.labelsize'] = 9
mpl.rcParams['ytick.labelsize'] = 9
mpl.rcParams['legend.fontsize'] = 9
mpl.rcParams['figure.titlesize'] = 12
mpl.rcParams['figure.dpi'] = 300
mpl.rcParams['savefig.dpi'] = 300
mpl.rcParams['savefig.bbox'] = 'tight'

OUT_DIR = Path("/mnt/d/vlsipak/research_paces_p0_rigorous/figures")
OUT_DIR.mkdir(parents=True, exist_ok=True)

DATA_PATH = Path("/mnt/d/vlsipak/research_paces_p0_rigorous/p1_policy_selector_evaluation/p1_frontier_and_selector_results.json")
with open(DATA_PATH) as f:
    results = json.load(f)

# ==============================================================================
# FIGURE 1: Crossover & Filter Reuse (Conv1 vs Conv2)
# ==============================================================================
print("Generating Fig 1: Crossover & Filter Reuse...")
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.2, 3.2))

# Subplot 1: Single-Filter Execution (Packing-bound inversion)
cases = ['INT8 FULL', 'INT8 P4', 'INT4 FULL', 'INT4 P4', 'INT2 FULL', 'INT2 P4']
c2_single = [14403, 14781, 7235, 7433, 3648, 3757] # Conv2 compute
c1_single = [125975, 130764, 130804, 133791, 130036, 131740] # Conv1 single-filter

x = np.arange(len(cases))
w = 0.35
ax1.bar(x - w/2, [c/1000 for c in c1_single], w, label='Conv1 (Single-Filter)', color='#d95f02', alpha=0.85, edgecolor='black', linewidth=0.5)
ax1.bar(x + w/2, [c/1000 for c in c2_single], w, label='Conv2 (16-Filter Reuse)', color='#1b9e77', alpha=0.85, edgecolor='black', linewidth=0.5)
ax1.set_ylabel('Execution Cycles (x1,000)')
ax1.set_title('(a) Single-Filter: Inversion in Conv1', fontweight='bold')
ax1.set_xticks(x)
ax1.set_xticklabels(cases, rotation=45, ha='right')
ax1.legend(loc='upper right', frameon=True)
ax1.grid(axis='y', linestyle='--', alpha=0.4)
ax1.annotate('INT4 > INT8\n(+3.8%)', xy=(2 - w/2, 130.804), xytext=(2 - w/2 - 0.4, 155),
             arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=4),
             fontsize=8, fontweight='bold', ha='center')

# Subplot 2: 16-Filter Reuse (Amortized Packing)
reuse_cases = ['INT8 FULL', 'INT8 P4', 'INT4 FULL', 'INT4 P4']
c1_reuse = [130172, 135240, 86524, 88435] # Conv1 16-filter reuse
x2 = np.arange(len(reuse_cases))
bars = ax2.bar(x2, [c/1000 for c in c1_reuse], 0.5, color='#7570b3', alpha=0.85, edgecolor='black', linewidth=0.5)
ax2.set_ylabel('Execution Cycles (x1,000)')
ax2.set_title('(b) 16-Filter Reuse: Monotonic Scaling Restored', fontweight='bold')
ax2.set_xticks(x2)
ax2.set_xticklabels(reuse_cases, rotation=45, ha='right')
ax2.grid(axis='y', linestyle='--', alpha=0.4)
ax2.annotate('-33.5% Cycles\n(-34.6% Energy)', xy=(2, 86.524), xytext=(2, 115),
             arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=4),
             fontsize=8, fontweight='bold', ha='center')

plt.tight_layout()
plt.savefig(OUT_DIR / "fig1_crossover_reuse.pdf")
plt.savefig(OUT_DIR / "fig1_crossover_reuse.png")
plt.close()

# ==============================================================================
# FIGURE 2: 81-Policy Pareto Frontier & 16 KiB Memory Cliff
# ==============================================================================
print("Generating Fig 2: 81-Policy Pareto Frontier...")
fig, ax = plt.subplots(figsize=(6.8, 3.8))

all_pols = results['all_81_policies']
sram_feasible = [p for p in all_pols if p['fits_16k_sram']]
sram_infeasible = [p for p in all_pols if not p['fits_16k_sram']]
pareto = results['pareto_candidates']

# Feasible in SRAM
ax.scatter([p['total_energy_uj'] for p in sram_feasible],
           [p['cal_acc'] for p in sram_feasible],
           color='#2b83ba', s=25, alpha=0.6, label='16 KiB SRAM Feasible (60 policies)')

# Infeasible in SRAM (Flash-Resident)
ax.scatter([p['total_energy_uj'] for p in sram_infeasible],
           [p['cal_acc'] for p in sram_infeasible],
           color='#d7191c', s=35, marker='x', alpha=0.8, label='Flash-Resident (>16 KiB SRAM, 21 policies)')

# Pareto line
pareto_sorted = sorted(pareto, key=lambda x: x['total_energy_uj'])
ax.step([p['total_energy_uj'] for p in pareto_sorted],
        [p['cal_acc'] for p in pareto_sorted],
        where='post', color='#1b9e77', linewidth=2.0, linestyle='-', label='Non-Dominated Pareto Frontier')
ax.scatter([p['total_energy_uj'] for p in pareto_sorted],
           [p['cal_acc'] for p in pareto_sorted],
           color='#1b9e77', s=70, edgecolor='black', zorder=5)

# Annotate key policies
ax.annotate('PACES Optimal\nP_8_4_4_4 (91.7%, 16.07 uJ)',
            xy=(16.065, 91.70), xytext=(17.5, 87),
            arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=4),
            fontsize=8, fontweight='bold')

ax.annotate('Uniform INT4\nP_4_4_4_4 (89.6%, 15.64 uJ)',
            xy=(15.643, 89.63), xytext=(12.0, 92),
            arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=4),
            fontsize=8)

ax.annotate('Uniform INT8 Flash\n(97.1%, 23.19 uJ, +44% Energy)',
            xy=(23.190, 97.10), xytext=(18.5, 99.5),
            arrowprops=dict(facecolor='#d7191c', shrink=0.05, width=1, headwidth=4),
            fontsize=8, fontweight='bold', color='#990000')

ax.annotate('INT2 Collapse\n(Acc ~58%)',
            xy=(11.080, 58.92), xytext=(12.5, 52),
            arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=4),
            fontsize=8)

ax.set_xlabel('Single-Sample Physical Inference Energy (uJ)')
ax.set_ylabel('Calibration Accuracy (%)')
ax.set_title('81-Policy Mixed-Precision Design Space & 16 KiB SRAM Boundary', fontweight='bold')
ax.grid(True, linestyle='--', alpha=0.4)
ax.legend(loc='lower right', frameon=True, fontsize=8)
ax.set_ylim([45, 102])

plt.tight_layout()
plt.savefig(OUT_DIR / "fig2_pareto_frontier.pdf")
plt.savefig(OUT_DIR / "fig2_pareto_frontier.png")
plt.close()

# ==============================================================================
# FIGURE 3: BOPs Proxy vs. Physical Hardware Energy Inversions
# ==============================================================================
print("Generating Fig 3: BOPs Proxy vs Hardware Energy...")
fig, ax = plt.subplots(figsize=(5.6, 3.6))

energies = [p['total_energy_uj'] for p in sram_feasible]
bops = [p['bops'] / 1e6 for p in sram_feasible]

ax.scatter(bops, energies, color='#386cb0', alpha=0.7, s=30, edgecolor='black', linewidth=0.5)

# Trend line
z = np.polyfit(bops, energies, 1)
p = np.poly1d(z)
x_vals = np.linspace(min(bops), max(bops), 100)
ax.plot(x_vals, p(x_vals), color='gray', linestyle='--', label=f'Linear Fit (rs = 0.7811, p < 1e-12)')

# Highlight an inversion pair
ax.plot([9.97, 10.05], [15.64, 15.22], color='#d7191c', linestyle='-', linewidth=2.0)
ax.scatter([9.97, 10.05], [15.64, 15.22], color='#d7191c', s=60, zorder=6)
ax.annotate('Inversion: Lower BOPs\nyet Higher Physical Energy!',
            xy=(10.01, 15.43), xytext=(12.5, 14.2),
            arrowprops=dict(facecolor='#d7191c', shrink=0.05, width=1, headwidth=4),
            fontsize=8, fontweight='bold', color='#990000')

ax.set_xlabel('Theoretical Bit-Operations (BOPs x10^6)')
ax.set_ylabel('Measured Physical Energy (uJ)')
ax.set_title('BOPs Proxy vs. True Hardware Energy (18.81% Inversions)', fontweight='bold')
ax.grid(True, linestyle='--', alpha=0.4)
ax.legend(loc='lower right', frameon=True)

plt.tight_layout()
plt.savefig(OUT_DIR / "fig3_bops_inversion.pdf")
plt.savefig(OUT_DIR / "fig3_bops_inversion.png")
plt.close()

# ==============================================================================
# FIGURE 4: Decision-Theoretic Selector Regret Benchmark
# ==============================================================================
print("Generating Fig 4: Selector Regret Benchmark...")
fig, ax = plt.subplots(figsize=(6.0, 3.4))

targets = [80.0, 85.0, 88.0, 90.0, 91.0]
paces_regret = [0.0, 0.0, 0.0, 0.0, 0.0]
int8_flash_regret = [7.546, 7.546, 7.546, 7.125, 7.125]
# INT4 regret is 0 up to 88%, then becomes infeasible at 90%
int4_regret = [0.0, 0.0, 0.0, 999.0, 999.0] # marker for infeasible

x = np.arange(len(targets))
w = 0.25

ax.bar(x - w, paces_regret, w, label='PACES Analytical (1 Profiling Run)', color='#1b9e77', edgecolor='black', linewidth=0.5)
ax.bar(x, [min(r, 8.0) for r in int8_flash_regret], w, label='Uniform INT8 Flash Baseline', color='#d7191c', alpha=0.85, edgecolor='black', linewidth=0.5)
ax.bar(x + w, [0.0 if r == 0.0 else 0.0 for r in int4_regret], w, label='Uniform INT4 SRAM Baseline', color='#2b83ba', alpha=0.85, edgecolor='black', linewidth=0.5)

# Annotate INT4 failure at >=90%
ax.annotate('FAILS\n(Acc < 90%)', xy=(3 + w, 0.1), xytext=(3 + w, 2.0),
            arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=4),
            fontsize=7, fontweight='bold', ha='center')
ax.annotate('FAILS\n(Acc < 91%)', xy=(4 + w, 0.1), xytext=(4 + w, 2.0),
            arrowprops=dict(facecolor='black', shrink=0.05, width=1, headwidth=4),
            fontsize=7, fontweight='bold', ha='center')

ax.set_ylabel('Oracle Energy Regret (uJ)')
ax.set_xlabel('Target Accuracy Constraint (%)')
ax.set_title('Selector Regret vs. Accuracy Constraint (PACES: 0.000 uJ Regret)', fontweight='bold')
ax.set_xticks(x)
ax.set_xticklabels([f'>={t:.0f}%' for t in targets])
ax.set_ylim([-0.2, 9.0])
ax.grid(axis='y', linestyle='--', alpha=0.4)
ax.legend(loc='upper left', frameon=True)

plt.tight_layout()
plt.savefig(OUT_DIR / "fig4_selector_regret.pdf")
plt.savefig(OUT_DIR / "fig4_selector_regret.png")
plt.close()

# ==============================================================================
# FIGURE 5: Locked Held-Out Confusion Matrices
# ==============================================================================
print("Generating Fig 5: Confusion Matrices...")
fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.8))

classes = ['Normal', 'IR', 'Ball', 'OR']
eval_candidates = results['locked_candidate_evaluation']

# Extract PACES Mixed-1 / P8444, INT4, INT2
cm_p8444 = None
cm_int4 = None
cm_int2 = None

for c in eval_candidates:
    if 'PACES Mixed-1' in c['name'] or 'P_8_4_4_4' in c['name']:
        cm_p8444 = np.array(c['confusion_matrix'])
    elif 'INT4' in c['name']:
        cm_int4 = np.array(c['confusion_matrix'])
    elif 'INT2' in c['name']:
        cm_int2 = np.array(c['confusion_matrix'])

def plot_cm(ax, cm, title, acc):
    im = ax.imshow(cm, interpolation='nearest', cmap=plt.cm.Blues)
    ax.set_title(f"{title}\nAcc: {acc:.1f}%", fontsize=9, fontweight='bold')
    tick_marks = np.arange(len(classes))
    ax.set_xticks(tick_marks)
    ax.set_yticks(tick_marks)
    ax.set_xticklabels(['N', 'IR', 'B', 'OR'], fontsize=8)
    ax.set_yticklabels(['N', 'IR', 'B', 'OR'], fontsize=8)
    
    thresh = cm.max() / 2.
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(j, i, format(cm[i, j], 'd'),
                    ha="center", va="center", fontsize=8,
                    color="white" if cm[i, j] > thresh else "black")

if cm_p8444 is not None:
    plot_cm(axes[0], cm_p8444, 'PACES Mixed (8/4/4/8)', 88.57)
    axes[0].set_ylabel('True Label')
    axes[0].set_xlabel('Predicted')

if cm_int4 is not None:
    plot_cm(axes[1], cm_int4, 'Uniform INT4', 86.12)
    axes[1].set_xlabel('Predicted')

if cm_int2 is not None:
    plot_cm(axes[2], cm_int2, 'Uniform INT2', 57.55)
    axes[2].set_xlabel('Predicted')

plt.tight_layout()
plt.savefig(OUT_DIR / "fig5_confusion_matrices.pdf")
plt.savefig(OUT_DIR / "fig5_confusion_matrices.png")
plt.close()

print(f"Successfully generated all 5 publication figures in {OUT_DIR}")
