# PACES Setup & Reproduction Tutorial

This guide explains how someone cloning **`raaghavkanish-alt/pjt2`** can explore, verify, rebuild, and re-run the project from scratch—whether they only want to inspect results and regenerate plots, re-run RISC-V firmware/RTL simulations, or execute full post-layout ASAP7 7nm OpenROAD power analysis.

---

## 1. Choose Your Setup Track

| Track | What You Need | What You Can Run |
| :--- | :--- | :--- |
| **Track A: Quick Inspection & Plots** *(~2 min)* | Git, Python 3.10+, GCC | Inspect CSV/JSON/logs, open interactive HTML explorer, compile/run `paces_runtime.h` C unit tests, regenerate publication figures. |
| **Track B: Firmware & RTL Simulation** *(~15 min)* | Track A + `riscv64-unknown-elf-gcc`, Icarus Verilog (`iverilog`/`vvp`), CWRU `.mat` dataset | Rebuild bare-metal RV32IM firmware (`.elf`/`.hex`), run cycle-accurate RTL simulations & integer oracle checks (`P0.2`, `P0.3c`, `P0.3d`, `P0.4`), run `P1` 81-policy sweep. |
| **Track C: 7nm Gate-Level Power Replay** *(Advanced)* | Track B + OpenROAD (`openroad/orfs:latest`) + ASAP7 7nm PDK & routed netlist (`6_final.*`) | Re-run gate-level VCD switching capture on routed ASAP7 netlist and compute OpenROAD standard-cell power (`57,710` pins). |

> **Important Note on External Files:**  
> This repository contains all C firmware, Python scripts, testbenches, compiled simulation binaries (`sim_*`), OpenROAD/simulation logs, CSV/JSON summaries, figures, and LaTeX manuscripts. However, two large external assets referenced by full rebuild scripts are **not** bundled inside this repository:
> 1. **CWRU 12 kHz `.mat` files** (`97.mat`–`133.mat`), required only if re-running `cwru_loader_v2.py` from raw `.mat` files.
> 2. **ASAP7 7nm PDK + OpenROAD routed database (`6_final.{odb,sdc,spef,v}`) + base PicoRV32 RTL**, required only if recompiling RTL/gate simulators from Verilog or re-running OpenROAD `report_power`.

---

## 2. Clone the Repository

### On Linux / macOS / WSL2 (Ubuntu recommended)
```bash
git clone https://github.com/raaghavkanish-alt/pjt2.git
cd pjt2
```

> **Windows Tip:** If you run simulations or Docker-based EDA tools on Windows, run commands inside **WSL2 (Ubuntu)** and keep large temporary VCD outputs on the native Linux filesystem (e.g., `~/vcd_p03d`), not on `/mnt/c` or `/mnt/d`, for much faster I/O.

---

## 3. Track A — Quick Setup (Explore, Plot & Run C Unit Tests)

### Step 3.1: Install Python Dependencies & GCC
On Ubuntu / WSL2:
```bash
sudo apt-get update
sudo apt-get install -y python3 python3-pip python3-venv build-essential
```

Create a virtual environment (optional, recommended) and install Python packages:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install numpy scipy pandas matplotlib
```

### Step 3.2: Open the Interactive Dashboard
Open `paper/paces_interactive_explorer.html` or `paper/PACES_PRESENTATION_SLIDES.html` directly in any web browser—no server required.

### Step 3.3: Run the PACES C Runtime Header Self-Tests
```bash
gcc -O2 paper/test_paces_runtime.c -o paper/test_paces_runtime -lm
./paper/test_paces_runtime
```

### Step 3.4: Regenerate Publication Figures
Note that `figures/generate_*.py` currently reference `/mnt/d/vlsipak/research_paces_p0_rigorous/...`. Before running on another machine, set `BASE_DIR` / paths in the script to your clone path (see [Section 6: Path Configuration](#6-adapting-hardcoded-paths-to-your-machine)), then run:
```bash
python3 figures/generate_publication_figures.py
python3 figures/generate_fig6_inflection.py
python3 figures/generate_fig7_shape_invariance.py
```

---

## 4. Track B — Bare-Metal RISC-V Firmware & RTL Re-Simulation

### Step 4.1: Install RISC-V Toolchain & Icarus Verilog
On Ubuntu 22.04 / 24.04 (or WSL2):
```bash
sudo apt-get update
sudo apt-get install -y gcc-riscv64-unknown-elf binutils-riscv64-unknown-elf iverilog
```

Verify both tools are available:
```bash
riscv64-unknown-elf-gcc --version
iverilog -V | head -n 1
vvp -V | head -n 1
```

### Step 4.2: Rebuild Bare-Metal Firmware (`.hex`)
All firmware binaries are compiled bare-metal (`-march=rv32im -mabi=ilp32 -ffreestanding -nostdlib -Wl,--no-relax`):

```bash
# P0.3c: Fixed-work (4,096 MACs) activation reuse sweep firmware (R=1,2,4,8,16)
bash p03c_reuse_sweep/build_p03c_firmware.sh

# P0.3d: Cross-shape validation firmware (K=32, 64, 128)
bash p03d_shape_validation/build_p03d_firmware.sh

# P0.4: 16 KiB SRAM linker-constrained TinyFaultNet-1D inference firmware
bash p04_16k_inference/build_p04_firmware.sh
```

> **Note:** `p04_16k_inference/build_p04_firmware.sh` calls `p02_crossover_audit/bin_to_hex.py` using `/mnt/d/vlsipak/...`; update that path to `../p02_crossover_audit/bin_to_hex.py` when running elsewhere.

### Step 4.3: Run RTL Simulations Using Included Simulator Binaries
The compiled Icarus Verilog simulation executables are already committed in the repository (`sim_p02_pipeline`, `sim_p03c_pipeline`, `sim_p03d_pipeline`, `sim_p04_infer`), or you can recompile them with `build_sim.sh` if you have the PicoRV32 + MPQ coprocessor RTL sources:

```bash
# Re-run P0.3d cross-shape RTL sweep (once paths in run_p03d_rtl_sweep.py match your clone)
python3 p03d_shape_validation/run_p03d_rtl_sweep.py

