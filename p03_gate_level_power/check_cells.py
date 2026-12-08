import os
import re
import glob

stdcell_dir = "/mnt/d/vlsipak/VLSI_COMPLETE_BACKUP (1)/OpenROAD-flow-scripts/flow/platforms/asap7/verilog/stdcell"
dff_file = "/mnt/d/vlsipak/VLSI_COMPLETE_BACKUP (1)/Documents/riscv-mixed-precision-energy-analysis/asap7_dff_functional.v"
netlist_file = "/mnt/d/vlsipak/VLSI_COMPLETE_BACKUP (1)/OpenROAD-flow-scripts/flow/results/asap7/picorv32_mpq/base/6_final.v"

cell_files = glob.glob(os.path.join(stdcell_dir, "*.v"))
cell_files.append(dff_file)

defined_modules = set()
for f in cell_files:
    with open(f, 'r', errors='ignore') as fp:
        for line in fp:
            m = re.match(r'^\s*module\s+([A-Za-z0-9_]+)', line)
            if m:
                defined_modules.add(m.group(1))

needed_cells = set()
with open(netlist_file, 'r', errors='ignore') as fp:
    for line in fp:
        m = re.search(r'\b([A-Za-z0-9_]+_ASAP7_75t_[A-Z0-9_]+)\b', line)
        if m:
            needed_cells.add(m.group(1))

missing = needed_cells - defined_modules
print(f"Total needed cell types: {len(needed_cells)}")
print(f"Total defined cell types: {len(defined_modules)}")
print(f"Missing cell types: {len(missing)}")
if missing:
    print("Missing:", sorted(list(missing)))
else:
    print("ALL CELLS ARE DEFINED AND READY FOR SIMULATION!")
