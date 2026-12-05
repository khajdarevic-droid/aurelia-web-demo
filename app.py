"""Project Aurelia — editable, local Streamlit cyber audit planning demo."""
from __future__ import annotations

from collections import Counter
import html
import json

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from ui_i18n import tr, ai_language

from csf import CATEGORIES, defaults as mapping_defaults, coverage as category_coverage, normalize as normalize_mapping
from demo_ai import get_models, generate, risk_prompt, program_prompt, CLOUD_MODE, GEMINI_MODE, cloud_enabled
from scenario_v2 import export_v2, load as load_v2, normalize_notes
from extensions21 import defaults as assurance_defaults
from addon_ui21 import render_v21
from fact_center import render_fact_center, add_checks_to_json, load_checks, load_custom_products
from feedback import render_feedback
from high_impact import (
    review_candidates, normalize_reviews, review_status,
    save_review, export_complete_scenario, import_reviews,
    DECISIONS,
)
from core import (
    AUDITS, DEFAULT_CAPACITY, FUNCTIONS, YEARS, MAX_AUDIT_UNITS, next_audit_id, csv_bytes, defaults,
    import_scenario, normalize_audits, plan, risk_band, risk_score, scenario_json,
)

NAVY = "#0B1E35"
NAVY2 = "#132E4B"
TEAL = "#12C7C4"
BLUE = "#3489F5"
PURPLE = "#9A7CFE"
GOLD = "#F8B84E"
RED = "#F06B7B"
GREEN = "#28B48E"
FUNCTION_COLOR = {
    "Govern": "#3868F6", "Identify": "#986AF7", "Protect": "#14A8DF",
    "Detect": "#0CB6AC", "Respond": "#F39B3D", "Recover": "#3EB977"
}
BAND_COLOR = {"Critical": RED, "High": "#FF9860", "Moderate": GOLD, "Low": GREEN}

st.set_page_config(page_title="Aurelia Web Demo | Cyber Audit Command Center", page_icon="🛡️", layout="wide")

st.markdown("""
<style>
.stApp {background: linear-gradient(180deg, #08192D 0%, #0E2743 52%, #092039 100%); color: #EAF5FF;}
[data-testid="stSidebar"] {background: #102A45;}
[data-testid="stHeader"] {background: rgba(8,25,45,0.75);}
.block-container {padding-top: 1.65rem; max-width: 1540px;}
h1,h2,h3 {color: #F7FDFF !important; letter-spacing: -.025em;}
p,li,label, [data-testid="stCaptionContainer"] {color: #C4D8E9;}
[data-testid="stMetric"] {background: #153453; border: 1px solid #2B506D; border-radius: 14px; padding: 18px;}
[data-testid="stMetricLabel"] {color: #A8C6DC;}
[data-testid="stMetricValue"] {color: #69E9E1;}
div[data-testid="stTabs"] button {font-weight: 650;}
[data-testid="stDataFrame"] {border:1px solid #31516E; border-radius:12px;}
.hero {background: linear-gradient(115deg,#102E50 3%,#075C74 62%,#12A7B0 105%);
       border:1px solid #329CA9; border-radius:22px; padding:25px 31px; margin-bottom:22px;
       box-shadow:0 12px 32px #00000028;}
.eyebrow {color:#81F7EE; font-weight:700; font-size:12px; letter-spacing:2px;}
.hero-title {font-size:38px; font-weight:850; line-height:1.13; margin:9px 0 7px; color:white;}
.hero-sub {font-size:16px; color:#D5F9FC;}
.panel {border:1px solid #2B516F; border-radius:14px; background:#153453; padding:16px 21px;}
.panel h4{margin:0 0 8px; color:white; font-size:17px;}
.pill {display:inline-block; padding:4px 11px; border-radius:30px; background:#143955; border:1px solid #4B9CB3; color:#B5F8F3;font-size:12px;margin:6px 6px 0 0;}
</style>
""", unsafe_allow_html=True)

if "audits" not in st.session_state:
    st.session_state.audits = defaults()
if "csf_mapping" not in st.session_state:
    st.session_state.csf_mapping = mapping_defaults()
if "auditor_notes" not in st.session_state:
    st.session_state.auditor_notes = normalize_notes({})
if "ai_results" not in st.session_state:
    st.session_state.ai_results = {}
if "assurance21" not in st.session_state:
    st.session_state.assurance21 = assurance_defaults(st.session_state.audits)
if "high_impact_reviews" not in st.session_state:
    st.session_state.high_impact_reviews = {}
if "fact_checks" not in st.session_state:
    st.session_state.fact_checks = []
if "custom_os_products" not in st.session_state:
    st.session_state.custom_os_products = []
if "capacity" not in st.session_state:
    st.session_state.capacity = dict(DEFAULT_CAPACITY)
if "revision" not in st.session_state:
    st.session_state.revision = 0
if "pending_capacity" in st.session_state:
    for _yr, _slots in st.session_state.pop("pending_capacity").items():
        st.session_state[f"capacity_{_yr}"] = _slots

