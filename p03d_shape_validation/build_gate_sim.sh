#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

export PATH="/home/kanish/bin:$PATH"

ORFS_DIR="/mnt/d/vlsipak/VLSI_COMPLETE_BACKUP (1)/OpenROAD-flow-scripts/flow"
DFF_MODEL="/mnt/d/vlsipak/research_paces_p0_rigorous/p03b_routed_validation/asap7_dff_functional.v"

echo "Compiling sim_p03d_gate (Routed 7nm ASAP7 Netlist)..."
iverilog -g2012 -o sim_p03d_gate \
    tb_p03d_gate_pipeline.v \
    "$DFF_MODEL" \
    "$ORFS_DIR/platforms/asap7/verilog/stdcell/asap7sc7p5t_AO_RVT_TT_201020.v" \
    "$ORFS_DIR/platforms/asap7/verilog/stdcell/asap7sc7p5t_INVBUF_RVT_TT_201020.v" \
    "$ORFS_DIR/platforms/asap7/verilog/stdcell/asap7sc7p5t_OA_RVT_TT_201020.v" \
    "$ORFS_DIR/platforms/asap7/verilog/stdcell/asap7sc7p5t_SIMPLE_RVT_TT_201020.v" \
    "$ORFS_DIR/results/asap7/picorv32_mpq/base/6_final.v"

echo "sim_p03d_gate compiled successfully:"
ls -lh sim_p03d_gate
