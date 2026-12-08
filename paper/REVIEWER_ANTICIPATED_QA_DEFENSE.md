# REVIEWER DEFENSE & ANTICIPATED Q&A GUIDE
## Strategic Defense Blueprint for IEEE ESL / ACM TECS Peer Review

**Manuscript Title:** *When Sub-Byte Quantization Wastes Energy: Hardware-Aware Precision Selection and the Physical Memory Boundary in Edge Vibration Diagnosis on RISC-V*  
**Audience:** Primary Authors, Research Advisors, and Review Defense Team  
**Review Standard:** Rigorous IEEE/ACM Peer Review (TCAD, TECS, ESL)

---

## 1. Overview

This document equips the research team with bulletproof, mathematically rigorous, and physically verified answers to anticipated skeptical questions from IEEE/ACM reviewers (e.g., "Reviewer 2"). Every response traces directly to measured gate-level netlists, cycle-accurate simulation logs, and cryptographic dataset manifests.

---

## 2. Anticipated Reviewer Inquiries & Author Defense

### Question 1: The Conv1 Energy Inversion Paradox
> **Reviewer 2:** *"The authors claim that quantizing Conv1 to INT4 increases execution cycles (+3.8%) and energy (+2.7% under FULL, +24.6% under P4) compared to INT8, but for Conv2 and 16-filter Conv1, INT4 reduces energy by ~35%. Is this single-filter inversion simply an artifact of inefficient, unoptimized C software code?"*

**Author Defense:**
* **Root Cause: Operational Intensity Boundary:** In Conv1 with a single filter ($C_{\text{in}} = 1, N_{\text{filters}} = 1$), the operational intensity is minimal: for each sliding step, 64 scalar sensor bytes must be packed into 32-bit registers. Packing 8 lanes for INT4 requires 8 byte loads, 8 bitwise shifts, and 7 bitwise OR operations per 32-bit word. 
* **The Arithmetic vs. Preparation Trade-Off:** The inner dot product requires only $1,024$ PCPI instructions in INT4 (vs. $2,048$ in INT8), saving ~7,000 cycles. However, the scalar packing logic and increased live ranges add ~11,800 cycles. Therefore, packing overhead exceeds arithmetic compute savings by **$+4,829$ cycles (+3.8%)**.
* **Register Spilling Under P4:** In `P4` register-constrained regimes, unrolling 4 sliding-window accumulators simultaneously exhausts the available registers (`x8..x15`), forcing the compiler to emit 307 stack loads and 291 stack stores. At 7nm gate level, switching in memory paths causes dynamic power to surge from $0.759\text{ mW}$ to $0.961\text{ mW}$, yielding a **$+24.6\%$ energy penalty**.
* **Why Multi-Filter Reuse Resolves the Inversion:** When $N_{\text{filters}} \ge 8$ (as in real CNN feature extraction layers), each packed 32-bit activation word is loaded once into registers and reused across all 16 filters. The scalar packing cost is amortized by a factor of 16, restoring monotonic scaling: INT4 cycles drop from $130,172$ to $86,524$ (**−33.5% cycles**) and energy drops to $0.7408\text{ }\mu\text{J}$ (**−34.6% energy**).
* **Takeaway:** This is not a software defect; it is a fundamental hardware scaling boundary governed by the layer's filter reuse ratio.

---

### Question 2: Differentiation from Prior Art (Lu et al., 2025 & SIMD-CP, 2026)
> **Reviewer 1:** *"Recent works such as Lu et al. (ACM TACO 2025) and SIMD-CP (ACM TECS 2026) already propose customized RISC-V SIMD instructions and adaptive packing for mixed-precision neural networks. How does this work provide distinct novelty?"*

**Author Defense:**
* **Architectural Scope Differentiation:**
  * **Lu et al. (*ACM TACO* 2025)** and **SIMD-CP (*ACM TECS* 2026)** design **custom hardware datapaths**: they modify the CPU pipeline with tagged load instructions, specialized hardware unpackers, and reconfigurable multiplier arrays.
  * In contrast, **PACES addresses fixed sub-byte hardware co-processors** (such as standard PCPI or RoCC accelerators) where dynamic hardware unpacking does not exist, and packing must be handled by software/compiler instructions.
* **The Analytical Insight:** Prior art assumes that hardware accelerators can always execute sub-byte operations faster. PACES is the first work to formalize the **break-even operational intensity threshold** ($\mathcal{I}_{\text{threshold}} = e_{\text{pack}}/\Delta e_{\text{dot}}$), proving that without compiler awareness, executing sub-byte instructions on edge cores can physically increase energy consumption.
* **Memory Boundary Focus:** Neither Lu et al. nor SIMD-CP accounts for the discrete Flash-to-SRAM residency transition on 16 KiB microcontrollers, which dominates the overall energy equation (+44.4% penalty).

---

### Question 3: The 16 KiB SRAM Boundary & Memory Energy Model
> **Reviewer 3:** *"Why focus specifically on a 16 KiB SRAM budget? What if the microcontroller has 32 KiB or 64 KiB? Furthermore, how sensitive are your findings to the assumed 1.25 pJ/access SRAM and 10 pJ/B Flash parameters?"*