with st.sidebar:
    st.selectbox("🌐 Language / Jezik", ["English", "Bosanski"], key="aurelia_language")
    st.markdown(tr("## 🛡️ AURELIA 2.5"))
    st.caption(tr("CYBER AUDIT COMMAND CENTER"))
    st.markdown(tr("<span style='color:#69E9E1;font-weight:600'>Developed by Kemal Hajdarevic</span>"), unsafe_allow_html=True)
    st.divider()
    st.markdown(tr("#### Planning capacity"))
    capacity = {}
    for yr in YEARS:
        capacity[yr] = st.number_input(tr(f"{yr} · available audit slots"), min_value=0, max_value=30,
                                       value=int(st.session_state.capacity[yr]), step=1, key=f"capacity_{yr}")
    st.session_state.capacity = capacity
    st.caption(tr("A slot represents one audit engagement, not a standardized number of audit days."))
    st.divider()
    st.markdown(tr("#### Scenario management"))
    st.download_button(tr("⬇ Export scenario (JSON)"),
                       data=add_checks_to_json(export_complete_scenario(
                           export_v2(st.session_state.audits, capacity, st.session_state.csf_mapping, st.session_state.auditor_notes),
                           st.session_state.high_impact_reviews), st.session_state.fact_checks, st.session_state.custom_os_products),
                       file_name="aurelia_scenario.json", mime="application/json", use_container_width=True)
    uploaded = st.file_uploader(tr("Load saved scenario"), type="json")
    if uploaded is not None and st.button(tr("Import this scenario"), use_container_width=True):
        try:
            incoming, incoming_cap, incoming_mapping, incoming_notes = load_v2(uploaded.getvalue())
            st.session_state.audits = incoming
            st.session_state.capacity = incoming_cap
            st.session_state.csf_mapping = incoming_mapping
            st.session_state.auditor_notes = incoming_notes
            st.session_state.high_impact_reviews = import_reviews(uploaded.getvalue())
            st.session_state.fact_checks = load_checks(uploaded.getvalue())
            st.session_state.custom_os_products = load_custom_products(uploaded.getvalue())
            st.session_state.ai_results = {}
            st.session_state.assurance21 = assurance_defaults(st.session_state.audits)  # Legacy import has no v2.1 fields
            st.session_state.pending_capacity = incoming_cap
            st.session_state.revision += 1
            st.success(tr("Scenario imported."))
            st.rerun()
        except (ValueError, KeyError, TypeError, UnicodeDecodeError) as ex:
            st.error(tr(f"Cannot load scenario: {ex}"))
    if st.button(tr("↺ Reset all demo values"), use_container_width=True):
        st.session_state.audits = defaults()
        st.session_state.csf_mapping = mapping_defaults()
        st.session_state.auditor_notes = normalize_notes({})
        st.session_state.high_impact_reviews = {}
        st.session_state.fact_checks = []
        st.session_state.custom_os_products = []
        st.session_state.ai_results = {}
        st.session_state.assurance21 = assurance_defaults(st.session_state.audits)
        st.session_state.capacity = dict(DEFAULT_CAPACITY)
        st.session_state.pending_capacity = dict(DEFAULT_CAPACITY)
        st.session_state.revision += 1
        st.rerun()
    st.divider()
    st.caption(tr("🌍 PUBLIC DEMO · synthetic exercise data only · optional external Qwen AI service"))
    st.caption(tr("NIST CSF 2.0: https://www.nist.gov/cyberframework"))

planned, warnings = plan(st.session_state.audits, capacity)
df = pd.DataFrame(planned)
planned_df = df.loc[df["year"].notna()].copy()
if not planned_df.empty:
    planned_df["year"] = planned_df["year"].astype(int)

st.markdown(tr(f"""
<div class="hero">
  <div class="eyebrow">{"FIKTIVNA CENTRALNA BANKA • JAVNA VJEŽBA PLANIRANJA" if st.session_state.aurelia_language == "Bosanski" else "FICTIONAL CENTRAL BANK • PUBLIC PLANNING EXERCISE"}</div>
  <div class="hero-title">PROJECT AURELIA <span style="font-size:15px; color:#C8FFFF">WEB DEMO</span></div>
  <div class="hero-sub">{"Interaktivno planiranje interne revizije kibernetičke sigurnosti na osnovu rizika" if st.session_state.aurelia_language == "Bosanski" else "Interactive, risk-based cybersecurity internal audit planning"} &nbsp;•&nbsp; 2027–2029</div>
  <span class="pill">{len(df)} {"revizorskih oblasti" if st.session_state.aurelia_language == "Bosanski" else "audit units"}</span><span class="pill">NIST CSF 2.0</span>
  <span class="pill">{tr("5 × 5 risk model")}</span><span class="pill">{tr("Scenario simulator")}</span><span class="pill">{tr("Illustrative advisor")}</span><span class="pill">{tr("CSF gap analyzer")}</span><span class="pill">{tr("Assurance history")}</span>
</div>
"""), unsafe_allow_html=True)

st.warning(tr("PUBLIC EXERCISE ONLY: All default risk scores, NIST mappings and audit dates are fictitious. Do not upload or enter confidential audit material. If live OpenRouter or Gemini is selected, synthetic exercise data will be sent to that external provider. All AI output requires human review."))

for issue in warnings:
    st.warning(issue)

k1,k2,k3,k4,k5 = st.columns(5)
k1.metric(tr("Audit universe"), len(df))
k2.metric(tr("Scheduled engagements"), len(planned_df))
k3.metric(tr("Unplanned units"), len(df)-len(planned_df))
k4.metric(tr("Critical-risk units"), int((df["band"] == "Critical").sum()))
k5.metric(tr("CSF functions covered"), f"{df['function'].nunique()} / 6")

