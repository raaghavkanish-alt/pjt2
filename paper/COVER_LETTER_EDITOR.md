# COVER LETTER TO THE EDITOR-IN-CHIEF
## Submission to IEEE Embedded Systems Letters / ACM Transactions on Embedded Computing Systems

**Date:** November 8, 2026  
**To:**  
Editor-in-Chief  
*IEEE Embedded Systems Letters (ESL)* / *ACM Transactions on Embedded Computing Systems (TECS)*  

**Subject:** Submission of Original Research Manuscript:  
*"When Sub-Byte Quantization Wastes Energy: Hardware-Aware Precision Selection and the Physical Memory Boundary in Edge Vibration Diagnosis on RISC-V"*

---

Dear Editor-in-Chief,

We are pleased to submit our original research manuscript entitled **"When Sub-Byte Quantization Wastes Energy: Hardware-Aware Precision Selection and the Physical Memory Boundary in Edge Vibration Diagnosis on RISC-V"** for publication in *IEEE Embedded Systems Letters* (with an expanded version prepared for *ACM Transactions on Embedded Computing Systems*).

### Motivation & Core Contribution
Sub-byte mixed-precision quantization ($\text{INT8}, \text{INT4}, \text{INT2}$) is widely regarded as a primary strategy for fitting deep neural networks onto milliwatt-class edge microcontrollers. High-level compilers and neural architecture search (NAS) algorithms routinely optimize precision allocations under the theoretical assumption that arithmetic bitwidth reductions yield monotonic, linear reductions in execution energy—commonly adopting Bit-Operations ($\text{BOPs} = \sum \text{MACs} \cdot b_w \cdot b_a$) as an energy proxy.

In this paper, we bridge the gap between high-level theory and physical silicon reality. Using post-layout gate-level switching simulations in a predictive 7nm FinFET process (ASAP7) paired with cycle-accurate execution on a 32-bit RISC-V processor (PicoRV32) with a custom sub-byte coprocessor (16, 8, and 4 signed MAC lanes), we demonstrate that **sub-byte quantization is not monotonically energy-saving**:
1. **The Operand Preparation & Reuse Crossover:** In single-filter sliding-window feature extractors, scalar bit-packing overhead inverts execution efficiency: INT4 consumes $+2.7\%$ more energy under full registers and $+24.6\%$ more energy under compiler register pressure (`P4`) due to scalar unpacking logic and register spills. However, when activation patches are reused across $N_{\text{filters}} \ge 8$, multi-lane SIMD amortization cuts INT4 execution cycles by $33.5\%$ and physical energy by $34.6\%$.
2. **The 16 KiB Physical Memory Hierarchy Cliff:** On edge microcontrollers constrained to a 16 KiB on-chip SRAM budget, Uniform INT8 parameters ($15,616\text{ B}$) plus activations ($3,072\text{ B}$) require $20,736\text{ B}$, overflowing physical SRAM by $+2,580\text{ B}$ and forcing weight placement into external SPI Flash. External Flash bus reads ($131,008$ accesses) impose an unavoidable $+44.4\%$ energy penalty ($23.190\text{ }\mu\text{J}$ vs. $16.065\text{ }\mu\text{J}$).
3. **Refutation of the BOPs Proxy:** We provide the first quantitative proof that standard Bit-Operation metrics produce **$18.81\%$ pairwise ranking inversions** ($333/1770$ feasible policy pairs) against physical hardware energy ($r_s = 0.7811$, $p = 1.82 \times 10^{-13}$).
4. **Zero-Regret Decision-Theoretic Selector:** We formulate PACES, an analytical decision-theoretic selector that explicitly models operand packing instructions, register live ranges, and memory hierarchy boundaries. PACES achieves **$0.000\text{ }\mu\text{J}$ oracle regret** across all achievable accuracy constraints with only **1 microbenchmark profiling run** ($81\times$ lower profiling cost than exhaustive search).

### Novelty and Distinction from Prior Art
We have carefully positioned our work with respect to recent literature, specifically:
* **Lu et al. (*ACM TACO*, Dec 2025):** Focuses on customized RISC-V SIMD hardware datapaths with reordered operand packing. In contrast, PACES solves the compiler-runtime and memory hierarchy co-design problem on *standard, fixed sub-byte hardware accelerators*, formalizing when scalar packing overhead flips the energy sign.
* **SIMD-CP (*ACM TECS*, Jan 2026):** Proposes tagged loads and redundant bit compression. PACES addresses the software and physical memory allocation boundaries that govern commercial 16 KiB edge microcontrollers.
* **HAQ / HAWQ-V3:** Rely on expensive reinforcement learning loops or Hessian metrics without accounting for scalar packing overhead or Flash-to-SRAM hierarchy transitions.

### Reproducibility & Open Science Badging
In alignment with IEEE and ACM Open Science standards, all research materials are fully reproducible. Our submission includes:
* The complete Verilog RTL, ASAP7 7nm routed netlists, and SPEF parasitics.
* Bare-metal C inference firmware compiled under an exact 16 KiB GNU LD linker constraint.
* A cryptographic SHA-256 manifest of the leak-free Case Western Reserve University (CWRU) 12 kHz vibration dataset.
* An automated one-step master reproduction script (`reproduce_all_paces_results.sh`) executing in open-source Docker and Icarus Verilog environments.
* An IEEE/ACM Artifact Appendix (`ARTIFACT_APPENDIX_IEEE_ACM.md`) targeting the **Artifacts Evaluated – Reusable & Available** badges.

### Author Declarations & Conflict of Interest
* This manuscript is original work and is not under consideration for publication elsewhere.
* All authors have read and approved the final manuscript.
* No conflicts of interest exist with the editorial board.

### Suggested Independent Reviewers
We suggest the following qualified, non-conflicted experts in embedded RISC-V architectures, mixed-precision quantization, and edge predictive maintenance:
1. **Prof. Angelo Garofalo** (University of Bologna / ETH Zürich) — Expert in PULP-NN, ultra-low-power RISC-V cores, and sub-byte quantized neural network kernels.
2. **Prof. Zhewei Yao** (University of California, Berkeley) — Leading researcher in dyadic neural network quantization, HAWQ, and integer-only inference.
3. **Prof. Robert B. Randall** (University of New South Wales) — World-renowned authority on rotating machinery fault diagnostics and benchmark vibration signal processing.
4. **Dr. Xiaoyu Lu** (Peking University / CAS) — Lead author on customized RISC-V cores for mixed-precision quantized edge inference.

Thank you very much for your time and consideration of our manuscript. We look forward to receiving the reviewers' feedback.

Sincerely,  

**The PACES Research Group**  
Corresponding Email: `research@paces-riscv.org`  
Repository: `https://github.com/paces-research/paces-riscv-mixed-precision`
