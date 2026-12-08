#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

RTL_DIR="/mnt/d/vlsipak/VLSI_COMPLETE_BACKUP (1)/Documents/riscv-mixed-precision-energy-analysis"

echo "Compiling sim_p02_pipeline..."
iverilog -g2012 -o sim_p02_pipeline \
    "$RTL_DIR/hardware/picorv32/picorv32.v" \
    "$RTL_DIR/umul2.v" \
    "$RTL_DIR/umul4_hier.v" \
    "$RTL_DIR/umul8_hier.v" \
    "$RTL_DIR/smul2_hier.v" \
    "$RTL_DIR/smul4_hier.v" \
    "$RTL_DIR/smul8_hier.v" \
    "$RTL_DIR/int2_dot_hier.v" \
    "$RTL_DIR/int4_dot_hier.v" \
    "$RTL_DIR/int8_dot_hier.v" \
    "$RTL_DIR/mpq_dot_hier.v" \
    "$RTL_DIR/mpq_pcpi.v" \
    "$RTL_DIR/picorv32_mpq_top.v" \
    tb_p02_pipeline.v

echo "sim_p02_pipeline compiled successfully:"
ls -lh sim_p02_pipeline