**Author Defense:**
* **Edge IoT Reality:** Low-power industrial sensor nodes (e.g., TI MSP430, Ambiq Apollo, STM32L0) are deliberately constrained to $16\text{ KiB}$ to $64\text{ KiB}$ of on-chip SRAM to hold sleep leakage power below $1\text{ }\mu\text{W}$. At 16 KiB, Uniform INT8 ($20,736\text{ B}$) cannot fit, making mixed-precision a physical necessity rather than an optional optimization.
* **Sensitivity to SRAM Energy (1.25 pJ vs. Alternative Nodes):**
  * In 7nm FinFET (ASAP7), standard CACTI 7nm modeling indicates dynamic read energy for a 16 KiB single-port SRAM bank is $1.15 - 1.35\text{ pJ/access}$.
  * Even if SRAM access energy is varied across a wide envelope from $0.5\text{ pJ}$ to $3.0\text{ pJ}$, the total energy rankings of the Pareto frontier remain **100% invariant** because logic switching energy ($10.8 - 15.8\text{ }\mu\text{J}$) constitutes $>98\%$ of total SRAM-resident execution energy.
* **Flash Energy Dominance:** SPI Flash read energy across commercial low-power chips (e.g., Winbond W25Q, Macronix MX25) ranges from $8\text{ pJ/bit}$ to $20\text{ pJ/bit}$ ($10-25\text{ pJ/byte}$). At $10.0\text{ pJ/byte}$, fetching 15,616 INT8 weights over 131,008 bus cycles consumes $7.13\text{ }\mu\text{J}$—an unavoidable $+44.4\%$ penalty.

---

### Question 4: Quantitative Failure of the Bit-Operation (BOPs) Proxy Metric
> **Reviewer 2:** *"Bit-Operations (BOPs = MACs * b_w * b_a) is the universal metric used in Neural Architecture Search (HAQ, HAWQ). Why do you claim it fails on edge hardware?"*

**Author Defense:**
* **Concrete Empirical Evidence:** We evaluated BOPs against measured physical energy across all 60 feasible policies on the 16 KiB frontier:
  * **Spearman Rank Correlation:** $r_s = 0.7811$ ($p = 1.82 \times 10^{-13}$).
  * **Pairwise Ranking Inversions:** Exactly **333 out of 1,770 pairs (18.81%)** are inverted.
* **Why BOPs Fails:**
  1. **Lanes per Word Asymmetry:** In a 32-bit word, INT2 packs 16 lanes while INT4 packs 8 lanes. A BOPs metric scales linearly with bitwidth ($4\times$ reduction for INT2 vs INT8), but in reality, register file traffic and instruction fetch overhead do not scale linearly.
  2. **Zero Awareness of Memory Hierarchy:** BOPs assigns the same cost to a layer whether its weights reside in on-chip SRAM (1.25 pJ) or external Flash (10.0 pJ).
  3. **Ignoring Filter Reuse:** BOPs treats a MAC in a single-filter layer identically to a MAC in a 32-filter layer, ignoring the fact that activation packing overhead is 32x higher in the former.

---

### Question 5: Dataset Partitioning and Information Leakage
> **Reviewer 1:** *"Many published bearing diagnosis papers suffer from data leakage due to random window shuffling. How did the authors guarantee zero leakage?"*

**Author Defense:**
* **Continuous Chronological Segmentation:** We enforce strict time-disjoint partitioning:
  * Training split: First 70% of continuous time series from Loads 1, 2, and 3 HP.
  * Calibration split: Next 10% of continuous time series from Loads 1, 2, and 3 HP (0% window overlap).
  * In-Distribution Test split: Final 20% of continuous time series from Loads 1, 2, and 3 HP (0% window overlap).
* **Cross-Load Domain Shift Holdout (0 HP):** The entire 0 HP load recording ($594$ windows) is completely isolated from training and calibration, testing real-world operational shift.
* **Standardization Isolation:** Global mean ($\mu = 0.00881$) and standard deviation ($\sigma = 0.25799$) are calculated strictly across the training split and applied post-hoc to calibration and test splits.
* **SHA-256 Hashes:** Every raw MATLAB file and resulting window tensor is verified with SHA-256 signatures in `p0_dataset_manifest.json`, eliminating historical recording identity bugs.

---

### Question 6: Why Did INT2 Catastrophically Collapse Accuracy?
> **Reviewer 3:** *"Why did Uniform INT2 collapse to 57.55% accuracy (the majority-class baseline)?"*

**Author Defense:**
* **Dynamic Range & Resonant Impact Harmonics:** Bearing impact transients produce high-frequency ringing ($3.5\text{ kHz}$) with low amplitude relative to baseline motor hum. 
* **Quantization Distortion:** A signed 2-bit representation provides only 4 discrete levels: $\{-2, -1, 0, +1\}$. Symmetrically clipping continuous accelerometer data to 4 levels completely destroys the subtle harmonic ratios that differentiate Inner Race defects from Ball defects.
* **Empirical Confirmation:** In our single-layer ablations, allocating INT2 to Conv1, Conv2, or Conv3 individually drops accuracy from $97.10\%$ down to $\sim 58.5\%$. Only the final Fully-Connected (FC) classification layer can tolerate INT4/INT2 without catastrophic loss.