tabs = st.tabs([tr("📊 Command dashboard"), tr("🧩 Audit universe"), tr("🔥 What-if simulator"), tr("🗓️ Smart audit planner"), tr("🛡️ CSF overview"), tr("🧠 AI Risk Advisor"), tr("📝 AI Audit Program"), tr("🧭 CSF Gap Analyzer"), tr("📤 Export & methodology"), tr("🧩 Enhanced CSF & assurance 2.1"), tr("⚠️ High-Impact Review"), tr("🔎 Evidence & Fact-Check"), tr("💬 Feedback & Suggestions")])

with tabs[0]:
    left, right = st.columns([1.13, 1])
    with left:
        st.subheader(tr("Risk portfolio · 5×5"))
        matrix = [[0 for _ in range(5)] for _ in range(5)]
        for r in planned:
            matrix[r["likelihood"]-1][r["impact"]-1] += 1
        # Display-only levels. The underlying risk score, risk band and audit
        # scheduling logic remain unchanged throughout Aurelia.
        # 0=Low, 1=Moderate/Impact alert, 2=High, 3=Critical.
        def matrix_visual_level(impact, likelihood):
            score = impact * likelihood
            if score >= 20:
                return 3
            if score >= 15:
                return 2
            if score >= 8:
                return 1
            # Impact alert: high or catastrophic consequences should not be
            # visually presented as green even at low likelihood.
            if impact >= 4:
                return 1
            return 0

        visual_z = []
        annotations = []
        for like in range(1, 6):
            visual_row = []
            for impact in range(1, 6):
                score = like * impact
                visual_level = matrix_visual_level(impact, like)
                visual_row.append(visual_level + 0.5)
                count = matrix[like - 1][impact - 1]
                is_impact_alert = score < 8 and impact >= 4
                label = f"{score} ⚠" if is_impact_alert else str(score)
                annotations.append(dict(
                    x=impact, y=like,
                    text=f"<b>{label}</b><br><span style='font-size:10px'>{count} audits</span>",
                    showarrow=False, font=dict(size=13, color="#FFFFFF"),
                ))
            visual_z.append(visual_row)

        # Use four discrete color classes, not a continuous score gradient.
        discrete_colors = [
            [0.0, "#219A78"], [0.24999, "#219A78"],
            [0.25, "#E3AF40"], [0.49999, "#E3AF40"],
            [0.5, "#DE8849"], [0.74999, "#DE8849"],
            [0.75, "#D45C62"], [1.0, "#D45C62"],
        ]
        heat = go.Figure(go.Heatmap(
            z=visual_z, x=list(range(1, 6)), y=list(range(1, 6)),
            zmin=0, zmax=4, colorscale=discrete_colors,
            showscale=False, xgap=3, ygap=3,
            customdata=[[like * impact for impact in range(1, 6)] for like in range(1, 6)],
            hovertemplate=(
                "Impact: %{x}<br>Likelihood: %{y}<br>"
                "Inherent score: %{customdata}/25<extra></extra>"
            ),
        ))
        heat.update_layout(annotations=annotations, xaxis=dict(title="Impact →",dtick=1,range=[.5,5.5]),
                           yaxis=dict(title="Likelihood →",dtick=1,range=[.5,5.5]),height=415,
                           margin=dict(l=65,r=18,t=12,b=55),paper_bgcolor=NAVY2,plot_bgcolor=NAVY2,
                           font=dict(color="#D7E9F7"))
        st.plotly_chart(heat, use_container_width=True)
        st.caption(
            tr("Colors show an illustrative visual treatment: green = Low, yellow = "
            "Moderate or high-impact alert, orange = High, red = Critical. "
            "⚠ indicates Impact 4–5 with low score (1–7): these cells are "
            "highlighted for review, but their calculated score and official "
            "risk band remain unchanged. This is not a NIST-prescribed matrix.")
        )
    with right:
        st.subheader(tr("Three-year audit roadmap"))
        yearly = pd.DataFrame([{"Year":str(y),"Audit units":int((planned_df["year"]==y).sum()),"Capacity":capacity[y]} for y in YEARS])
        fig = go.Figure()
        fig.add_bar(x=yearly["Year"], y=yearly["Audit units"], name="Scheduled audits",marker_color=[TEAL,BLUE,PURPLE])
        fig.add_scatter(x=yearly["Year"],y=yearly["Capacity"],mode="markers+lines",name="Available slots",
                        marker=dict(color=GOLD,size=12),line=dict(color=GOLD,width=2,dash="dash"))
        fig.update_layout(height=315,paper_bgcolor=NAVY2,plot_bgcolor=NAVY2,
                          font=dict(color="#D7E9F7"),margin=dict(l=30,r=15,t=12,b=35),
                          legend=dict(orientation="h",y=1.15),yaxis=dict(title="Audit engagements",rangemode="tozero",dtick=1),
                          xaxis=dict(title=""))
        st.plotly_chart(fig,use_container_width=True)
        st.markdown(tr("<div class='panel'><h4>Decision logic</h4>Reserve fixed-year audits → rank the remaining audits by score → fill earliest available slots. Scores and years update immediately when assumptions change.</div>"),unsafe_allow_html=True)
    st.subheader(tr("Top audit priorities"))
    top = df.sort_values(["score","impact","id"],ascending=[False,False,True]).head(7)
    st.dataframe(top[["audit_unit","function","impact","likelihood","score","band","year"]].rename(columns={
        "audit_unit":"Audit unit","function":"CSF function","impact":"Impact","likelihood":"Likelihood",
        "score":"Risk","band":"Band","year":"Plan year"}),hide_index=True,use_container_width=True)
    high_impact = review_candidates(planned)
    if high_impact:
        unresolved = sum(review_status(r, st.session_state.high_impact_reviews) != "Decision documented" for r in high_impact)
        st.warning(
            tr(f"⚠ High-consequence review: {len(high_impact)} audit area(s) need explicit consideration "
            f"({unresolved} without a current documented decision). "
            "Open the 'High-Impact Review' tab. Their mathematical risk bands and plan years are unchanged.")
        )
    else:
        st.caption(tr("No audit area currently triggers the additional high-consequence review rule."))

