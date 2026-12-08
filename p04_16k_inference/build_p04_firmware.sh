#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

CC=riscv64-unknown-elf-gcc
OBJCOPY=riscv64-unknown-elf-objcopy
OBJDUMP=riscv64-unknown-elf-objdump
READELF=riscv64-unknown-elf-readelf

mkdir -p build_fw

common=(-O2 -march=rv32im -mabi=ilp32 -ffreestanding -nostdlib -fno-builtin -Wall -Wextra -Wl,--no-relax)

echo "================================================================================"
echo "BUILDING P0.4 16 KiB INFERENCE FIRMWARE SUITE"
echo "================================================================================"

# 1. Build Mixed-1 (8/4/4/8) in 16 KiB SRAM-Resident Layout
echo "[1/4] Building fw_infer_mixed1 (SRAM-Resident)..."
"$CC" "${common[@]}" -Wl,-T,linker_16k_sram_weights.ld -DPOLICY_MIXED1 crt0_16k.S p04_infer_engine.c -o build_fw/fw_infer_mixed1.elf
"$OBJCOPY" -O binary build_fw/fw_infer_mixed1.elf build_fw/fw_infer_mixed1.bin
python3 /mnt/d/vlsipak/research_paces_p0_rigorous/p02_crossover_audit/bin_to_hex.py build_fw/fw_infer_mixed1.bin build_fw/fw_infer_mixed1.hex
"$OBJDUMP" -d -M no-aliases build_fw/fw_infer_mixed1.elf > build_fw/fw_infer_mixed1.objdump
"$READELF" -S build_fw/fw_infer_mixed1.elf > build_fw/fw_infer_mixed1.sections.txt

# 2. Build Uniform INT4 in 16 KiB SRAM-Resident Layout
echo "[2/4] Building fw_infer_int4 (SRAM-Resident)..."
"$CC" "${common[@]}" -Wl,-T,linker_16k_sram_weights.ld -DPOLICY_INT4 crt0_16k.S p04_infer_engine.c -o build_fw/fw_infer_int4.elf
"$OBJCOPY" -O binary build_fw/fw_infer_int4.elf build_fw/fw_infer_int4.bin
python3 /mnt/d/vlsipak/research_paces_p0_rigorous/p02_crossover_audit/bin_to_hex.py build_fw/fw_infer_int4.bin build_fw/fw_infer_int4.hex
"$OBJDUMP" -d -M no-aliases build_fw/fw_infer_int4.elf > build_fw/fw_infer_int4.objdump
"$READELF" -S build_fw/fw_infer_int4.elf > build_fw/fw_infer_int4.sections.txt

# 3. Build Uniform INT2 in 16 KiB SRAM-Resident Layout
echo "[3/4] Building fw_infer_int2 (SRAM-Resident)..."
"$CC" "${common[@]}" -Wl,-T,linker_16k_sram_weights.ld -DPOLICY_INT2 crt0_16k.S p04_infer_engine.c -o build_fw/fw_infer_int2.elf
"$OBJCOPY" -O binary build_fw/fw_infer_int2.elf build_fw/fw_infer_int2.bin
python3 /mnt/d/vlsipak/research_paces_p0_rigorous/p02_crossover_audit/bin_to_hex.py build_fw/fw_infer_int2.bin build_fw/fw_infer_int2.hex
"$OBJDUMP" -d -M no-aliases build_fw/fw_infer_int2.elf > build_fw/fw_infer_int2.objdump
"$READELF" -S build_fw/fw_infer_int2.elf > build_fw/fw_infer_int2.sections.txt

# 4. Build Uniform INT8 in Flash-Resident Layout (Baseline)
echo "[4/4] Building fw_infer_int8_flash (Flash-Resident Weights Baseline)..."
"$CC" "${common[@]}" -Wl,-T,linker_16k_flash_weights.ld -DPOLICY_INT8 crt0_16k.S p04_infer_engine.c -o build_fw/fw_infer_int8_flash.elf
"$OBJCOPY" -O binary build_fw/fw_infer_int8_flash.elf build_fw/fw_infer_int8_flash.bin
python3 /mnt/d/vlsipak/research_paces_p0_rigorous/p02_crossover_audit/bin_to_hex.py build_fw/fw_infer_int8_flash.bin build_fw/fw_infer_int8_flash.hex
"$OBJDUMP" -d -M no-aliases build_fw/fw_infer_int8_flash.elf > build_fw/fw_infer_int8_flash.objdump
"$READELF" -S build_fw/fw_infer_int8_flash.elf > build_fw/fw_infer_int8_flash.sections.txt

echo "================================================================================"
echo "Firmware Suite Successfully Built!"
ls -lh build_fw/*.hex