# Re-run P0.3c reuse sweep RTL runs
python3 p03c_reuse_sweep/run_rtl_sweep.py

# Re-run P0.4 16 KiB SRAM vs. Flash inference simulations
python3 p04_16k_inference/run_p04_simulations.py

# Re-run P1 81-policy Pareto frontier & BOPs inversion audit
python3 p1_policy_selector_evaluation/run_p1_frontier_and_selector.py
python3 p1_policy_selector_evaluation/check_bops_inversions.py
```

Every simulation checks outputs against an independent scalar integer reference oracle and logs status **`0xC0DEC0DE`** on pass.

### Step 4.4: Optional — CWRU Vibration Dataset Setup (`P0.1`)
If you want to re-run `cwru_loader_v2.py` or `tinyfaultnet_p0_quant.py` from raw `.mat` recordings:
1. Download the official CWRU 12 kHz Drive-End `.mat` files (`97.mat`–`100.mat`, `105.mat`–`108.mat`, `118.mat`–`121.mat`, `130.mat`–`133.mat`).
2. Pass your dataset folder path via `load_dataset_p0(cache_dir="/path/to/data_cwru")` (the loader defaults to `/mnt/d/vlsipak/research_paces_fault_diagnosis/data_cwru` on Linux or `D:/vlsipak/...` on Windows and fails closed if any `.mat` file or `Xnnn_DE_time` key is missing).

---

## 5. Track C — Post-Layout ASAP7 7nm Gate Simulation & OpenROAD Power

To re-run post-layout switching activity and OpenROAD physical power analysis (`p03b_routed_validation`, `p03c_reuse_sweep`, `p03d_shape_validation`):

1. **Obtain OpenROAD-flow-scripts (`openroad/orfs:latest`):**
   ```bash
   docker pull openroad/orfs:latest
   ```
   Ensure the `openroad` wrapper or binary is in your `PATH` (scripts currently look for `/home/kanish/bin/openroad` and `/home/kanish/bin/vvp`, or you can point `OPENROAD_BIN` / `VVP_BIN` to your local executables).
2. **Place the ASAP7 PDK & Routed Design:**
   Point `ORFS_DIR` in `build_gate_sim.sh`, `run_p03c_routed_power.py`, and `run_p03d_routed_power.py` to an OpenROAD flow directory containing:
   * `platforms/asap7/lib/NLDM/asap7sc7p5t_*.lib(.gz)`
   * `platforms/asap7/verilog/stdcell/asap7sc7p5t_*.v`
   * `results/asap7/picorv32_mpq/base/6_final.{odb,sdc,spef,v}`
3. **Compile & Run Gate-Level Power:**
   ```bash
   bash p03d_shape_validation/build_gate_sim.sh
   python3 p03d_shape_validation/run_p03d_routed_power.py
   ```
   * **Verify OpenROAD logs** show `Annotated 57710 pin activities.` and zero `STA-2402` register-propagation convergence warnings (`read_vcd -scope tb_p03c_gate_pipeline/dut`).
   * **Verify gate simulation logs** print `ORACLE VERIFICATION: PASS` and `0xC0DEC0DE`.

---

## 6. Adapting Hardcoded Paths to Your Machine

Because this repository preserves the exact reproducible workspace paths used during artifact evaluation, several scripts reference `/mnt/d/vlsipak/research_paces_p0_rigorous`, `/mnt/d/vlsipak/VLSI_COMPLETE_BACKUP (1)/...`, or `/home/kanish/...`.

Before executing full sweeps on a new machine, inspect and update those constants for your environment:
```bash
grep -rn "/mnt/d/vlsipak\|/home/kanish" . --include="*.py" --include="*.sh" --include="*.v"
```

Key scripts to adjust if cloned elsewhere:
* `reproduce_all_paces_results.sh` (`BASE_DIR`)
* `cwru_loader_v2.py` (`cache_dir` default)
* `figures/generate_*.py` (`DATA_PATH`, `OUT_DIR`, `CSV_PATH`)
* `p03c_reuse_sweep/` & `p03d_shape_validation/` (`BASE_DIR`, `VCD_DIR`, `ORFS_DIR`, `RTL_DIR`, `VVP_BIN`, `OPENROAD_BIN`)
* `p04_16k_inference/` (`build_p04_firmware.sh`, `run_p04_simulations.py`)

---

## 7. Quick Troubleshooting

* **WSL `vvp` / `openroad` slow or crashing on VCD files:** Store `VCD_DIR` on native Linux storage (e.g., `/tmp/vcd_p03d`), not `/mnt/c` or `/mnt/d`. Each ROI VCD is ~130–600 MB and is automatically deleted after `report_power` completes in `run_p03d_routed_power.py`.
* **`Annotated 0 pin activities` in OpenROAD:** Check that the `read_vcd -scope ...` argument matches the testbench top module + DUT instance name (e.g., `tb_p03c_gate_pipeline/dut` in both `p03c` and `p03d` testbenches).
* **`fail-closed` error in `cwru_loader_v2.py`:** Ensure all 16 official CWRU `.mat` files exist in `cache_dir` (`97.mat`–`133.mat`). If you only want to run the downstream hardware/Pareto/figure evaluation without raw `.mat` files, inspect `p0_dataset_manifest.json` and `p1_policy_selector_evaluation/p1_frontier_and_selector_results.json` directly.