with tabs[1]:
    st.subheader(tr("Audit universe · edit assumptions"))
    st.write(tr("Change impact, likelihood, audit title, CSF function or required year. The plan recalculates automatically after you apply edits."))
    edit_df = pd.DataFrame(st.session_state.audits)
    cols = ["id","audit_unit","function","impact","likelihood","fixed_year","scope"]
    edited = st.data_editor(edit_df[cols],hide_index=True,use_container_width=True,num_rows="fixed",
        key=f"editor_{st.session_state.revision}",
        column_config={
            "id":st.column_config.NumberColumn("#",disabled=True,width="small"),
            "audit_unit":st.column_config.TextColumn(tr("Audit unit"),required=True,width="large"),
            "function":st.column_config.SelectboxColumn(tr("Primary CSF"),options=list(FUNCTIONS),required=True,width="medium"),
            "impact":st.column_config.NumberColumn(tr("Impact"),min_value=1,max_value=5,step=1,required=True,width="small"),
            "likelihood":st.column_config.NumberColumn(tr("Likelihood"),min_value=1,max_value=5,step=1,required=True,width="small"),
            "fixed_year":st.column_config.SelectboxColumn(tr("Required year"),options=["Auto","2027","2028","2029"],required=True,width="medium"),
            "scope":st.column_config.TextColumn(tr("Topical requirements / scope"),width="large"),
        })
    if st.button(tr("✅ Apply audit universe changes"),type="primary"):
        try:
            st.session_state.audits = normalize_audits(edited.to_dict("records"))
            st.session_state.revision += 1
            st.rerun()
        except ValueError as ex:
            st.error(str(ex))
    st.caption(tr("'Required year' reserves a specific year; 'Auto' lets the risk-based planner allocate the audit."))

    st.divider()
    st.markdown(tr("### ➕ Add new audit area"))
    st.caption(tr("Add a fictional audit engagement to the current session. It will be included in risk scoring, "
               "the 2027–2029 plan, CSF mapping, AI tools, and JSON/CSV exports."))
    if len(st.session_state.audits) >= MAX_AUDIT_UNITS:
        st.warning(tr(f"Maximum of {MAX_AUDIT_UNITS} audit areas reached."))
    else:
        with st.form("add_audit_area", clear_on_submit=True):
            new_name = st.text_input(tr("Audit area name *"), max_chars=160, placeholder=tr("e.g. API security and application interfaces"))
            new_scope = st.text_area(tr("Scope / audit requirements"), max_chars=2000,
                                     placeholder=tr("Define systems, risks and audit boundaries using fictional data only."))
            left_a, right_a = st.columns(2)
            with left_a:
                new_function = st.selectbox(tr("Primary NIST CSF function"), FUNCTIONS, format_func=tr)
                new_impact = st.selectbox(tr("Impact (1–5)"), [1, 2, 3, 4, 5], index=2, format_func=tr)
            with right_a:
                new_fixed = st.selectbox(tr("Required audit year"), ["Auto", "2027", "2028", "2029"], format_func=tr)
                new_likelihood = st.selectbox(tr("Likelihood (1–5)"), [1, 2, 3, 4, 5], index=2, format_func=tr)
            submitted_new = st.form_submit_button(tr("➕ Add audit area"), type="primary")
        if submitted_new:
            if not new_name.strip():
                st.error(tr("Enter an audit area name."))
            elif any(new_name.strip().casefold() == a["audit_unit"].casefold() for a in st.session_state.audits):
                st.error(tr("An audit area with that name already exists."))
            else:
                new_id = next_audit_id(st.session_state.audits)
                new_record = dict(id=new_id, audit_unit=new_name.strip(), function=new_function,
                                  impact=int(new_impact), likelihood=int(new_likelihood),
                                  fixed_year=new_fixed, scope=new_scope.strip())
                try:
                    updated_audits = normalize_audits(st.session_state.audits + [new_record])
                    st.session_state.audits = updated_audits
                    st.session_state.csf_mapping[str(new_id)] = []
                    st.session_state.auditor_notes[str(new_id)] = ""
                    st.session_state.assurance21[str(new_id)] = assurance_defaults(updated_audits)[str(new_id)]
                    st.session_state.ai_results = {}
                    st.session_state.revision += 1
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
    st.info(tr("New audit areas may remain **Unplanned** when available audit slots are full. "
            "Adjust Planning capacity in the sidebar if a new engagement should be scheduled. "
            "Use Export scenario (JSON) to save your additions."))

