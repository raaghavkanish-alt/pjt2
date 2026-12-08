#!/usr/bin/env python3
"""
Figure 7 Generator: Cross-Shape Invariance and ASAP7 7nm Physical Power Breakdown
Plots:
  (a) Cycle and Total Energy Delta (% INT4 vs INT8) across K=32, 64, 128 at R=4 and R=8
  (b) ASAP7 7nm FinFET Standard-Cell Power Breakdown (Sequential, Combinational, Clock, Leakage)
"""

import os
from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib as mpl
import numpy as np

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

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.6, 3.4))

# Subplot (a): Delta % (INT4 vs INT8) across 3 shapes at R=4 and R=8
shapes = ['Narrow ($K=32$)', 'Baseline ($K=64$)', 'Deep ($K=128$)']
r4_cycle_deltas = [35.20, 29.16, 38.49]
r8_cycle_deltas = [-1.18, -5.77, -1.26]

r4_energy_deltas = [30.80, 23.90, np.nan] # K=128 routed not run (RTL cycle proxy)
r8_energy_deltas = [-3.49, -8.50, np.nan]

x = np.arange(len(shapes))
w = 0.35

rects1 = ax1.bar(x - w/2, r4_cycle_deltas, w, label='Reuse $R=4$ (INT8 Wins)', color='#d95f02', alpha=0.85, edgecolor='black', linewidth=0.5)
rects2 = ax1.bar(x + w/2, r8_cycle_deltas, w, label='Reuse $R=8$ (INT4 Wins)', color='#1b9e77', alpha=0.85, edgecolor='black', linewidth=0.5)

ax1.axhline(0, color='black', linewidth=1)
ax1.set_ylabel('Execution Cycle $\\Delta\\%$ (INT4 vs. INT8)')
ax1.set_title('(a) Cross-Shape Crossover Invariance ($4{,}096$ MACs)', fontweight='bold')
ax1.set_xticks(x)
ax1.set_xticklabels(shapes)
ax1.set_ylim(-15, 50)
ax1.legend(loc='upper right', frameon=True)
ax1.grid(axis='y', linestyle='--', alpha=0.4)

# Value labels on bars
for r in rects1:
    h = r.get_height()
    ax1.text(r.get_x() + r.get_width()/2., h + 1.5, f'+{h:.1f}%', ha='center', va='bottom', fontsize=8, fontweight='bold')
for r in rects2:
    h = r.get_height()
    ax1.text(r.get_x() + r.get_width()/2., h - 3.5, f'{h:.1f}%', ha='center', va='top', fontsize=8, fontweight='bold', color='#1b9e77')

# Subplot (b): ASAP7 7nm FinFET Power Breakdown for Shape 2
cases = ['INT8 R=4', 'INT8 R=8', 'INT4 R=4', 'INT4 R=8']
p_seq = [0.293, 0.293, 0.292, 0.293]
p_comb = [0.140, 0.140, 0.120, 0.125]
p_clk = [0.298, 0.298, 0.298, 0.298]
p_leak = [0.0015, 0.0015, 0.0015, 0.0015]

x2 = np.arange(len(cases))
w2 = 0.55

b1 = ax2.bar(x2, p_clk, w2, label='Clock Network', color='#2b83ba', edgecolor='black', linewidth=0.5)
b2 = ax2.bar(x2, p_seq, w2, bottom=p_clk, label='Sequential State', color='#fdae61', edgecolor='black', linewidth=0.5)
b3 = ax2.bar(x2, p_comb, w2, bottom=np.array(p_clk)+np.array(p_seq), label='Combinational Logic', color='#abdda4', edgecolor='black', linewidth=0.5)

ax2.set_ylabel('Power Dissipation (mW)')
ax2.set_title('(b) ASAP7 7nm FinFET Physical Power Breakdown', fontweight='bold')
ax2.set_xticks(x2)
ax2.set_xticklabels(cases, rotation=25, ha='right')
ax2.set_ylim(0, 0.95)
ax2.legend(loc='upper right', frameon=True, fontsize=8)
ax2.grid(axis='y', linestyle='--', alpha=0.4)

# Total power annotations
for i, tot in enumerate([0.731, 0.731, 0.710, 0.716]):
    ax2.text(x2[i], tot + 0.02, f'{tot:.3f} mW', ha='center', va='bottom', fontsize=8, fontweight='bold')

plt.tight_layout()
plt.savefig(OUT_DIR / "fig7_shape_invariance.pdf")
plt.savefig(OUT_DIR / "fig7_shape_invariance.png")
plt.close()
print(f"Generated fig7_shape_invariance at {OUT_DIR}")
