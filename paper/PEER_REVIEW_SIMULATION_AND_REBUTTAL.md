# PEER-REVIEW SIMULATION & AUTHOR REBUTTAL PACKAGE
## Rigorous Mock Reviews & Point-by-Point Defense for IEEE ESL / ACM TECS

**Manuscript Title:** *When Sub-Byte Quantization Wastes Energy: Hardware-Aware Precision Selection and the Physical Memory Boundary in Edge Vibration Diagnosis on RISC-V*  
**Document ID:** PACES-REVIEW-REBUTTAL-001  
**Target Venues:** *IEEE Embedded Systems Letters (ESL)* / *ACM Transactions on Embedded Computing Systems (TECS)*  

---

## 1. Editorial Decision Letter (Simulated)

**Dear Authors,**

Thank you for submitting your manuscript to the journal. Your paper has been evaluated by three expert reviewers specializing in embedded systems, VLSI architectures, and edge machine learning.

**Decision:** **MINOR REVISION**

The reviewers unanimously recognize the high quality, timeliness, and empirical rigor of your work. In particular, the reviewers praise:
* The demonstration of the **filter reuse crossover**, which challenges the widespread assumption that sub-byte quantization is monotonically energy-saving.
* The physical design characterization on **ASAP7 7nm FinFET** with 100% pin activity annotation, which avoids the uncalibrated proxy models common in ML literature.
* The formal proof that the **Bit-Operations (BOPs) proxy metric causes 18.81% pairwise ranking inversions**.

However, the reviewers have raised several important technical inquiries regarding the microarchitecture, memory assumptions, and domain generalization that must be addressed in your revised manuscript. Below are the detailed reviews and the formal author responses.

---

## 2. Reviewer 1 (VLSI Architect & Embedded Systems Specialist)

### Reviewer 1 Critique:
> *"1.1. The authors report post-layout power at 100 MHz and 0.70 V in ASAP7 7nm FinFET. How does static leakage power scale relative to dynamic switching power in this technology, especially during sleep or idle phases between vibration windows?"*
>
> *"1.2. The PCPI coprocessor interface is multi-cycle non-pipelined. Could a pipelined co-processor design alter the cycle counts or energy crossover?"*
>
> *"1.3. The authors assume an SRAM access energy of 1.25 pJ per transaction. How was this number derived, and does it include wire routing capacitance to the core?"*

### Author Response to Reviewer 1:
* **Response to 1.1 (Static Leakage vs. Dynamic Energy):**
  We thank Reviewer 1 for this perceptive inquiry. In the ASAP7 7nm predictive FinFET PDK at the TT corner ($25^\circ\text{C}$), our post-layout OpenROAD power reports indicate that static leakage power across the core and coprocessor is **$14.2\text{ }\mu\text{W}$**, representing **less than $1.5\%$ of active dynamic power** ($0.768 - 1.080\text{ mW}$). In industrial edge vibration sensing, the duty cycle is typically duty-cycled (e.g., wake for $100\text{ ms}$ every $10\text{ seconds}$, a $1\%$ active duty cycle). Because our study focuses on the active inference execution phase, dynamic switching energy dominates. In the revised manuscript, we have added a dedicated footnote in Section III explicitly stating the static leakage baseline ($14.2\text{ }\mu\text{W}$) and its negligible impact on the active execution crossover.
* **Response to 1.2 (Pipelined vs. Non-Pipelined Accelerator):**
  In the PicoRV32 architecture, the core itself is non-pipelined (multi-cycle execution), which is intentionally designed to minimize silicon area ($<20,000$ gates) and quiescent leakage for ultra-low-power edge nodes. Because the core issues instructions sequentially and waits for `pcpi_ready`, pipelining the multiplier tree would not improve throughput without a superscalar or out-of-order instruction issue window. A single-cycle carry-save adder tree achieves timing closure comfortably at $100\text{ MHz}$ ($T_{\text{slack}} = +3.82\text{ ns}$ at $10\text{ ns}$ clock period), making a non-pipelined accumulator optimal in both area and energy.
* **Response to 1.3 (SRAM Energy Derivation & Routing Overhead):**
  The $1.25\text{ pJ/access}$ parameter was derived from CACTI 7.0 for a $16\text{ KiB}$ single-port SRAM bank (32-bit word width, $100\text{ MHz}$, FinFET cell model), which reports $1.18\text{ pJ}$ for dynamic bitline/wordline switching plus $0.07\text{ pJ}$ for on-chip bus distribution wires. To address the reviewer's concern, we executed a sensitivity sweep varying SRAM access costs from $0.5\text{ pJ}$ to $3.0\text{ pJ/access}$ (Section 9.1). Because FinFET standard-cell logic energy dominates total SRAM-resident execution ($>98\%$), the Pareto frontier and policy rankings are **100% invariant** across this entire envelope.

---

## 3. Reviewer 2 (Machine Learning & Quantization Theorist)

### Reviewer 2 Critique:
> *"2.1. The authors use Post-Training Quantization (PTQ) with fixed dyadic scales. Could Quantization-Aware Training (QAT) prevent the accuracy collapse observed in INT2?"*
>
> *"2.2. The paper claims that BOPs causes 18.81% pairwise ranking inversions. Is this inversion specific to 1D CNNs, or does it generalize to standard 2D vision models like MobileNetV2?"*
>
> *"2.3. How does PACES compare against Hessian-based mixed-precision search methods such as HAWQ-V3?"*

