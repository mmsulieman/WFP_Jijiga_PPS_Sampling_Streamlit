
# Help & Methodology

## 1) Purpose
This app generates **household samples** for verification/monitoring using a **two‑stage design**:
1. **PPS village selection** within each kebele \(MOS = count of households in your file for that kebele–village\).
2. **Stratified household sampling** within each selected village by **Eligibility Group** \(Eligible vs Non‑eligible\).

## 2) Inputs
- Excel file \(.xlsx\) with the following **case‑insensitive** column headers:
  - `Woreda`, `Kebele`, `Village`, `Household Head Name`, `Eligibility`
- **Eligibility** is mapped as:
  - **Non‑eligible** if the text contains any of: `non-eligible`, `non eligible`, `noneligible`, `ineligible`, `excluded`.
  - **Eligible** if it contains `eligible` and not matched above.
  - All other text/blank → **Unknown** (excluded unless the sidebar option is enabled).

## 3) Parameters
- **Villages per kebele (PPS)**: default **2**. If a kebele has only one village in the frame, it is selected.
- **Main per village per group**: default **15** → each selected village targets **15 Eligible** and **15 Non‑eligible** \(= 30 per village\). With two villages, a kebele targets **30 per group**. If one village, it targets **30 per group** in that single village.
- **Reserves**: per selected village and group = **ceil(25% × main)** (i.e., 4 if main is 15; 8 if main is 30 in a single village case). Reserves are independent of rebalancing and are drawn **after** mains from the remaining pool.
- **Reproducibility**: set a **seed** to make draws repeatable.
- **Treat unknown as Eligible**: includes rows that don’t match either pattern in the Eligible stratum.

## 4) Method
- **MOS (measure of size)** per kebele–village is total households in your file (across groups).
- **PPS selection without replacement**: up to two draws per kebele, with probability proportional to MOS.
- **Within‑stratum sampling**: simple random sampling without replacement \(SRSWOR\) by \(Kebele × Village × Group\).
- **Rebalancing**: if a selected village cannot meet its **main** target for a group, shortfalls are shifted to the other selected village in the same kebele/group; reserves remain per‑village based on initial per‑village main targets.

## 5) Outputs
An Excel workbook with five sheets:
- `Sampled_Main_FullColumns` — Main samples, preserving all original columns + sampling metadata.
- `Sampled_Reserves_FullColumns` — Reserve samples; no overlap with mains.
- `Village_PPS_Selection` — PPS villages and MOS used per kebele.
- `Kebele_Group_Summary` — targets vs achieved for mains and reserves, with any deficits.
- `Kebele_Summary_Rollup` — kebele totals across groups.

## 6) Tips
- To **reproduce** a run exactly, keep the same seed and input file.
- If some kebeles have **limited Non‑eligible** cases, expect **main deficits** in that group.
- Use the **orders** (`Sample_Order_in_KebeleGroup`, `Reserve_Order_in_KebeleGroup`) for field replacement logic.

---
**Footer:** WFP Ethiopia — Jijiga Area Office · Research, Assessment & Monitoring
