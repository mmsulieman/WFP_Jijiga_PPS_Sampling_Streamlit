
# streamlit_app.py
# WFP Ethiopia — Jijiga Area Office | PPS Sampling App (Villages → Households)
# Implements PPS village selection (MOS = HHs) and per-village per-group sampling
# with reserves, plus help & branded header/footer.

import math
from io import BytesIO
from typing import Tuple, Optional
from datetime import datetime

import numpy as np
import pandas as pd
import streamlit as st
from pathlib import Path

APP_TITLE = 'PPS Sampling App — Villages → Households'
APP_FOOTER = '© WFP Ethiopia — Jijiga Area Office | Research, Assessment & Monitoring'
AO_NAME = 'WFP Ethiopia — Jijiga Area Office'
PRIMARY_COLOR = '#1F70C1'  # WFP blue (approx.)

# =============================
# Helpers
# =============================

def normalize_headers(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [str(c).strip().replace('
', ' ').replace('', ' ') for c in df.columns]
    return df


def detect_columns(df: pd.DataFrame) -> Tuple[str, str, str, str, str]:
    cols_lower_map = {c.lower(): c for c in df.columns}
    woreda_col = cols_lower_map.get('woreda')
    kebele_col = cols_lower_map.get('kebele')
    village_col = cols_lower_map.get('village')
    name_col = cols_lower_map.get('household head name')
    elig_col = cols_lower_map.get('eligibility')
    req_map = {'Woreda': woreda_col, 'Kebele': kebele_col, 'Village': village_col,
               'Household Head Name': name_col, 'Eligibility': elig_col}
    missing = [k for k,v in req_map.items() if v is None]
    if missing:
        raise ValueError(
            'Missing essential columns in input: ' + ', '.join(missing) +
            '. Ensure headers include: Woreda, Kebele, Village, Household Head Name, Eligibility (case-insensitive).')
    return woreda_col, kebele_col, village_col, name_col, elig_col


def map_groups(s: pd.Series, treat_unknown_as_eligible: bool = False) -> pd.Series:
    lc = s.astype(str).str.lower()
    is_non = lc.str.contains(r'non\s*-?eligible|ineligible|excluded', regex=True)
    is_elig = (~is_non) & lc.str.contains('eligible')
    if treat_unknown_as_eligible:
        return np.where(is_non, 'Non-eligible', 'Eligible')
    return np.where(is_non, 'Non-eligible', np.where(is_elig, 'Eligible', 'Unknown'))


def pps_two_villages(rng: np.random.RandomState, villages, mos_vals, k:int=2):
    villages = list(villages)
    mos_vals = np.asarray(mos_vals, dtype=float)
    if len(villages) <= k:
        return villages
    total = mos_vals.sum()
    p = mos_vals / total if total > 0 else np.ones_like(mos_vals)/len(mos_vals)
    i1 = rng.choice(len(villages), p=p)
    mask = np.ones(len(villages), dtype=bool)
    mask[i1] = False
    v_rem = np.array(villages)[mask]
    mos_rem = mos_vals[mask]
    p2 = mos_rem/mos_rem.sum() if mos_rem.sum()>0 else np.ones_like(mos_rem)/len(mos_rem)
    i2 = rng.choice(len(v_rem), p=p2)
    return [villages[i1], v_rem[i2]]


def build_rollup(kg_summary_df: pd.DataFrame) -> pd.DataFrame:
    if kg_summary_df.empty:
        return pd.DataFrame(columns=['Kebele'])
    roll = (
        kg_summary_df
        .pivot_table(index='Kebele', columns='Group',
                     values=['Main_Target_Total','Main_Achieved_Total','Main_Deficit',
                             'Reserve_Target_Total','Reserve_Achieved_Total'], aggfunc='sum')
        .fillna(0)
    )
    roll.columns = [f"{a}_{b}" for a,b in roll.columns]
    roll = roll.reset_index()
    def get(col):
        return roll[col] if col in roll.columns else 0
    roll['Total_Main_Target'] = get('Main_Target_Total_Eligible') + get('Main_Target_Total_Non-eligible')
    roll['Total_Main_Achieved'] = get('Main_Achieved_Total_Eligible') + get('Main_Achieved_Total_Non-eligible')
    roll['Total_Main_Deficit'] = get('Main_Deficit_Eligible') + get('Main_Deficit_Non-eligible')
    roll['Total_Reserve_Target'] = get('Reserve_Target_Total_Eligible') + get('Reserve_Target_Total_Non-eligible')
    roll['Total_Reserve_Achieved'] = get('Reserve_Achieved_Total_Eligible') + get('Reserve_Achieved_Total_Non-eligible')
    return roll


# =============================
# Core routine
# =============================

def run_sampling(df_in: pd.DataFrame,
                 sheet_name: Optional[str],
                 villages_per_kebele: int = 2,
                 per_village_main: int = 15,
                 reserve_pct: float = 0.25,
                 seed: int = 20251031,
                 treat_unknown_as_eligible: bool = False):
    orig_df = df_in.copy()
    df = normalize_headers(df_in)

    # Detect columns
    woreda_col, kebele_col, village_col, name_col, elig_col = detect_columns(df)

    # Prepare minimal working frame + row id
    df['__row_id__'] = np.arange(len(df))
    wrk = df[[woreda_col, kebele_col, village_col, name_col, elig_col, '__row_id__']].copy()
    for c in [woreda_col, kebele_col, village_col, name_col, elig_col]:
        wrk[c] = wrk[c].astype(str).str.strip()

    wrk['Group'] = map_groups(wrk[elig_col], treat_unknown_as_eligible=treat_unknown_as_eligible)

    # Frame: keep Eligible/Non-eligible
    frame = wrk[wrk['Group'].isin(['Eligible','Non-eligible'])].copy()
    frame = frame[frame[kebele_col].notna() & frame[village_col].notna()].copy()
    frame[kebele_col] = frame[kebele_col].astype(str).str.strip()
    frame[village_col] = frame[village_col].astype(str).str.strip()

    # MOS per kebele-village
    mos = frame.groupby([kebele_col, village_col]).size().reset_index(name='MOS')

    rng = np.random.RandomState(seed)

    village_selection_rows = []
    kg_summary_rows = []
    main_idx_rows = []
    reserve_idx_rows = []

    for keb, sub_mos in mos.groupby(kebele_col):
        sub_frame = frame[frame[kebele_col] == keb]
        villages = sub_mos[village_col].tolist()
        mos_vals = sub_mos['MOS'].astype(float).values
        total_mos = float(mos_vals.sum())

        selected = pps_two_villages(rng, villages, mos_vals, k=villages_per_kebele)

        # Record selection
        village_selection_rows.append({
            'Kebele': keb,
            'Selected_Villages': ' | '.join(selected),
            'Selected_Village_Count': len(selected),
            'Village_MOS': ' | '.join(str(int(sub_mos.loc[sub_mos[village_col]==v,'MOS'].iloc[0])) for v in selected),
            'Total_MOS': int(total_mos)
        })

        for g in ['Eligible','Non-eligible']:
            g_sub = sub_frame[sub_frame['Group'] == g]
            avail_by_v = g_sub.groupby(village_col)['__row_id__'].nunique().to_dict()
            # per-village main targets (if only one selected village, collapse into it)
            if len(selected) == 1:
                main_targets = [per_village_main*2]
                reserve_targets = [math.ceil(reserve_pct * (per_village_main*2))]
            else:
                main_targets = [per_village_main]*min(2, len(selected))
                reserve_targets = [math.ceil(reserve_pct * per_village_main) for _ in range(len(main_targets))]

            # MAIN allocation with in-kebele rebalancing
            main_alloc = []
            for i, v in enumerate(selected):
                t = main_targets[i] if i < len(main_targets) else 0
                av = avail_by_v.get(v, 0)
                main_alloc.append(min(t, av))
            if len(selected) >= 2 and len(main_targets) == 2:
                short0 = main_targets[0] - main_alloc[0]
                room1 = max(0, avail_by_v.get(selected[1],0) - main_alloc[1])
                add = min(short0, room1)
                main_alloc[1] += add
                short1 = main_targets[1] - main_alloc[1]
                room0 = max(0, avail_by_v.get(selected[0],0) - main_alloc[0])
                add = min(short1, room0)
                main_alloc[0] += add

            main_target_total = int(sum(main_targets))
            main_achieved_total = int(sum(main_alloc))
            main_deficit = max(0, main_target_total - main_achieved_total)

            # Draw MAIN
            taken_ids = set()
            for i, v in enumerate(selected):
                take = int(main_alloc[i]) if i < len(main_targets) else 0
                if take > 0:
                    pool = g_sub[g_sub[village_col] == v]
                    pool = pool[~pool['__row_id__'].isin(taken_ids)]
                    take = min(take, len(pool))
                    if take > 0:
                        samp = pool.sample(n=take, random_state=rng)
                        taken_ids.update(samp['__row_id__'].tolist())
                        for rid in samp['__row_id__'].tolist():
                            main_idx_rows.append({'__row_id__': rid, 'Sample_Group': g, 'Sample_Type': 'Main', 'Village': v})

            # RESERVES based on initial per-village target (no overlap with mains)
            reserve_alloc = []
            for i, v in enumerate(selected):
                remaining = max(0, avail_by_v.get(v, 0) - (main_alloc[i] if i < len(main_alloc) else 0))
                t_res = int(reserve_targets[i]) if i < len(reserve_targets) else 0
                reserve_alloc.append(min(t_res, remaining))

            for i, v in enumerate(selected):
                take_res = int(reserve_alloc[i]) if i < len(reserve_alloc) else 0
                if take_res > 0:
                    pool = g_sub[g_sub[village_col] == v]
                    pool = pool[~pool['__row_id__'].isin(taken_ids)]
                    take_res = min(take_res, len(pool))
                    if take_res > 0:
                        samp_r = pool.sample(n=take_res, random_state=rng)
                        taken_ids.update(samp_r['__row_id__'].tolist())
                        for rid in samp_r['__row_id__'].tolist():
                            reserve_idx_rows.append({'__row_id__': rid, 'Sample_Group': g, 'Sample_Type': 'Reserve', 'Village': v})

            kg_summary_rows.append({
                'Kebele': keb,
                'Group': g,
                'Main_Target_Total': main_target_total,
                'Main_Achieved_Total': main_achieved_total,
                'Main_Deficit': int(main_deficit),
                'Reserve_Target_Total': int(sum(reserve_targets)),
                'Reserve_Achieved_Total': int(sum(reserve_alloc)),
            })

    # Merge indices back to ORIGINAL df
    full_with_id = orig_df.copy()
    full_with_id['__row_id__'] = np.arange(len(full_with_id))
    main_idx_df = pd.DataFrame(main_idx_rows)
    reserve_idx_df = pd.DataFrame(reserve_idx_rows)

    main_full = main_idx_df.merge(full_with_id, on='__row_id__', how='left') if not main_idx_df.empty else pd.DataFrame()
    reserve_full = reserve_idx_df.merge(full_with_id, on='__row_id__', how='left') if not reserve_idx_df.empty else pd.DataFrame()

    # Ordering within kebele/group
    keb_col_name = kebele_col if (not main_full.empty and kebele_col in main_full.columns) else 'Kebele'
    if not main_full.empty:
        main_full = main_full.sort_values([keb_col_name, 'Sample_Group', 'Village'])
        main_full['Sample_Order_in_KebeleGroup'] = main_full.groupby([keb_col_name, 'Sample_Group']).cumcount() + 1
    if not reserve_full.empty:
        reserve_full = reserve_full.sort_values([keb_col_name, 'Sample_Group', 'Village'])
        reserve_full['Reserve_Order_in_KebeleGroup'] = reserve_full.groupby([keb_col_name, 'Sample_Group']).cumcount() + 1

    village_sel_df = pd.DataFrame(village_selection_rows)
    kg_summary_df = pd.DataFrame(kg_summary_rows)
    roll_df = build_rollup(kg_summary_df)

    return main_full, reserve_full, village_sel_df, kg_summary_df, roll_df


# =============================
# Branding (Header & Footer)
# =============================

def render_header():
    st.markdown(f'''
        <style>
            .wfp-header {{
                background: linear-gradient(90deg, {PRIMARY_COLOR} 0%, #0f4b8a 100%);
                padding: 10px 16px; border-radius: 6px; color: #fff; margin-bottom: 8px;
            }}
            .wfp-header h1 {{ margin: 0; font-size: 1.4rem; }}
            .wfp-subtitle {{ font-size: 0.9rem; opacity: 0.9; }}
        </style>
        <div class="wfp-header">
            <h1>{AO_NAME}</h1>
            <div class="wfp-subtitle">{APP_TITLE}</div>
        </div>
    ''', unsafe_allow_html=True)


def render_footer():
    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    st.markdown(f'''
        <style>
            .wfp-footer {{ position: fixed; left: 0; right: 0; bottom: 0; 
                           background: #f6f9fc; border-top: 1px solid #e5e7eb; 
                           color: #334155; padding: 6px 12px; font-size: 0.85rem; }}
            .reportview-container .main .block-container {{ padding-bottom: 60px; }}
        </style>
        <div class="wfp-footer">{APP_FOOTER} &nbsp;|&nbsp; Generated: {now}</div>
    ''', unsafe_allow_html=True)


# =============================
# UI
# =============================

st.set_page_config(page_title=APP_TITLE, layout='wide')
render_header()

# Tabs: Run | Help | About
run_tab, help_tab, about_tab = st.tabs(["Run Sampling", "Help & Methodology", "About"])

with run_tab:
    st.caption('Design: Up to **2 villages** per kebele by PPS (MOS=HHs). Per village: **15 Eligible + 15 Non-eligible** mains; **25% reserves**. Deterministic with seed.')

    with st.sidebar:
        st.header('Parameters')
        villages_per_kebele = st.number_input('Villages per kebele (PPS)', 1, 5, value=2)
        per_village_main = st.number_input('Main per village per group', 1, 200, value=15)
        reserve_pct = st.number_input('Reserve fraction (e.g., 0.25 = 25%)', 0.0, 1.0, value=0.25, step=0.05)
        seed = st.number_input('Random seed', value=20251031, step=1)
        treat_unknown_as_eligible = st.checkbox('Treat unknown eligibility as Eligible', value=False, help='If unchecked, unknowns are excluded from the sampling frame.')

    uploaded = st.file_uploader('Upload source Excel (.xlsx)', type=['xlsx'])
    sheet_name = st.text_input('Sheet name (optional; leave blank to use the first sheet)')

    run = st.button('Run Sampling')

    if run:
        if uploaded is None:
            st.error('Please upload an Excel file.')
            st.stop()
        try:
            df_in = pd.read_excel(uploaded, sheet_name=sheet_name if sheet_name.strip() else None)
        except Exception as e:
            st.exception(e)
            st.stop()

        try:
            main_full, reserve_full, village_sel_df, kg_summary_df, roll_df = run_sampling(
                df_in=df_in,
                sheet_name=sheet_name if sheet_name.strip() else None,
                villages_per_kebele=int(villages_per_kebele),
                per_village_main=int(per_village_main),
                reserve_pct=float(reserve_pct),
                seed=int(seed),
                treat_unknown_as_eligible=bool(treat_unknown_as_eligible)
            )
        except Exception as e:
            st.exception(e)
            st.stop()

        col1, col2 = st.columns(2)
        with col1:
            st.subheader('Kebele Summary (Roll-up)')
            st.dataframe(roll_df, use_container_width=True)
            st.subheader('Village PPS Selection')
            st.dataframe(village_sel_df, use_container_width=True)
        with col2:
            st.subheader('Main Sample (preview)')
            st.dataframe(main_full.head(1000), use_container_width=True)
            st.subheader('Reserves (preview)')
            st.dataframe(reserve_full.head(1000), use_container_width=True)

        # Build downloadable Excel
        output_name = 'PPS_Sampling_Output.xlsx'
        buffer = BytesIO()
        with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
            if not main_full.empty:
                main_full.to_excel(writer, sheet_name='Sampled_Main_FullColumns', index=False)
            if not reserve_full.empty:
                reserve_full.to_excel(writer, sheet_name='Sampled_Reserves_FullColumns', index=False)
            village_sel_df.to_excel(writer, sheet_name='Village_PPS_Selection', index=False)
            kg_summary_df.to_excel(writer, sheet_name='Kebele_Group_Summary', index=False)
            roll_df.to_excel(writer, sheet_name='Kebele_Summary_Rollup', index=False)
        buffer.seek(0)

        st.download_button('Download Excel', data=buffer, file_name=output_name, mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        st.success('Done. You can adjust parameters on the left and re-run as needed.')
    else:
        st.info('Upload an Excel file, optionally set a sheet name, tweak parameters, then click **Run Sampling**.')

with help_tab:
    st.subheader('Help & Methodology')
    try:
        help_md = Path('HELP.md').read_text(encoding='utf-8')
    except Exception:
        help_md = '# Help & Methodology
This page documents usage, inputs, sampling logic, and outputs.'
    st.markdown(help_md, unsafe_allow_html=True)

with about_tab:
    st.subheader('About this app')
    st.markdown(f'''
- **Office:** {AO_NAME}
- **App:** {APP_TITLE}
- **Version:** 1.0.0
- **Design:** PPS (MOS=HHs) → select up to 2 villages per kebele; 15 mains per village per group; reserves = ceil(25% of per-village main); in‑kebele rebalancing for mains.
- **Reproducibility:** Set the **seed** to obtain the same draw again.
- **Contact:** Jijiga AO — Research, Assessment & Monitoring
    ''')

render_footer()