with tabs[2]:
    st.subheader(tr("What-if simulator · change the risk, watch the plan move"))
    selected_id = st.selectbox(tr("Select audit unit"),options=[r["id"] for r in st.session_state.audits],
                               format_func=lambda i: next(r["audit_unit"] for r in st.session_state.audits if r["id"]==i))
    selected = next(r for r in st.session_state.audits if r["id"]==selected_id)
    c1,c2 = st.columns(2)
    with c1:
        simulate_impact = st.slider(tr("Impact"),1,5,int(selected["impact"]),key=f"sim_i_{selected_id}")
    with c2:
        simulate_likelihood = st.slider(tr("Likelihood"),1,5,int(selected["likelihood"]),key=f"sim_l_{selected_id}")
    scenario = [dict(r) for r in st.session_state.audits]
    for r in scenario:
        if r["id"]==selected_id:
            r["impact"] = simulate_impact
            r["likelihood"] = simulate_likelihood
    alternative, alternative_issues = plan(scenario, capacity)
    before = next(r for r in planned if r["id"]==selected_id)
    after = next(r for r in alternative if r["id"]==selected_id)
    a,b,c,d = st.columns(4)
    a.metric(tr("Current score"),f"{before['score']} / 25")
    b.metric(tr("Simulated score"),f"{after['score']} / 25",delta=after['score']-before['score'])
    c.metric(tr("Current year"),str(before["year"] or "Unplanned"))
    d.metric(tr("Simulated year"),str(after["year"] or "Unplanned"))
    if after["year"] == before["year"]:
        st.info(tr("This change does not move the selected audit under the current capacities and fixed-year constraints. Other audit positions may still change."))
    else:
        st.success(tr(f"Planning change: this audit moves from {before['year'] or 'Unplanned'} to {after['year'] or 'Unplanned'}."))
    moved = []
    before_map = {r["id"]:r["year"] for r in planned}
    for r in alternative:
        if before_map[r["id"]] != r["year"]:
            moved.append({"Audit unit":r["audit_unit"],"Before":before_map[r["id"]] or "Unplanned",
                          "After":r["year"] or "Unplanned"})
    if moved:
        st.markdown(tr("**Other scheduling impacts**"))
        st.dataframe(pd.DataFrame(moved),hide_index=True,use_container_width=True)
    if alternative_issues:
        for item in alternative_issues:
            st.warning(item)
    if st.button(tr("⚡ Apply this scenario to the plan"),type="primary"):
        st.session_state.audits = scenario
        st.session_state.revision += 1
        st.rerun()
    st.caption(tr("What-if changes are temporary until you select Apply. They do not represent an institutional risk assessment."))

with tabs[3]:
    st.subheader(tr("Smart audit planner · 2027–2029"))
    st.write(tr("The schedule is capacity-aware and prioritized by risk. Use the sidebar to adjust audit slots per year."))
    cols = st.columns(3)
    for col,yr,accent in zip(cols,YEARS,[TEAL,BLUE,PURPLE]):
        sub = sorted([r for r in planned if r["year"]==yr],key=lambda r:(-r["score"],r["id"]))
        with col:
            st.markdown(tr(f"<div class='panel'><h4 style='color:{accent}'>{yr} · {len(sub)} / {capacity[yr]} engagements</h4></div>"),unsafe_allow_html=True)
            if not sub:
                st.caption(tr("No audits allocated"))
            for r in sub:
                st.markdown(tr(f"**{r['id']:02d}. {r['audit_unit']}**"))
                st.caption(tr(f"Risk {r['score']}/25 · {r['band']} · {r['function']}"))
                st.divider()
    coverage = len(planned_df)/len(df)*100
    st.progress(coverage/100,text=f"Defined audit universe scheduled: {coverage:.1f}% ({len(planned_df)}/{len(df)})")
    if len(planned_df)<len(df):
        st.error(tr("Not all audit units fit. Increase capacity or reconsider fixed-year requirements."))
    else:
        st.success(tr(f"All {len(df)} {"revizorskih oblasti" if st.session_state.aurelia_language == "Bosanski" else "audit units"} are scheduled across 2027–2029."))
    st.caption(tr("This is *planned* coverage, not performed audit coverage. Mandatory annual audits, engagement duration and resource availability require separate validation."))

with tabs[4]:
    st.subheader(tr("NIST CSF 2.0 · primary-function coverage"))
    names = {"Govern":"Strategy, accountability and risk oversight",
             "Identify":"Understand assets and cybersecurity risks",
             "Protect":"Safeguard systems, data and access",
             "Detect":"Discover and analyze potential attacks",
             "Respond":"Contain and manage cybersecurity incidents",
             "Recover":"Restore affected operations and services"}
    counts = Counter(r["function"] for r in planned)
    csf_df = pd.DataFrame([{"Function":f,"Audit units":counts.get(f,0),"Purpose":names[f]} for f in FUNCTIONS])
    f = px.bar(csf_df,x="Function",y="Audit units",color="Function",color_discrete_map=FUNCTION_COLOR,
               text="Audit units",hover_data=["Purpose"])
    f.update_traces(textposition="outside",marker_line_width=0)
    f.update_layout(showlegend=False,paper_bgcolor=NAVY2,plot_bgcolor=NAVY2,
                    font=dict(color="#D7E9F7"),height=380,margin=dict(l=30,r=30,t=15,b=45),
                    yaxis=dict(dtick=1,title="Audit units",rangemode="tozero"))
    st.plotly_chart(f,use_container_width=True)
    st.dataframe(csf_df,hide_index=True,use_container_width=True)
    st.info(tr("Each audit unit has **one primary CSF function for planning visualization**, but audit testing may address several functions. This is not a full subcategory-level CSF assessment."))
    st.markdown(tr("**Illustrative multi-function links**"))
    st.markdown(tr("- OS lifecycle: **Identify**, with **Protect** and **Govern** considerations.\n- SIEM: **Detect**, with **Respond** linkages.\n- Cryptography: **Protect**, with **Govern** responsibilities.\n- Backups: **Recover**, with **Protect** dependencies."))

