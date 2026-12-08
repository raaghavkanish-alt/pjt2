#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

echo "Compiling sim_p04_infer with Icarus Verilog via Docker (eda/spice)..."

docker run --rm \
    -u "$(id -u):$(id -g)" \
    -v /mnt/d:/mnt/d \
    -w /mnt/d/research_paces_p0_rigorous/p04_16k_inference \
    eda/spice:latest \
    bash -c '
        cd /mnt/d/vlsipak/research_paces_p0_rigorous/p04_16k_inference
        RTL_DIR="/mnt/d/vlsipak/VLSI_COMPLETE_BACKUP (1)/Documents/riscv-mixed-precision-energy-analysis"
        iverilog -g2012 -o sim_p04_infer \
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
            tb_p04_inference.v
    '

echo "sim_p04_infer compiled successfully!"
ls -lh sim_p04_infer
