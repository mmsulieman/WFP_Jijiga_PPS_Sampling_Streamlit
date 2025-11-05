
# WFP Ethiopia — Jijiga Area Office
## PPS Sampling App — Villages → Households

This package contains a **Streamlit** app that performs **PPS village selection** and draws **per‑village per‑group household samples** (mains + reserves), preserving all original columns and providing ready‑to‑use exports.

### Contents
- `streamlit_app.py` — main app
- `HELP.md` — in‑app help & methodology
- `requirements.txt` — dependencies
- `.streamlit/config.toml` — Streamlit theme
- `assets/` — place optional logos here (e.g., `wfp_logo.png`); the app will render a branded header without images if none are present.

### Quick start
```bash
python -m venv .venv
# Windows: .venv\Scriptsctivate
source .venv/bin/activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```

### Deploy (Streamlit Community Cloud)
1. Push this folder to a GitHub repo.
2. Create an app on https://share.streamlit.io and set **Main file** = `streamlit_app.py`.
3. Deploy. Users upload `.xlsx` files and click **Download Excel** for outputs.

### Input format (required columns, case‑insensitive)
- `Woreda`, `Kebele`, `Village`, `Household Head Name`, `Eligibility`

### Design
- **Village selection**: **PPS** within kebele \(MOS = total HHs in kebele–village\), up to **2 villages**.
- **Main sample**: per selected village **15 Eligible + 15 Non‑eligible** (defaults, configurable); with one village in a kebele, that village gets **30 per group**.
- **Reserves**: **ceil(25%)** of the per‑village main target per group (4 if 15; 8 if 30), drawn after mains, no overlap.
- **Rebalancing**: only for **mains**, within the two selected villages of the same kebele & group.
- **Reproducibility**: set the **seed** to replicate draws.

### Outputs
- `Sampled_Main_FullColumns`, `Sampled_Reserves_FullColumns`, `Village_PPS_Selection`, `Kebele_Group_Summary`, `Kebele_Summary_Rollup`.

### Branding
- Header & footer show **WFP Ethiopia — Jijiga Area Office**. To add logos, place PNG files in `assets/` and extend the header to display them if needed.

### Support
Jijiga AO — Research, Assessment & Monitoring.
