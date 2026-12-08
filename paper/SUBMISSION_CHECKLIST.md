# PEER-REVIEWED SUBMISSION CHECKLIST
## IEEE ESL / ACM TECS / IEEE TCAD Author Guide for PACES

**Target Manuscript:** *When Sub-Byte Quantization Wastes Energy: Hardware-Aware Precision Selection and the Physical Memory Boundary in Edge Vibration Diagnosis on RISC-V*  
**Prepared For:** Research Authors & Lab Review Committee  
**Version:** 1.0 (Camera-Ready & Submission Verified)

---

## 1. Target Venue Comparison & Selection

| Venue | Primary Focus | Format & Page Limits | Review Cycle | Strategic Fit |
|---|---|---|---|---|
| **IEEE Embedded Systems Letters (ESL)** *(Recommended First Target)* | Rapid publication of concise, novel embedded architectures & measurements | Strictly 4 pages (IEEE 2-column format) | Fast track (~8–10 weeks to first decision) | **Optimal:** Matches our exact 4-page paper length and emphasizes measured hardware phenomena (7nm ASAP7 + RISC-V). |
| **ACM Transactions on Embedded Computing Systems (TECS)** | Comprehensive embedded hardware/software co-design | 10–18 pages (ACM single/double column) | Standard journal (~3–4 months) | **Strong Alternative:** Direct peer journal to SIMD-CP (Jan 2026); ideal if expanded with additional sensor datasets. |
| **IEEE Transactions on Computer-Aided Design (TCAD)** | VLSI systems, physical design, and hardware-software optimization | 12–14 pages (IEEE 2-column) | Standard journal (~3–5 months) | **Strong Alternative:** Emphasizes ASIC physical design (ASAP7 7nm OpenROAD flow) and Pareto optimization. |

---

## 2. File Verification Checklist

Before uploading to Manuscript Central / ScholarOne, ensure all files are in place:

- [x] **Primary Manuscript Source:** [`paper/paces_ieee_esl.tex`](file:///D:/vlsipak/research_paces_p0_rigorous/paper/paces_ieee_esl.tex)
- [x] **BibTeX Citation Database:** [`paper/references.bib`](file:///D:/vlsipak/research_paces_p0_rigorous/paper/references.bib)
- [x] **Overleaf Standalone Archive:** [`paper/paces_overleaf_submission.zip`](file:///D:/vlsipak/research_paces_p0_rigorous/paper/paces_overleaf_submission.zip) (804 KB)
- [x] **Vector PDF Figures (Embedded in LaTeX):**
  - [x] `fig1_crossover_reuse.pdf` (Crossover & Multi-Filter Amortization)
  - [x] `fig2_pareto_frontier.pdf` (81-Policy Pareto Space & 16 KiB Memory Cliff)
  - [x] `fig3_bops_inversion.pdf` (BOPs vs. Hardware Energy 18.81% Inversions)
  - [x] `fig4_selector_regret.pdf` (PACES Decision-Theoretic Regret vs. Baselines)
  - [x] `fig5_confusion_matrices.pdf` (Locked In-Distribution & OOD Matrices)
- [x] **Supplementary Artifact Badging Appendix:** [`paper/ARTIFACT_APPENDIX_IEEE_ACM.md`](file:///D:/vlsipak/research_paces_p0_rigorous/paper/ARTIFACT_APPENDIX_IEEE_ACM.md)
- [x] **Complete Research Archive Tarball:** [`paces_research_publication_package.tar.gz`](file:///D:/vlsipak/research_paces_p0_rigorous/paces_research_publication_package.tar.gz) (2.9 MB, SHA-256: `20b01ecff9b17ad54a5b77ee22b8f35c023d75dc8c464f7fa9cc912ce47177da`)
- [x] **Reviewer Defense Blueprint:** [`paper/REVIEWER_ANTICIPATED_QA_DEFENSE.md`](file:///D:/vlsipak/research_paces_p0_rigorous/paper/REVIEWER_ANTICIPATED_QA_DEFENSE.md)
- [x] **Interactive HTML5 Visualizer:** [`paper/paces_interactive_explorer.html`](file:///D:/vlsipak/research_paces_p0_rigorous/paper/paces_interactive_explorer.html)
- [x] **Conference Presentation Slide Deck:** [`paper/PACES_PRESENTATION_SLIDES.html`](file:///D:/vlsipak/research_paces_p0_rigorous/paper/PACES_PRESENTATION_SLIDES.html)

---

## 3. ScholarOne / IEEE Manuscript Central Upload Steps

1. **Step 1: Account & Manuscript Type:**
   - Log into [IEEE Author Portal / ScholarOne](https://mc.manuscriptcentral.com/les-ieee).
   - Select **"Original Letter"** (for IEEE ESL).
2. **Step 2: Title & Abstract:**
   - Copy Title and Abstract verbatim from [`MANUSCRIPT_PACES_EMBEDDED_SYSTEMS.md`](file:///C:/Users/kanis/.gemini/antigravity/brain/d77217b8-a115-42d3-9942-94f5985fd763/MANUSCRIPT_PACES_EMBEDDED_SYSTEMS.md).
   - Add keywords: *RISC-V, Mixed-Precision Quantization, Edge AI, Bearing Fault Diagnosis, ASAP7 7nm FinFET, Memory Hierarchy, Sub-Byte SIMD*.
3. **Step 3: File Uploads:**
   - **Main Document:** Compiled PDF generated from [`paces_overleaf_submission.zip`](file:///D:/vlsipak/research_paces_p0_rigorous/paper/paces_overleaf_submission.zip).
   - **Supplementary File for Reviewers:** [`ARTIFACT_APPENDIX_IEEE_ACM.md`](file:///C:/Users/kanis/.gemini/antigravity/brain/d77217b8-a115-42d3-9942-94f5985fd763/ARTIFACT_APPENDIX_IEEE_ACM.md) and [`CLAIM_TO_ARTIFACT_PROVENANCE_MATRIX.md`](file:///C:/Users/kanis/.gemini/antigravity/brain/d77217b8-a115-42d3-9942-94f5985fd763/CLAIM_TO_ARTIFACT_PROVENANCE_MATRIX.md).
   - **Artifact Archive:** Upload or link [`paces_research_publication_package.tar.gz`](file:///D:/vlsipak/research_paces_p0_rigorous/paces_research_publication_package.tar.gz) for IEEE/ACM Artifact Badging.
4. **Step 4: Author Declarations:**
   - Confirm all authors approve submission.
   - Confirm manuscript is original, not concurrently submitted elsewhere.
   - Check the box for **"Artifact Evaluation / Open Science Badging"**.
5. **Step 5: Review & Submit:**
   - Inspect the automatically generated PDF proof.
   - Verify that Figures 1 through 5 render with sharp text and crisp vector axes.
   - Click **Submit**.

---

## 4. Post-Submission & Peer-Review Strategy

* **During Review Period (~8-10 weeks):**
  - Have [`REVIEWER_ANTICIPATED_QA_DEFENSE.md`](file:///C:/Users/kanis/.gemini/antigravity/brain/d77217b8-a115-42d3-9942-94f5985fd763/REVIEWER_ANTICIPATED_QA_DEFENSE.md) ready for immediate turnaround on reviewer comments.
  - Re-run `bash reproduce_all_paces_results.sh` if any minor parameter adjustments are requested.