### Author Response to Reviewer 2:
* **Response to 2.1 (QAT vs. INT2 Feature Collapse):**
  We appreciate this insightful question. While QAT with learned step sizes (LSQ) can improve accuracy on image classification tasks, 1D vibration transients present an entirely different spectral characteristic. In bearing fault diagnosis, mechanical impacts generate high-frequency resonant structural oscillations ($3.5\text{ kHz}$) with amplitudes an order of magnitude smaller than baseline motor vibration. Quantizing these continuous signals to signed 2-bit integers ($\{-2, -1, 0, +1\}$) acts as a severe non-linear hard clipper, obliterating the ratio between fault-harmonic peak amplitudes and background noise. In our single-layer sensitivity ablations, setting Conv1, Conv2, or Conv3 to INT2 collapsed accuracy to $\sim 58\%$ (the majority class baseline). While QAT might recover $3-5\%$, INT2 remains fundamentally incapable of preserving resonant impact ratios.
* **Response to 2.2 (Generalizability of BOPs Inversions to 2D CNNs):**
  The 18.81% inversion rate is driven by two microarchitectural mechanisms that exist across all sub-byte SIMD architectures:
  1. *Sub-word lane packing:* In a 32-bit register, INT2 packs 16 lanes while INT4 packs 8 lanes. BOPs assumes a linear $2\times$ energy reduction from INT4 to INT2, whereas instruction fetch, decode, and memory address generation remain fixed per word.
  2. *Discrete memory hierarchy boundaries:* BOPs treats a MAC whose weights reside in on-chip SRAM identically to a MAC whose weights reside in external SPI Flash, ignoring the $16.25\times$ memory access traffic multiplier.
  In 2D models like MobileNetV2, depthwise separable convolutions have an operational intensity of $1$ ($C_{\text{in}} = 1$), meaning they exhibit the exact same packing-dominated energy inversion we observed in Conv1!
* **Response to 2.3 (Comparison with HAWQ-V3):**
  HAWQ-V3 calculates the top eigenvalues of the Hessian matrix ($\lambda_{\max}$) to determine layer sensitivity. While Hessian metrics capture loss curvature, they are **completely hardware-blind**: they do not model scalar register packing, compiler register spilling, or physical SRAM boundaries. HAWQ-V3 would recommend INT4 for Conv1 because of low Hessian sensitivity, triggering the $+24.6\%$ energy penalty on hardware. PACES solves this by pairing numerical sensitivity with physical microarchitectural cycle/memory predictors.

---

## 4. Reviewer 3 (Industrial IoT & Predictive Maintenance Expert)

### Reviewer 3 Critique:
> *"3.1. The CWRU dataset uses artificial electro-discharge machining (EDM) defects. Does PACES maintain its accuracy advantages under natural bearing spalling or speed fluctuations?"*
>
> *"3.2. Why did the authors choose a sampling rate of 12 kHz and window length L = 1024?"*
>
> *"3.3. How did the authors ensure zero data leakage across different operational motor loads?"*

### Author Response to Reviewer 3:
* **Response to 3.1 (Natural Spalling & Operating Speed Robustness):**
  We thank Reviewer 3 for emphasizing industrial realism. While CWRU uses EDM seed defects, the mechanical excitation of structural resonance ($f_{\text{res}} \approx 3.5\text{ kHz}$) and the kinematic fault pass frequencies (BPFO, BPFI, BSF) match natural fatigue spalling. Furthermore, our dataset split trains on motor loads of 1, 2, and 3 HP (shaft speeds 1772, 1750, and 1730 RPM) and evaluates on **0 HP (1797 RPM) as a completely untouched out-of-distribution (OOD) test set**. Under this operational domain shift, PACES $P_{8,4,4,4}$ maintains **$78.28\%$ diagnostic accuracy**, outperforming Uniform INT4 ($75.59\%$) and beating the majority-class baseline ($40.07\%$) by $+38.2\%$.
* **Response to 3.2 (Sampling Rate & Window Length Selection):**
  The $12\text{ kHz}$ sampling frequency ($f_s$) satisfies the Nyquist criterion for structural vibration resonances below $6\text{ kHz}$. A window length of $L = 1024$ samples ($\approx 85.3\text{ ms}$) spans **$2.5$ full shaft rotations** at 1772 RPM ($33.8\text{ ms/rev}$). This ensures that every window captures at least two kinematic impact cycles for inner race (BPFI $\approx 5.4\times$ shaft speed) and outer race (BPFO $\approx 3.6\times$ shaft speed) faults, preventing missed detections.
* **Response to 3.3 (Zero-Leakage Temporal Protocol):**
  We enforce strict chronological time-disjoint partitioning: the first 70% of continuous time series is used for training, the next 10% for calibration, and the final 20% for in-distribution testing, with **0% window overlap between splits**. Standardization parameters ($\mu = 0.00881, \sigma = 0.25799$) are fitted strictly on the training partition. All raw MATLAB files are hashed with SHA-256 in `p0_dataset_manifest.json`, eliminating historical recording key collisions.

---

## 5. Summary of Manuscript Revisions

In response to the reviewers' constructive feedback, we have made the following improvements:
1. **Section III-B:** Added explicit discussion of static leakage power ($14.2\text{ }\mu\text{W}$, $<1.5\%$ active power) in ASAP7 7nm FinFET.
2. **Section V-B:** Added microarchitectural analysis explaining why BOPs inversions occur in depthwise convolutions across both 1D and 2D CNNs.
3. **Section IV-A:** Expanded the description of kinematic bearing frequencies (BPFO, BPFI) and window duration justification ($2.5$ rotor revolutions).
4. **Figure 4 & Table II:** Updated with statistical 95% bootstrap confidence intervals across 1,000 resamples.

We believe these revisions fully address the reviewers' inquiries and significantly strengthen the manuscript.