# ----- Aurelia 2.0 add-ons: purely local AI and category-level CSF mapping -----
unit_names = {r["id"]: r["audit_unit"] for r in st.session_state.audits}
planned_by_id = {r["id"]: r for r in planned}

with tabs[5]:
    st.subheader(tr("🧠 AI Risk Advisor · Choose AI provider"))
    st.caption(tr("Choose Demo, OpenRouter, or Google Gemini. Each live service has a separate session limit. Use fictional data only."))
    models = get_models()
    if not models:
        st.warning(tr("Demonstration draft generator unavailable."))
    else:
        st.info(tr("Choose OpenRouter or Gemini directly; neither service calls the other." if cloud_enabled() else "Demo is available. Add OPENROUTER_API_KEY and/or GEMINI_API_KEY in Streamlit Secrets to enable live AI."))
    selected_model = st.selectbox(tr("Drafting mode"), models if models else ["Illustrative templates"], key="risk_model", format_func=tr)
    ai_id = st.selectbox(tr("Audit engagement"), list(unit_names), format_func=lambda i: f"{i:02d} · {unit_names[i]}", key="ai_risk_id")
    selected_risk = planned_by_id[ai_id]
    r1,r2,r3 = st.columns(3)
    r1.metric(tr("Inherent risk score"),f"{selected_risk['score']} / 25")
    r2.metric(tr("Risk band"), selected_risk['band'])
    r3.metric(tr("Proposed schedule"),str(selected_risk['year'] or 'Unplanned'))
    note = st.text_area(tr("Illustrative context only (optional; DO NOT enter real or confidential information)"),
        value=st.session_state.auditor_notes[str(ai_id)], height=135, key=f"risk_notes_{ai_id}",
        help=tr("Enter only information cleared for local processing. Clearly distinguish facts from assumptions."))
    st.session_state.auditor_notes[str(ai_id)]=note
    if st.button(tr("✨ Generate risk analysis"),type="primary",disabled=not models, key="run_risk"):
        try:
            with st.spinner(tr("Preparing risk commentary...")):
                output=generate(selected_model,ai_language(risk_prompt(selected_risk,note,selected_risk['year'])))
            st.session_state.ai_results[f"risk_{ai_id}_{selected_model}_{st.session_state.aurelia_language}"]=output
        except RuntimeError as err:
            st.error(str(err))
    current_result=st.session_state.ai_results.get(f"risk_{ai_id}_{selected_model}_{st.session_state.aurelia_language}")
    if current_result:
        st.markdown(tr("#### Live AI draft — human review required" if selected_model in (CLOUD_MODE, GEMINI_MODE) else "#### Illustrative template — NOT live AI"))
        st.markdown(current_result)
        st.download_button(tr("⬇ Download analysis (.txt)"),current_result,
            file_name=f"aurelia_risk_analysis_{ai_id:02d}.txt",mime="text/plain",key="download_risk")
    st.info(tr("The AI cannot change your planning scores or schedule. Use the Audit Universe / What-if tabs to make and approve changes."))

with tabs[6]:
    st.subheader(tr("📝 AI Audit Program · Choose AI provider"))
    st.caption(tr("Choose Demo, OpenRouter, or Google Gemini directly. Live requests leave Streamlit Cloud; use fictitious examples only."))
    models_program = get_models()
    program_model = st.selectbox(tr("Drafting mode"),models_program if models_program else ["Illustrative templates"],key="program_model", format_func=tr)
    program_id=st.selectbox(tr("Audit engagement"),list(unit_names),format_func=lambda i:f"{i:02d} · {unit_names[i]}",key="program_id")
    pr=planned_by_id[program_id]
    mapped=st.session_state.csf_mapping[str(program_id)]
    st.write(tr("**Illustrative relevant CSF 2.0 categories:** "+(", ".join(mapped) if mapped else "Not mapped")))
    program_context=st.text_area(tr("Illustrative scope / assumptions only (no real or confidential information)"),
        value=st.session_state.auditor_notes[str(program_id)],height=135,key=f"program_notes_{program_id}")
    st.session_state.auditor_notes[str(program_id)]=program_context
    if st.button(tr("✨ Generate audit work program"),type="primary",disabled=not models_program,key="run_program"):
        try:
            with st.spinner(tr("Preparing illustrative audit work program...")):
                output=generate(program_model,ai_language(program_prompt(pr,program_context,
                    [{"code":c,"category":CATEGORIES[c][1]} for c in mapped])))
            st.session_state.ai_results[f"program_{program_id}_{program_model}_{st.session_state.aurelia_language}"]=output
        except RuntimeError as err:
            st.error(str(err))
    program_result=st.session_state.ai_results.get(f"program_{program_id}_{program_model}_{st.session_state.aurelia_language}")
    if program_result:
        st.markdown(tr("#### Live AI work program — human review required" if program_model in (CLOUD_MODE, GEMINI_MODE) else "#### Illustrative template — NOT live AI"))
        st.markdown(program_result)
        st.download_button(tr("⬇ Download work program (.md)"),program_result,
            file_name=f"aurelia_audit_program_{program_id:02d}.md",mime="text/markdown",key="download_program")
    if not models_program:
        st.warning(tr("The public demonstration template generator is unavailable."))

