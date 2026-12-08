#!/usr/bin/env python3
"""
Figure 6 Generator: Filter Reuse Inflection Curve (R* ≈ 6.5)
Plots:
  (a) Cycles vs Reuse Level R for INT8 and INT4 (FULL & P4)
  (b) Component breakdown: Packing Invocations & Memory Transactions
"""

import csv
from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib as mpl
import numpy as np

# Configure IEEE style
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

CSV_PATH = Path("/mnt/d/vlsipak/research_paces_p0_rigorous/p03c_reuse_sweep/p03c_rtl_sweep_summary.csv")
OUT_DIR = Path("/mnt/d/vlsipak/research_paces_p0_rigorous/figures")

with open(CSV_PATH) as f:
    rows = list(csv.DictReader(f))

# Filter to base sweep (window 0, not sensitivity)
base_rows = [r for r in rows if r['is_sensitivity'] == 'False']

r_levels = [1, 2, 4, 8, 16]

int8_full_cyc = []
int8_p4_cyc = []
int4_full_cyc = []
int4_p4_cyc = []
int4_pack_calls = []
int4_mem_tx = []
int8_mem_tx = []

for r in r_levels:
    c8_f = next(x for x in base_rows if x['precision'] == 'INT8' and x['pressure'] == 'FULL' and int(x['reuse_level']) == r)
    c8_p = next(x for x in base_rows if x['precision'] == 'INT8' and x['pressure'] == 'P4' and int(x['reuse_level']) == r)
    c4_f = next(x for x in base_rows if x['precision'] == 'INT4' and x['pressure'] == 'FULL' and int(x['reuse_level']) == r)
    c4_p = next(x for x in base_rows if x['precision'] == 'INT4' and x['pressure'] == 'P4' and int(x['reuse_level']) == r)
    
    int8_full_cyc.append(int(c8_f['roi_cycles']) / 1000)
    int8_p4_cyc.append(int(c8_p['roi_cycles']) / 1000)
    int4_full_cyc.append(int(c4_f['roi_cycles']) / 1000)
    int4_p4_cyc.append(int(c4_p['roi_cycles']) / 1000)
    int4_pack_calls.append(int(c4_f['packing_invocations']))
    int4_mem_tx.append(int(c4_f['roi_mem_tx']) / 1000)
    int8_mem_tx.append(int(c8_f['roi_mem_tx']) / 1000)

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.4, 3.4))

# Subplot (a): Cycle Crossover Curve
ax1.plot(r_levels, int8_full_cyc, 's-', color='#1b9e77', linewidth=2, markersize=6, label='INT8 (FULL)')
ax1.plot(r_levels, int8_p4_cyc, 's--', color='#1b9e77', linewidth=1.5, markersize=5, alpha=0.7, label='INT8 (P4 spill)')
ax1.plot(r_levels, int4_full_cyc, 'o-', color='#d95f02', linewidth=2, markersize=6, label='INT4 (FULL)')
ax1.plot(r_levels, int4_p4_cyc, 'o--', color='#d95f02', linewidth=1.5, markersize=5, alpha=0.7, label='INT4 (P4 spill)')

# Highlight inflection zone (between 4 and 8, R* ≈ 6.5)
ax1.axvspan(5.5, 7.5, color='#fee08b', alpha=0.35, label='Inflection Zone ($R^* \\approx 6.5$)')
ax1.axvline(x=6.5, color='#d73027', linestyle=':', linewidth=1.5)
ax1.text(6.8, 110, '$R^* \\approx 6.5$\n(Break-Even)', color='#d73027', fontsize=9, fontweight='bold')

ax1.set_xscale('log', base=2)
ax1.set_xticks(r_levels)
ax1.get_xaxis().set_major_formatter(mpl.ticker.ScalarFormatter())
ax1.set_xlabel('Filter Reuse Factor ($R$ channels/window)')
ax1.set_ylabel('ROI Execution Cycles (x1,000)')
ax1.set_title('(a) Execution Cycles vs. Channel Reuse ($R$)', fontweight='bold')
ax1.legend(loc='upper right', frameon=True, fontsize=8)
ax1.grid(True, which='both', linestyle='--', alpha=0.4)

# Subplot (b): Memory Transactions & Packing Calls
x_pos = np.arange(len(r_levels))
width = 0.35

ax2.bar(x_pos - width/2, int8_mem_tx, width, label='INT8 Mem Tx (kWords)', color='#1b9e77', alpha=0.85, edgecolor='black', linewidth=0.5)
ax2.bar(x_pos + width/2, int4_mem_tx, width, label='INT4 Mem Tx (kWords)', color='#d95f02', alpha=0.85, edgecolor='black', linewidth=0.5)

ax2.set_xticks(x_pos)
ax2.set_xticklabels([f"R={r}" for r in r_levels])
ax2.set_xlabel('Filter Reuse Factor ($R$)')
ax2.set_ylabel('Total Memory Traffic (kTransactions)')
ax2.set_title('(b) Memory Traffic & Packing Overhead', fontweight='bold')

# Secondary axis for packing invocations
ax2_twin = ax2.twinx()
ax2_twin.plot(x_pos, int4_pack_calls, 'D-.', color='#7570b3', linewidth=1.8, markersize=5, label='Packing Calls')
ax2_twin.set_ylabel('Packing Calls per Window', color='#7570b3')
ax2_twin.tick_params(axis='y', labelcolor='#7570b3')
ax2_twin.set_ylim(0, 75)

# Combined legend for ax2
lines1, labels1 = ax2.get_legend_handles_labels()
lines2, labels2 = ax2_twin.get_legend_handles_labels()
ax2.legend(lines1 + lines2, labels1 + labels2, loc='upper right', frameon=True, fontsize=8)
ax2.grid(axis='y', linestyle='--', alpha=0.4)

plt.tight_layout()

# Save PDF & PNG
pdf_out = OUT_DIR / "fig6_reuse_inflection_curve.pdf"
png_out = OUT_DIR / "fig6_reuse_inflection_curve.png"
fig.savefig(pdf_out)
fig.savefig(png_out)
plt.close(fig)

print(f"Generated Figure 6:")
print(f"  PDF: {pdf_out}")
print(f"  PNG: {png_out}")
