#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

CC=riscv64-unknown-elf-gcc
OBJCOPY=riscv64-unknown-elf-objcopy
OBJDUMP=riscv64-unknown-elf-objdump

mkdir -p build_fw

common=(-O2 -march=rv32im -mabi=ilp32 -ffreestanding -nostdlib -fno-builtin -fno-inline -fno-omit-frame-pointer -Wall -Wextra -Wl,-T,linker.ld -Wl,--no-relax)
p4=(-ffixed-t6 -ffixed-t5 -ffixed-t4 -ffixed-t3 -ffixed-t2 -ffixed-t1 -ffixed-t0 -ffixed-a7 -ffixed-a6 -ffixed-a5 -ffixed-a4 -ffixed-a3)

for kernel in single reuse; do
    src="p02_conv1_${kernel}.c"
    for prec in 8 4 2; do
        for pressure in full p4; do
            opts=()
            if [ "$pressure" = "p4" ]; then
                opts=("${p4[@]}")
            fi
            
            tag="conv1_${kernel}_int${prec}_${pressure}"
            echo "Building ${tag}..."
            
            "$CC" "${common[@]}" "${opts[@]}" -DPRECISION="$prec" crt0.S "$src" -o "build_fw/fw_${tag}.elf"
            "$OBJCOPY" -O binary "build_fw/fw_${tag}.elf" "build_fw/fw_${tag}.bin"
            python3 bin_to_hex.py "build_fw/fw_${tag}.bin" "build_fw/fw_${tag}.hex"
            "$OBJDUMP" -d -M no-aliases "build_fw/fw_${tag}.elf" > "build_fw/fw_${tag}.objdump"
        done
    done
done

echo "=============================================="
echo "P0.2 firmware builds complete (12/12 hex generated):"
ls -lh build_fw/*.hex