with tabs[7]:
    st.subheader(tr("🧭 NIST CSF 2.0 · category-level coverage gap analyzer"))
    st.caption(tr("Coverage means a planned audit has been tagged to a CSF category. It does NOT prove the security control is implemented, effective, or tested."))
    coverage_year=st.selectbox(tr("Planning horizon"),["Full 2027–2029 plan", "Through 2027", "Through 2028", "Through 2029"],key="csf_horizon", format_func=tr)
    horizon={"Full 2027–2029 plan":2029,"Through 2027":2027,"Through 2028":2028,"Through 2029":2029}[coverage_year]
    relevant=[r for r in planned if r['year'] is not None and r['year']<=horizon]
    cov=category_coverage(relevant,st.session_state.csf_mapping)
    covered=sum(bool(x) for x in cov.values())
    v1,v2,v3=st.columns(3)
    v1.metric(tr("Categories mapped"),f"{covered} / {len(CATEGORIES)}")
    v2.metric(tr("Potential coverage gaps"),len(CATEGORIES)-covered)
    v3.metric(tr("Scheduled engagements in horizon"),len(relevant))
    st.progress(covered/len(CATEGORIES),text=f"Illustrative mapped category coverage: {covered/len(CATEGORIES):.1%}")
    frame=[]
    for code,(func,title) in CATEGORIES.items():
        ids=cov[code]
        frame.append({'Category':code,'NIST function':func,'Category name':title,
                      'Mapped scheduled audits':len(ids),'Audit IDs':', '.join(map(str,ids)),
                      'Status':'Mapped' if ids else 'Unmapped'})
    by_function=[]
    for fname in FUNCTIONS:
        relevant_cat=[row for row in frame if row['NIST function']==fname]
        by_function.append({'Function':fname,'Mapped':sum(row['Status']=='Mapped' for row in relevant_cat),
                            'Unmapped':sum(row['Status']=='Unmapped' for row in relevant_cat)})
    coverage_chart=go.Figure()
    coverage_chart.add_bar(name='Mapped to scheduled audits',x=[r['Function'] for r in by_function],
                           y=[r['Mapped'] for r in by_function],marker_color=TEAL)
    coverage_chart.add_bar(name='Unmapped',x=[r['Function'] for r in by_function],
                           y=[r['Unmapped'] for r in by_function],marker_color=RED)
    coverage_chart.update_layout(barmode='stack',height=300,paper_bgcolor=NAVY2,plot_bgcolor=NAVY2,
                                 font=dict(color='#D7E9F7'),margin=dict(l=20,r=10,t=12,b=25),
                                 legend=dict(orientation='h',y=1.18),yaxis=dict(title='CSF categories',dtick=1))
    st.plotly_chart(coverage_chart,use_container_width=True)
    st.dataframe(pd.DataFrame(frame),hide_index=True,use_container_width=True)
    gaps=[f"{row['Category']} — {row['Category name']}" for row in frame if row['Status']=='Unmapped']
    if gaps:
        st.warning(tr('Categories with no mapped scheduled audit in the selected horizon: '+', '.join(gaps)))
    else:
        st.success(tr('Every CSF category has at least one illustrative audit mapping in this horizon.'))
    st.divider()
    st.markdown(tr("#### Curate mappings for an audit unit"))
    map_id=st.selectbox(tr("Audit engagement"),list(unit_names),format_func=lambda i:f"{i:02d} · {unit_names[i]}",key="csf_map_id")
    labels={code:f"{code} · {name} ({func})" for code,(func,name) in CATEGORIES.items()}
    mapped_codes=st.multiselect(tr("Relevant CSF categories (editable)"),options=list(CATEGORIES),
        default=st.session_state.csf_mapping[str(map_id)],format_func=lambda c:labels[c],key=f"map_codes_{map_id}_{st.session_state.revision}")
    if st.button(tr("✅ Save CSF mapping"),type="primary"):
        st.session_state.csf_mapping[str(map_id)]=mapped_codes
        st.session_state.revision += 1
        st.rerun()
    st.download_button(tr("⬇ Export category coverage CSV"),data=pd.DataFrame(frame).to_csv(index=False).encode('utf-8-sig'),
        file_name="aurelia_csf_category_coverage.csv",mime="text/csv")
    st.caption(tr('Reference: NIST CSF 2.0 (NIST CSWP 29, Appendix A), https://doi.org/10.6028/NIST.CSWP.29 . Audit-to-category tags are exercise assumptions.'))

