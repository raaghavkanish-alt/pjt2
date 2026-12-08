#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

CC=riscv64-unknown-elf-gcc
OBJCOPY=riscv64-unknown-elf-objcopy
OBJDUMP=riscv64-unknown-elf-objdump

mkdir -p build_fw

common=(-O2 -march=rv32im -mabi=ilp32 -ffreestanding -nostdlib -fno-builtin -fno-inline -fno-omit-frame-pointer -Wall -Wextra -Wl,-T,linker.ld -Wl,--no-relax)
p4=(-ffixed-t6 -ffixed-t5 -ffixed-t4 -ffixed-t3 -ffixed-t2 -ffixed-t1 -ffixed-t0 -ffixed-a7 -ffixed-a6 -ffixed-a5 -ffixed-a4 -ffixed-a3)

echo "=========================================================="
echo "BUILDING P0.3c FIXED-WORK REUSE SWEEP FIRMWARES (20 CASES)"
echo "=========================================================="

for prec in 8 4; do
    for reuse in 1 2 4 8 16; do
        for pressure in full p4; do
            opts=()
            if [ "$pressure" = "p4" ]; then
                opts=("${p4[@]}")
            fi
            
            tag="conv1_int${prec}_r${reuse}_${pressure}"
            echo "Building ${tag} (Prec=${prec}, Reuse=${reuse}, Pressure=${pressure})..."
            
            "$CC" "${common[@]}" "${opts[@]}" \
                -DPRECISION="$prec" \
                -DREUSE_LEVEL="$reuse" \
                crt0.S p03c_conv1_sweep.c \
                -o "build_fw/fw_${tag}.elf"
                
            "$OBJCOPY" -O binary "build_fw/fw_${tag}.elf" "build_fw/fw_${tag}.bin"
            python3 bin_to_hex.py "build_fw/fw_${tag}.bin" "build_fw/fw_${tag}.hex"
            "$OBJDUMP" -d -M no-aliases "build_fw/fw_${tag}.elf" > "build_fw/fw_${tag}.objdump"
        done
    done
done

echo "=========================================================="
echo "BUILDING ADDITIONAL SENSITIVITY TEST WINDOWS (R=1)"
echo "=========================================================="
for prec in 8 4; do
    for win in 3 7; do
        for pressure in full p4; do
            opts=()
            if [ "$pressure" = "p4" ]; then
                opts=("${p4[@]}")
            fi
            tag="conv1_int${prec}_r1_win${win}_${pressure}"
            echo "Building ${tag} (Window Offset=${win})..."
            "$CC" "${common[@]}" "${opts[@]}" \
                -DPRECISION="$prec" \
                -DREUSE_LEVEL=1 \
                -DWINDOW_OFFSET="$win" \
                crt0.S p03c_conv1_sweep.c \
                -o "build_fw/fw_${tag}.elf"
                
            "$OBJCOPY" -O binary "build_fw/fw_${tag}.elf" "build_fw/fw_${tag}.bin"
            python3 bin_to_hex.py "build_fw/fw_${tag}.bin" "build_fw/fw_${tag}.hex"
        done
    done
done

echo "=========================================================="
echo "P0.3c firmware compilation completed successfully!"
ls -lh build_fw/*.hex | wc -l
echo "=========================================================="
