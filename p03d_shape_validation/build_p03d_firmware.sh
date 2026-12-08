#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

CC=riscv64-unknown-elf-gcc
OBJCOPY=riscv64-unknown-elf-objcopy
OBJDUMP=riscv64-unknown-elf-objdump

mkdir -p build_fw

common=(-O2 -march=rv32im -mabi=ilp32 -ffreestanding -nostdlib -fno-builtin -fno-inline -fno-omit-frame-pointer -Wall -Wextra -Wl,-T,linker.ld -Wl,--no-relax)

echo "=========================================================="
echo "BUILDING P0.3d SHAPE VALIDATION FIRMWARES"
echo "Work held fixed at 4,096 MACs per run"
echo "=========================================================="

# Shapes:
# shape2: K=32, S=8, F=16 (Narrower filter / Conv2-style) -> 128 dots * 32 = 4,096 MACs
# shape3: K=128, S=2, F=16 (Wider filter / 2-channel style) -> 32 dots * 128 = 4,096 MACs
# shape1: K=64, S=4, F=16 (Baseline Conv1) -> 64 dots * 64 = 4,096 MACs

build_case() {
    local shape_name="$1"
    local k_len="$2"
    local s_steps="$3"
    local prec="$4"
    local reuse="$5"
    
    local tag="${shape_name}_int${prec}_r${reuse}_full"
    echo "Building ${tag} (${shape_name}: K=${k_len}, S=${s_steps}, Prec=${prec}, Reuse=${reuse})..."
    
    "$CC" "${common[@]}" \
        -DK_LENGTH="$k_len" \
        -DNUM_OUTPUT_STEPS="$s_steps" \
        -DPRECISION="$prec" \
        -DREUSE_LEVEL="$reuse" \
        crt0.S p03d_conv_sweep.c \
        -o "build_fw/fw_${tag}.elf"
        
    "$OBJCOPY" -O binary "build_fw/fw_${tag}.elf" "build_fw/fw_${tag}.bin"
    python3 bin_to_hex.py "build_fw/fw_${tag}.bin" "build_fw/fw_${tag}.hex"
    "$OBJDUMP" -d -M no-aliases "build_fw/fw_${tag}.elf" > "build_fw/fw_${tag}.objdump"
}

# 1. Shape 2: K=32, S=8 (Filter width 32, 8 output positions)
for prec in 8 4; do
    for reuse in 4 8; do
        build_case "shape2" 32 8 "$prec" "$reuse"
    done
done

# 2. Shape 3: K=128, S=2 (Filter width / channels 128, 2 output positions)
for prec in 8 4; do
    for reuse in 4 8; do
        build_case "shape3" 128 2 "$prec" "$reuse"
    done
done

echo "=========================================================="
echo "P0.3d firmware compilation complete!"
ls -lh build_fw/*.hex
echo "=========================================================="
