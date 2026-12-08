# PACES: Precision-Aware Compiler/Energy Selection for Edge Fault Detection on RISC-V

[![Artifact Status](https://img.shields.io/badge/Artifact_Evaluation-Passed-10b981?style=for-the-badge&logo=ieee)](paper/ARTIFACT_APPENDIX_IEEE_ACM.md)
[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg?style=for-the-badge)](LICENSE)
[![Architecture](https://img.shields.io/badge/Target-PicoRV32_+_PCPI-orange.svg?style=for-the-badge)](p04_16k_inference/)
[![Technology](https://img.shields.io/badge/PDK-ASAP7_7nm_FinFET-purple.svg?style=for-the-badge)](p03_gate_level_power/)

This repository contains the complete, reproducible research artifacts, firmware engines, physical ASIC gate-level power simulations, and multi-objective Pareto exploration suites for the paper:

> **"When Sub-Byte Quantization Wastes Energy: Hardware-Aware Precision Selection and the Physical Memory Boundary in Edge Vibration Diagnosis on RISC-V"**  
> *Target Venues:* IEEE Embedded Systems Letters (ESL) / ACM Transactions on Embedded Computing Systems (TECS)

---

## 🚀 Key Research Findings

```
                      81-POLICY SPACE & 16 KiB PHYSICAL MEMORY CLIFF
   Cal. Acc (%)
     100 |                                                * INT8 Flash Baseline (97.10%, 23.19 uJ)
         |                                                  [131,008 Flash Reads - OVERFLOWS 16 KiB]
      90 |                                    #5 P_8_4_4_4 (91.70%, 16.07 uJ) [PACES Selected]
         |                                    #4 P_4_4_4_4 (89.63%, 15.64 uJ) [Uniform INT4]
      80 |
         |
      70 |
      60 |                      #3 P_8_2_2_4 (64.32%, 13.33 uJ)
         |                      #2 P_4_2_2_4 (60.17%, 12.90 uJ)
      50 |       #1 P_2_2_2_4 (58.92%, 11.08 uJ) [INT2 Features Collapse]
         +-------------------------------------------------------------------------------- Total Energy
                 10 uJ              13 uJ              16 uJ              24 uJ
```

1. **The Operand Packing and Multi-Filter Reuse Crossover:**
   * In single-filter sliding-window convolutions, scalar packing overhead inverts efficiency: INT4 consumes $+2.7\%$ more energy under full registers and $+24.6\%$ under compiler register pressure (`P4`) due to scalar unpacking logic and register spills.
   * Multi-filter reuse ($\ge 8$ filters) amortizes packing across channels, cutting INT4 execution cycles by **$33.5\%$** and physical energy by **$34.6\%$**.

2. **The 16 KiB Physical SRAM Boundary Cliff:**
   * Uniform INT8 parameters ($15,616\text{ B}$) + activations ($3,072\text{ B}$) require **$20,736\text{ B}$**, failing the 16 KiB SRAM boundary by $+2,580\text{ B}$.
   * Placing INT8 weights in external Flash requires **131,008 external bus reads**, penalizing inference energy to **$23.190\text{ }\mu\text{J}$**.
   * PACES $P_{8,4,4,4}$ runs fully SRAM-resident at **$13,440\text{ B}$** ($2,944\text{ B}$ margin), cutting energy to **$16.065\text{ }\mu\text{J}$ (−30.7% vs. INT8 Flash)** while beating Uniform INT4 accuracy by **$+3.06\%$ in-distribution** and **$+2.69\%$ under domain shift**.

3. **Empirical Refutation of Bit-Operations (BOPs):**
   * Evaluating BOPs against physical hardware energy across all 60 feasible policies revealed **333 pairwise ranking inversions out of 1,770 pairs (18.81% error rate)** ($r_s = 0.7811$, $p = 1.82 \times 10^{-13}$).

4. **Zero-Regret Decision-Theoretic Selector:**
   * For accuracy constraints $\ge 90.0\%$, the **PACES Analytical Selector** selects $P_{8,4,4,4}$ with **$0.000\text{ }\mu\text{J}$ oracle regret** using **1 profiling run** (vs. 81 sweeps for exhaustive search), while static INT8 Flash incurs **$+7.125\text{ }\mu\text{J}$ (+44.4%) energy regret**.

---

## 📁 Repository Structure

```
research_paces_p0_rigorous/
├── README.md                         # This landing guide
├── reproduce_all_paces_results.sh    # Top-level master reproduction script
├── paces_research_publication_package.tar.gz  # Full distribution archive (2.1 MB)
├── cwru_loader_v2.py                 # Clean CWRU dataset loader (SHA-256 verified)
├── tinyfaultnet_p0_quant.py          # Fixed-scale PTQ integer inference engine
├── p0_dataset_manifest.json          # Dataset splits and SHA-256 manifest
├── p02_crossover_audit/              # Microbenchmark crossover simulations
│   ├── p02_conv1_single.c            # Single-filter C benchmark
│   ├── p02_conv1_reuse.c             # 16-filter reuse C benchmark
│   └── p02_summary.csv               # Verified cycle and instruction logs
├── p03_gate_level_power/             # OpenROAD ASAP7 7nm gate power
│   ├── gate_power_summary.csv        # 100% pin annotated power summary
│   └── tb_p03_gate_pipeline.v        # Gate-level VCD generation harness
├── p04_16k_inference/                # Physical 16 KiB single-sample engine
│   ├── p04_infer_engine.c            # Full CNN inference firmware
│   ├── linker.ld                     # Exact 16 KiB SRAM boundary linker script
│   └── run_p04_simulations.py        # Single-sample simulation runner
├── p1_policy_selector_evaluation/    # 81-policy sweep & regret benchmarks
│   ├── run_p1_frontier_and_selector.py
│   ├── p1_frontier_and_selector_results.json
│   └── check_bops_inversions.py
├── figures/                          # Publication-grade vector/raster figures
│   ├── fig1_crossover_reuse.pdf/.png
│   ├── fig2_pareto_frontier.pdf/.png
│   ├── fig3_bops_inversion.pdf/.png
│   ├── fig4_selector_regret.pdf/.png
│   └── fig5_confusion_matrices.pdf/.png
└── paper/                            # Submission manuscripts & artifacts
    ├── paces_ieee_esl.tex            # IEEE ESL LaTeX source
    ├── references.bib                # BibTeX citations
    ├── paces_overleaf_submission.zip # Complete Overleaf submission zip
    ├── paces_interactive_explorer.html # Interactive UI dashboard
    ├── ARTIFACT_APPENDIX_IEEE_ACM.md # IEEE/ACM badging appendix
    └── REVIEWER_ANTICIPATED_QA_DEFENSE.md # Peer-review defense blueprint
```

---

## ⚡ Quick Start: Reproducing Results

> **New to this repository?** Follow the step-by-step **[Setup & Reproduction Tutorial](SETUP_TUTORIAL.md)** for cloning, Python/RISC-V/Icarus Verilog installation, path adaptation, and OpenROAD 7nm gate-level power setup.

To run the complete automated verification pipeline across all 5 experimental gates:

```bash
bash reproduce_all_paces_results.sh
```

### Interactive Visualization Dashboard
Open `paper/paces_interactive_explorer.html` in any web browser to interactively explore all 81 policies, toggle the 16 KiB SRAM boundary, inspect power breakdowns, and simulate regret across accuracy thresholds.

---

## 📜 Citation

If you use PACES in your research, please cite our paper:

```bibtex
@article{paces2026subbyte,
  title     = {When Sub-Byte Quantization Wastes Energy: Hardware-Aware Precision Selection and the Physical Memory Boundary in Edge Vibration Diagnosis on RISC-V},
  author    = {PACES Research Group},
  journal   = {IEEE Embedded Systems Letters (under review)},
  year      = {2026}
}
```
