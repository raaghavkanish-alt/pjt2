import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib as mpl

mpl.rcParams['font.family'] = 'serif'
mpl.rcParams['font.size'] = 10
mpl.rcParams['figure.dpi'] = 300
mpl.rcParams['savefig.dpi'] = 300
mpl.rcParams['savefig.bbox'] = 'tight'

rpt_path = '/home/kanish/vdd_voltage.rpt'
inst_path = '/home/kanish/inst_positions.csv'
out_dir = '/mnt/d/vlsipak/research_paces_p0_rigorous/figures'
out_artifact_dir = '/mnt/c/Users/kanis/.gemini/antigravity/brain/a6e3ceae-e630-4ca9-91b8-6a4421b6ae50/figures'

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.6, 3.4))

# Subplot 1: IR Drop Heatmap
df_v = pd.read_csv(rpt_path)
v_supply = df_v['Voltage'].max()
df_v['ir_drop_mv'] = (v_supply - df_v['Voltage']) * 1000.0

# 2D binning of IR drop
grid_size = 50
x_bins = np.linspace(0, 83.3, grid_size + 1)
y_bins = np.linspace(0, 83.3, grid_size + 1)

ir_grid, _, _ = np.histogram2d(df_v['X location'], df_v['Y location'], bins=[x_bins, y_bins], weights=df_v['ir_drop_mv'])
counts, _, _ = np.histogram2d(df_v['X location'], df_v['Y location'], bins=[x_bins, y_bins])
with np.errstate(divide='ignore', invalid='ignore'):
    ir_grid_avg = np.where(counts > 0, ir_grid / counts, 0.0)

im1 = ax1.imshow(ir_grid_avg.T, origin='lower', extent=[0, 83.3, 0, 83.3], cmap='plasma')
cbar1 = fig.colorbar(im1, ax=ax1, fraction=0.046, pad=0.04)
cbar1.set_label('IR Drop (mV)')
ax1.set_xlabel('Die X Position (μm)')
ax1.set_ylabel('Die Y Position (μm)')
ax1.set_title('(a) ASAP7 7nm Power Grid IR Drop (VDD)', fontweight='bold')

# Subplot 2: Standard Cell Density Map
df_inst = pd.read_csv(inst_path)
# Filter out decap/filler for active cell density
df_active = df_inst[~df_inst['master'].str.contains('FILLER|DECAP|TAP', case=False, na=False)]

cell_grid, _, _ = np.histogram2d(df_active['x_um'], df_active['y_um'], bins=[x_bins, y_bins])
im2 = ax2.imshow(cell_grid.T, origin='lower', extent=[0, 83.3, 0, 83.3], cmap='viridis')
cbar2 = fig.colorbar(im2, ax=ax2, fraction=0.046, pad=0.04)
cbar2.set_label('Active Cell Count / Bin')
ax2.set_xlabel('Die X Position (μm)')
ax2.set_ylabel('Die Y Position (μm)')
ax2.set_title('(b) Active Logic Standard-Cell Placement Density', fontweight='bold')

plt.tight_layout()
out_png = os.path.join(out_dir, 'fig8_pd_heatmaps.png')
out_pdf = os.path.join(out_dir, 'fig8_pd_heatmaps.pdf')
plt.savefig(out_png)
plt.savefig(out_pdf)

# Copy to artifact dir
os.makedirs(out_artifact_dir, exist_ok=True)
plt.savefig(os.path.join(out_artifact_dir, 'fig8_pd_heatmaps.png'))
plt.close()
print(f"Generated PD heatmaps at {out_png}")