with tabs[8]:
    st.subheader(tr("Export plan and document planning assumptions"))
    st.download_button(tr("⬇ Download audit plan (CSV)"),data=csv_bytes(planned),
                       file_name="project_aurelia_audit_plan_2027_2029.csv",mime="text/csv",use_container_width=True)
    st.download_button(tr("⬇ Download full scenario (JSON)"),data=add_checks_to_json(export_complete_scenario(
                           export_v2(st.session_state.audits,capacity,st.session_state.csf_mapping,st.session_state.auditor_notes),
                           st.session_state.high_impact_reviews), st.session_state.fact_checks, st.session_state.custom_os_products),
                       file_name="project_aurelia_scenario.json",mime="application/json",use_container_width=True)
    st.markdown(tr("""
    **Methodology for the exercise**

    - Inherent risk: **Impact × Likelihood**, using integers 1–5.
    - Risk bands: **Low 1–7**, **Moderate 8–14**, **High 15–19**, **Critical 20–25**.
    - High-consequence review is an additional governance flag (Impact 5 with Likelihood 1–2, or Impact 4 with Likelihood 1). It does **not** change scores, bands or scheduling automatically.
    - Fixed-year requirements are allocated before other audit units.
    - Remaining units are ranked by risk score, then impact, then ID; they are scheduled into the earliest year with available capacity.
    - Audit coverage is measured against the **current audit universe**, not all possible cybersecurity risks or NIST CSF subcategories.
    - CSF classification is **illustrative primary mapping**, not a normative NIST requirement.

    **Governance caution:** Risk scores, audit slots, and years are demo assumptions. For a real audit plan, validate business criticality, current controls, audit findings, mandatory review cycles, staff-days, specialist skills and approvals. An ISO 27001 certificate does not replace testing the effectiveness of cybersecurity controls.
    """))
    st.caption(tr("Source framework: NIST CSF 2.0 — https://www.nist.gov/cyberframework"))

with tabs[10]:
    st.subheader(tr("⚠️ High-Impact Risks Requiring Review"))
    st.caption(
        tr("Additional professional-judgment workflow — NOT an automatic Critical rating. "
        "Illustrative rule: Impact 5 and Likelihood 1–2, or Impact 4 and Likelihood 1. "
        "The original impact × likelihood score, band and calculated audit schedule remain unchanged.")
    )
    candidates = review_candidates(planned)
    review_rows = []
    for r in candidates:
        review_rows.append({
            "ID": r["id"], "Audit area": r["audit_unit"],
            "Impact": r["impact"], "Likelihood": r["likelihood"],
            "Score": r["score"], "Risk band": r["band"],
            "Plan year": r["year"] or "Unplanned",
            "Review status": review_status(r, st.session_state.high_impact_reviews),
        })
    if not review_rows:
        st.success(tr("No areas meet the illustrative high-consequence review rule in this scenario."))
    else:
        st.dataframe(pd.DataFrame(review_rows), hide_index=True, use_container_width=True)
        area = st.selectbox(
            tr("Select flagged audit area"),
            options=[r["id"] for r in candidates],
            format_func=lambda i: next(f"{r['id']:02d} · {r['audit_unit']}" for r in candidates if r["id"] == i),
            key="high_impact_unit",
        )
        chosen = next(r for r in candidates if r["id"] == area)
        previous = st.session_state.high_impact_reviews.get(str(area), {})
        if previous and review_status(chosen, st.session_state.high_impact_reviews) == "Re-review required":
            st.warning(tr("The impact or likelihood changed since the previous decision. Reassess and save a new decision."))
        st.markdown(
            tr(f"**Original rating:** {chosen['impact']} × {chosen['likelihood']} = "
            f"{chosen['score']}/25 ({chosen['band']}) · **Calculated year:** "
            f"{chosen['year'] or 'Unplanned'}")
        )
        st.info(
            tr("Before documenting a decision, assess why likelihood is low, the criticality "
            "of the affected function, single points of failure, recovery arrangements, "
            "previous audits and open recommendations.")
        )
        with st.form(key=f"high_impact_review_form_{area}"):
            options = list(DECISIONS)
            default_choice = previous.get("decision", options[0])
            decision = st.selectbox(tr("Proposed audit treatment"), options,
                                    index=options.index(default_choice) if default_choice in options else 0, format_func=tr)
            rationale = st.text_area(
                tr("Document the professional rationale (required; fictional training data only)"),
                value=previous.get("rationale", ""), height=145,
                max_chars=2000,
                help=tr("Record why the high-consequence area warrants this treatment; do not enter real institutional data."),
            )
            reviewer = st.text_input(
                tr("Reviewer / role (optional, fictional)"),
                value=previous.get("reviewer", ""), max_chars=100,
            )
            submitted = st.form_submit_button(tr("✅ Save documented decision"), type="primary")
        if submitted:
            try:
                saved = save_review(chosen, decision, rationale, reviewer)
                st.session_state.high_impact_reviews[str(area)] = saved
                st.success(tr("Decision documented for this audit area. It does not alter the audit plan."))
            except ValueError as exc:
                st.error(str(exc))
        st.caption(
            tr("To include an area in a different audit year, make a separately authorized change "
            "under Audit Universe → Required year and Apply changes. The review decision alone "
            "never edits the planning algorithm.")
        )
    st.download_button(
        tr("⬇ Download review decisions (JSON)"),
        data=json.dumps({"project": "Aurelia", "high_impact_reviews": normalize_reviews(
            st.session_state.high_impact_reviews)}, ensure_ascii=False, indent=2),
        file_name="aurelia_high_impact_reviews.json", mime="application/json",
        use_container_width=True,
    )
    st.caption(
        tr("Review decisions are session-local. Export the full scenario JSON to retain them; "
        "they can be restored through Load saved scenario. A risk classification rule "
        "must be approved separately before institutional use.")
    )

with tabs[11]:
    render_fact_center(st.session_state.audits)

with tabs[12]:
    render_feedback()

st.divider()
render_v21(tabs[9], planned, capacity)

st.caption(tr("PROJECT AURELIA WEB DEMO • Fictional exercise • 2027–2029 • Live AI may send sample scenario data to OpenRouter or Google Gemini • No institutional data • Human validation required"))
