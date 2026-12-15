# frontend/app.py

import html
import importlib
import os
import sys
import requests
import pandas as pd
import streamlit as st

sys.path.insert(0, os.path.dirname(__file__))
import milestone3
importlib.reload(milestone3)
from milestone3 import show_milestone3_dashboard
import dashboard
importlib.reload(dashboard)
from dashboard import show_executive_dashboard
import early_warning
importlib.reload(early_warning)
from early_warning import show_early_warning_and_whatif
from icons import svg_icon

API = "http://localhost:8001"

st.set_page_config(
    page_title="Failure Prediction AI",
    layout="wide"
)


def _render_html(markup: str):
    """Strip indentation and blank lines so Streamlit never parses HTML as a Markdown code block."""
    cleaned = "\n".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


def _esc(val) -> str:
    return html.escape(str(val or "")).replace("\n", " ")


# ----------------------------------------------------
# CUSTOM CSS
# ----------------------------------------------------

_render_html("""
<style>
.metric-card {
    background: rgba(255, 255, 255, 0.04);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 12px;
    padding: 20px;
    margin-bottom: 16px;
}
.risk-score-display {
    font-size: 56px;
    font-weight: 800;
    line-height: 1.1;
    text-align: center;
    margin: 10px 0;
}
.risk-badge {
    font-size: 13px;
    font-weight: 700;
    text-align: center;
    letter-spacing: 1.5px;
    text-transform: uppercase;
    margin-bottom: 16px;
}
.swot-card {
    border-radius: 10px;
    padding: 16px;
    margin-bottom: 12px;
    min-height: 190px;
}
.swot-strengths {
    background: rgba(46, 125, 50, 0.12);
    border-left: 4px solid #4caf50;
}
.swot-weaknesses {
    background: rgba(211, 47, 47, 0.12);
    border-left: 4px solid #f44336;
}
.swot-opportunities {
    background: rgba(25, 118, 210, 0.12);
    border-left: 4px solid #2196f3;
}
.swot-threats {
    background: rgba(230, 81, 0, 0.12);
    border-left: 4px solid #ff9800;
}
.swot-title {
    font-size: 16px;
    font-weight: 700;
    margin-bottom: 10px;
}
.feasibility-box {
    background: rgba(255, 255, 255, 0.03);
    border-radius: 8px;
    padding: 14px;
    margin-bottom: 10px;
    border-left: 3px solid #26a69a;
}
</style>
""")


# ----------------------------------------------------
# MAIN TITLE AND TABS
# ----------------------------------------------------

st.title(":material/query_stats: Failure Prediction AI")

st.caption(
    "AI-Powered Startup Risk Scoring, Market Intelligence "
    "& Strategic Evaluation"
)

tab_input, tab_strategic, tab_m3, tab_agents, tab_ews, tab_dashboard, tab_history = st.tabs([
    ":material/edit_document: Project Input",
    ":material/shield: Risk, SWOT & Feasibility",
    ":material/lightbulb: Recommendations & Strategic Reasoning",
    ":material/smart_toy: AI Agents (Chat)",
    ":material/notification_important: Early Warning & What-If",
    ":material/dashboard: Dashboard",
    ":material/folder_open: Past Projects"
])


# ----------------------------------------------------
# MARKET ANALYSIS
# ----------------------------------------------------

def show_market_analysis(p: dict):

    m = p.get("market_analysis")

    if not m:
        st.info("No market analysis recorded yet.")
        return

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("TAM", m.get("tam", "N/A"))
    c2.metric("SAM", m.get("sam", "N/A"))
    c3.metric("SOM", m.get("som", "N/A"))
    c4.metric("Growth Rate", m.get("growth_rate", "N/A"))

    st.write(m.get("summary", ""))

    left, right = st.columns(2)

    with left:

        st.subheader(":material/trending_up: Market Trends")

        trends = m.get("trends", [])

        if trends:
            df = pd.DataFrame(trends).set_index("year")
            st.line_chart(df)

        st.markdown("**Opportunities**")

        for o in m.get("opportunities", []):
            st.write(f"- {o}")

        st.markdown("**Challenges**")

        for c in m.get("challenges", []):
            st.write(f"- {c}")

    with right:

        st.subheader(":material/groups: Competitor Landscape")

        comps = p.get("competitors", [])

        if comps:
            st.dataframe(
                pd.DataFrame(comps),
                hide_index=True,
                use_container_width=True
            )


# ----------------------------------------------------
# STRATEGIC DASHBOARD
# ----------------------------------------------------

def show_strategic_dashboard(p: dict, key_prefix: str = "main"):

    pid = p["project_id"]

    sub_t1, sub_t2, sub_t3 = st.tabs([
        ":material/speed: 1. Risk Score Engine",
        ":material/grid_view: 2. SWOT Analysis",
        ":material/fact_check: 3. Feasibility Assessment"
    ])

    # =================================================
    # TAB 1: RISK SCORE ENGINE
    # =================================================

    with sub_t1:

        st.subheader("Risk Score Engine")

        st.caption(
            "Mathematical rule-based prediction using "
            "5 weighted risk factors"
        )

        r = p.get("risk_assessment")

        col_view, col_tune = st.columns([1.2, 1])

        with col_view:

            if not r:

                st.warning(
                    "No risk score generated yet for this project."
                )

                if st.button(
                    "⚡ Calculate Risk Score",
                    key=f"btn_calc_risk_{key_prefix}_{pid}"
                ):

                    with st.spinner(
                        "Calculating risk score using risk engine..."
                    ):

                        res = requests.post(
                            f"{API}/api/projects/{pid}/risk-assessment",
                            timeout=30
                        )

                        if res.ok:
                            st.success("Risk Score calculated!")
                            st.rerun()
                        else:
                            st.error(res.text)

            else:

                score = round(float(r.get("overall_risk_score", 0.0)), 2)
                level = r.get("risk_level", "Medium")
                prob = round(100.0 - score, 2)

                if score < 35:
                    color = "#4caf50"
                elif score < 65:
                    color = "#ff9800"
                else:
                    color = "#f44336"

                _render_html(f"""
                <div class="metric-card">
                    <div style="text-align:center;color:rgba(255,255,255,0.7);font-size:13px;">OVERALL RISK SCORE</div>
                    <div class="risk-score-display" style="color:{color};">{score:.2f}</div>
                    <div class="risk-badge" style="color:{color};">{_esc(level)} RISK</div>
                    <hr style="border-color:rgba(255,255,255,0.1);margin:12px 0;">
                    <div style="display:flex;justify-content:space-between;font-size:14px;">
                        <span>Success Probability Indicator:</span>
                        <strong style="color:#4caf50;">{prob:.2f}%</strong>
                    </div>
                </div>
                """)

                st.progress(
                    max(0.0, min(1.0, float(prob) / 100))
                )

                st.markdown(
                    "##### 📊 Sub-Risk Factors Breakdown (Weights)"
                )

                sub_risks = [
                    ("Market Risk (25%)", r.get("market_risk", 0.0)),
                    ("Financial Risk (20%)", r.get("financial_risk", 0.0)),
                    ("Technical Risk (20%)", r.get("technical_risk", 0.0)),
                    ("Operational Risk (20%)", r.get("operational_risk", 0.0)),
                    (
                        "Competition & Regulatory (15%)",
                        r.get("competition_regulatory_risk", 0.0)
                    ),
                ]

                for name, val in sub_risks:

                    st.write(f"**{name}**: `{val}%`")

                    st.progress(
                        max(0.0, min(1.0, float(val) / 100))
                    )

        # ---------------------------------------------
        # RISK PARAMETER TUNER
        # ---------------------------------------------

        with col_tune:

            st.markdown(
                "##### 🎛️ Interactive Parameter Tuner (1-5 Scale)"
            )

            st.caption(
                "Adjust project parameters to recalculate "
                "risk scores in real time:"
            )

            input_data = r.get("input_data", {}) if r else {}

            with st.form(f"tune_risk_form_{key_prefix}_{pid}"):

                b_adeq = st.slider(
                    "Budget Adequacy",
                    1, 5,
                    int(input_data.get("budget_adequacy", 3)),
                    help="1 (Poor) to 5 (Sufficient)"
                )

                m_val = st.slider(
                    "Market Validation",
                    1, 5,
                    int(input_data.get("market_validation", 3)),
                    help="1 (None) to 5 (Strongly Validated)"
                )

                t_read = st.slider(
                    "Technical Readiness",
                    1, 5,
                    int(input_data.get("technical_readiness", 3)),
                    help="1 (Idea Only) to 5 (Production Ready)"
                )

                t_exp = st.slider(
                    "Team Experience",
                    1, 5,
                    int(input_data.get("team_experience", 3)),
                    help="1 (Novice) to 5 (Seasoned Experts)"
                )

                r_avail = st.slider(
                    "Resource Availability",
                    1, 5,
                    int(input_data.get("resource_availability", 3)),
                    help="1 (Scarce) to 5 (Abundant)"
                )

                c_int = st.slider(
                    "Competition Intensity",
                    1, 5,
                    int(input_data.get("competition_intensity", 3)),
                    help="1 (Low) to 5 (Fierce)"
                )

                reg_comp = st.slider(
                    "Regulatory Complexity",
                    1, 5,
                    int(input_data.get("regulatory_complexity", 2)),
                    help="1 (Simple) to 5 (Heavy)"
                )

                recalc_submit = st.form_submit_button(
                    "🔄 Recalculate Risk Engine"
                )

            if recalc_submit:

                custom_input = {
                    "budget_adequacy": b_adeq,
                    "market_validation": m_val,
                    "technical_readiness": t_read,
                    "team_experience": t_exp,
                    "resource_availability": r_avail,
                    "competition_intensity": c_int,
                    "regulatory_complexity": reg_comp
                }

                res = requests.post(
                    f"{API}/api/projects/{pid}/risk-assessment",
                    json=custom_input,
                    timeout=30
                )

                if res.ok:
                    st.success(
                        "Risk Score recalculated with new ratings!"
                    )
                    st.rerun()
                else:
                    st.error(res.text)

    # =================================================
    # TAB 2: SWOT ANALYSIS
    # =================================================

    with sub_t2:

        st.subheader("SWOT Analysis")

        st.caption(
            "AI strategic evaluation based on project idea "
            "and competitive landscape"
        )

        swot = p.get("swot_analysis")

        if not swot:

            st.warning(
                "No SWOT analysis generated yet for this project."
            )

            if st.button(
                "▦ Generate SWOT with AI",
                key=f"btn_gen_swot_{key_prefix}_{pid}"
            ):

                with st.spinner("Generating SWOT analysis with AI..."):

                    res = requests.post(
                        f"{API}/api/projects/{pid}/swot",
                        timeout=120
                    )

                    if res.ok:
                        st.success("SWOT Analysis generated!")
                        st.rerun()
                    else:
                        st.error(res.text)

        else:

            if swot.get("summary"):
                st.info(
                    f"**Executive Summary:** {swot['summary']}"
                )

            strengths = swot.get("strengths", [])
            weaknesses = swot.get("weaknesses", [])
            opportunities = swot.get("opportunities", [])
            threats = swot.get("threats", [])

            s_col, w_col = st.columns(2)

            with s_col:
                items_html = "".join([
                    f"<li style='margin-bottom:4px;'>{_esc(s)}</li>"
                    for s in strengths
                ])
                _render_html(f"""
                <div class="swot-card swot-strengths">
                    <div class="swot-title" style="color:#81c784;">{svg_icon("plus_circle", "#81c784", 18)} Strengths</div>
                    <ul style="font-size:13px;padding-left:18px;margin:0;color:rgba(255,255,255,0.9);">{items_html}</ul>
                </div>
                """)

            with w_col:
                items_html = "".join([
                    f"<li style='margin-bottom:4px;'>{_esc(w)}</li>"
                    for w in weaknesses
                ])
                _render_html(f"""
                <div class="swot-card swot-weaknesses">
                    <div class="swot-title" style="color:#e57373;">{svg_icon("minus_circle", "#e57373", 18)} Weaknesses</div>
                    <ul style="font-size:13px;padding-left:18px;margin:0;color:rgba(255,255,255,0.9);">{items_html}</ul>
                </div>
                """)

            o_col, t_col = st.columns(2)

            with o_col:
                items_html = "".join([
                    f"<li style='margin-bottom:4px;'>{_esc(o)}</li>"
                    for o in opportunities
                ])
                _render_html(f"""
                <div class="swot-card swot-opportunities">
                    <div class="swot-title" style="color:#64b5f6;">{svg_icon("trending_up", "#64b5f6", 18)} Opportunities</div>
                    <ul style="font-size:13px;padding-left:18px;margin:0;color:rgba(255,255,255,0.9);">{items_html}</ul>
                </div>
                """)

            with t_col:
                items_html = "".join([
                    f"<li style='margin-bottom:4px;'>{_esc(t)}</li>"
                    for t in threats
                ])
                _render_html(f"""
                <div class="swot-card swot-threats">
                    <div class="swot-title" style="color:#ffb74d;">{svg_icon("alert_triangle", "#ffb74d", 18)} Threats</div>
                    <ul style="font-size:13px;padding-left:18px;margin:0;color:rgba(255,255,255,0.9);">{items_html}</ul>
                </div>
                """)

    # =================================================
    # TAB 3: FEASIBILITY ASSESSMENT
    # =================================================

    with sub_t3:

        st.subheader("Feasibility Assessment")

        st.caption(
            "Resources, Timeline, Advantages, and Proof of Concept"
        )

        feas = p.get("feasibility_assessment")

        if not feas:

            st.warning(
                "No feasibility assessment generated yet for this project."
            )

            if st.button(
                "📋 Run Feasibility Assessment",
                key=f"btn_gen_feas_{key_prefix}_{pid}"
            ):

                with st.spinner(
                    "Assessing project feasibility with AI..."
                ):

                    res = requests.post(
                        f"{API}/api/projects/{pid}/feasibility",
                        timeout=120
                    )

                    if res.ok:
                        st.success(
                            "Feasibility Assessment completed!"
                        )
                        st.rerun()
                    else:
                        st.error(res.text)

        else:

            f_score = feas.get("feasibility_score", 0.0)
            f_status = feas.get("feasibility_status", "Reviewed")

            _render_html(f"""
            <div class="metric-card" style="text-align:center;">
                <div style="font-size:13px;color:rgba(255,255,255,0.7);">FEASIBILITY SCORE</div>
                <div style="font-size:50px;font-weight:800;color:#26a69a;margin:6px 0;">{f_score}%</div>
                <div style="font-size:14px;font-style:italic;color:rgba(255,255,255,0.85);">{_esc(f_status)}</div>
            </div>
            """)

            st.markdown("##### :material/checklist: Detailed Feasibility Breakdown")

            _render_html(f"""
            <div class="feasibility-box">
                <strong>{svg_icon("wrench", "#26a69a", 15)} Resources & Requirements:</strong>
                <p style="margin:4px 0 0 0;font-size:13.5px;color:rgba(255,255,255,0.85);">{_esc(feas.get('resources', ''))}</p>
            </div>
            <div class="feasibility-box">
                <strong>{svg_icon("clock", "#26a69a", 15)} Realistic Timeline:</strong>
                <p style="margin:4px 0 0 0;font-size:13.5px;color:rgba(255,255,255,0.85);">{_esc(feas.get('timeline', ''))}</p>
            </div>
            <div class="feasibility-box">
                <strong>{svg_icon("zap", "#26a69a", 15)} Core Advantages:</strong>
                <p style="margin:4px 0 0 0;font-size:13.5px;color:rgba(255,255,255,0.85);">{_esc(feas.get('advantages', ''))}</p>
            </div>
            <div class="feasibility-box">
                <strong>{svg_icon("shield_check", "#26a69a", 15)} Proofs & Market Validation:</strong>
                <p style="margin:4px 0 0 0;font-size:13.5px;color:rgba(255,255,255,0.85);">{_esc(feas.get('proofs', ''))}</p>
            </div>
            """)


# =====================================================
# TAB 1: PROJECT INPUT FORM
# =====================================================

with tab_input:

    with st.form("project_form"):

        name = st.text_input(
            "Startup / Project Name",
            placeholder="e.g. FoodFlow Delivery"
        )

        c1, c2 = st.columns(2)

        ptype = c1.selectbox(
            "Project Type",
            [
                "startup",
                "college_project",
                "hackathon",
                "business_plan"
            ]
        )

        industry = c2.selectbox(
            "Industry",
            [
                "Technology",
                "Healthcare",
                "Education",
                "Finance",
                "E-commerce",
                "Food & Beverage",
                "Logistics",
                "Other"
            ]
        )

        model = c1.selectbox(
            "Business Model",
            [
                "SaaS",
                "Marketplace",
                "B2C",
                "B2B",
                "Direct-to-Consumer",
                "Non-profit",
                "Other"
            ]
        )

        budget = c2.number_input(
            "Budget (USD)",
            min_value=1.0,
            value=100000.0,
            step=1000.0
        )

        market = st.text_input(
            "Target Market",
            placeholder="e.g. Metro cities in India"
        )

        desc = st.text_area(
            "Project Description",
            placeholder=(
                "Describe your product idea, target users, "
                "and unique selling proposition (min 20 characters)"
            )
        )

        submitted = st.form_submit_button(
            "🚀 Submit & Analyze Project"
        )

    if submitted:

        payload = dict(
            project_name=name,
            project_type=ptype,
            industry=industry,
            business_model=model,
            budget=budget,
            target_market=market,
            description=desc
        )

        try:

            r = requests.post(
                f"{API}/api/projects",
                json=payload,
                timeout=30
            )

            if r.status_code != 201:

                err_msg = r.text

                try:
                    err_msg = r.json().get("detail", r.text)
                except Exception:
                    pass

                st.error(
                    f"Failed to create project: {err_msg}"
                )

            else:

                p_data = r.json()
                pid = p_data["project_id"]
                st.session_state["selected_project_id"] = pid

                st.success(
                    f"Project #{pid} ('{name}') saved successfully!"
                )

                # STEP 1: MARKET ANALYSIS

                with st.spinner(
                    "1/6: Analysing market trends & competitors with AI..."
                ):

                    m_resp = requests.post(
                        f"{API}/api/projects/{pid}/analyze",
                        timeout=120
                    )

                # STEP 2: RISK ASSESSMENT

                with st.spinner(
                    "2/6: Computing Risk Score Engine..."
                ):

                    r_resp = requests.post(
                        f"{API}/api/projects/{pid}/risk-assessment",
                        timeout=30
                    )

                # STEP 3: SWOT ANALYSIS

                with st.spinner(
                    "3/6: Generating AI SWOT Analysis..."
                ):

                    s_resp = requests.post(
                        f"{API}/api/projects/{pid}/swot",
                        timeout=120
                    )

                # STEP 4: FEASIBILITY

                with st.spinner(
                    "4/6: Performing Feasibility Assessment..."
                ):

                    f_resp = requests.post(
                        f"{API}/api/projects/{pid}/feasibility",
                        timeout=120
                    )

                # STEP 5: RECOMMENDATIONS

                m3_errors = []

                with st.spinner(
                    "5/6: Generating AI Strategic Recommendations..."
                ):

                    try:

                        rec_resp = requests.post(
                            f"{API}/api/projects/{pid}/recommendations",
                            timeout=120
                        )

                        if not rec_resp.ok:
                            m3_errors.append(
                                f"Strategic Recommendations: {rec_resp.text}"
                            )

                    except requests.exceptions.RequestException as exc:

                        m3_errors.append(
                            f"Strategic Recommendations: {exc}"
                        )

                # STEP 6: RISK MITIGATION

                with st.spinner(
                    "6/6: Generating Risk Mitigation Strategies..."
                ):

                    try:

                        mit_resp = requests.post(
                            f"{API}/api/projects/{pid}/mitigation",
                            timeout=120
                        )

                        if not mit_resp.ok:
                            m3_errors.append(
                                f"Risk Mitigation: {mit_resp.text}"
                            )

                    except requests.exceptions.RequestException as exc:

                        m3_errors.append(
                            f"Risk Mitigation: {exc}"
                        )

                # FETCH UPDATED PROJECT

                full_resp = requests.get(
                    f"{API}/api/projects/{pid}",
                    timeout=10
                )

                if full_resp.ok:
                    p_data = full_resp.json()

                st.success(
                    "🎉 Project Analysis Completed! Review results below:"
                )

                if m3_errors:

                    for err_msg in m3_errors:
                        st.error(
                            f"Auto-generation issue — {err_msg}"
                        )

                else:

                    st.info(
                        "💡 Strategic Recommendations & Risk Mitigation "
                        "have also been generated and saved. View them in "
                        "the Recommendations & Strategic Reasoning tab!"
                    )

                # MARKET ANALYSIS

                st.markdown("---")

                st.subheader(
                    "📈 Market Intelligence & Competitor Landscape"
                )

                show_market_analysis(p_data)

                # RISK, SWOT AND FEASIBILITY

                st.markdown("---")

                st.subheader(
                    "🎯 Risk Assessment, SWOT & Feasibility Evaluation"
                )

                show_strategic_dashboard(p_data, key_prefix="input")

        except requests.exceptions.ConnectionError:

            st.error(
                "Cannot connect to backend API at "
                "http://127.0.0.1:8001. "
                "Please ensure the backend server is running."
            )

        except Exception as e:

            st.error(f"Error: {e}")


# =====================================================
# TAB 2: STRATEGIC EVALUATION
# =====================================================

with tab_strategic:

    try:

        r = requests.get(
            f"{API}/api/projects",
            timeout=10
        )

        if r.status_code == 200:

            all_projects = r.json()

            if not all_projects:

                st.info(
                    "No projects recorded yet. "
                    "Submit a project in Project Input first."
                )

            else:

                project_names = {
                    f"#{p['project_id']} - {p['project_name']} "
                    f"({p['project_type']})": p
                    for p in all_projects
                }
                labels = list(project_names.keys())
                synced_pid = st.session_state.get("selected_project_id")
                if synced_pid is not None:
                    for lbl in labels:
                        if project_names[lbl]["project_id"] == synced_pid:
                            st.session_state["strat_project_selector"] = lbl
                            break
                elif st.session_state.get("strat_project_selector") not in project_names:
                    st.session_state["strat_project_selector"] = labels[0]

                def _on_strat_project_change():
                    chosen = st.session_state.get("strat_project_selector")
                    if chosen in project_names:
                        new_pid = project_names[chosen]["project_id"]
                        st.session_state["selected_project_id"] = new_pid
                        st.session_state["m3_project_selector"] = chosen

                selected_label = st.selectbox(
                    "Select Project to View Strategic Evaluation",
                    labels,
                    key="strat_project_selector",
                    on_change=_on_strat_project_change,
                )

                selected_proj = project_names[selected_label]
                st.session_state["selected_project_id"] = selected_proj["project_id"]

                st.markdown(
                    f"**Industry:** {selected_proj['industry']} | "
                    f"**Model:** {selected_proj['business_model']} | "
                    f"**Budget:** ${selected_proj['budget']:,.2f} | "
                    f"**Target:** {selected_proj['target_market']}"
                )

                st.markdown(
                    f"*{selected_proj['description']}*"
                )

                st.markdown("---")

                t_mkt, t_strat = st.tabs([
                    "📈 Market & Competitors",
                    "🎯 Risk, SWOT & Feasibility"
                ])

                with t_mkt:
                    show_market_analysis(selected_proj)

                with t_strat:
                    show_strategic_dashboard(selected_proj, key_prefix="strat")

        else:

            st.error("Failed to fetch projects.")

    except requests.exceptions.RequestException:

        st.warning(
            f"Could not connect to backend at {API}. "
            "Ensure FastAPI is running."
        )

    except Exception as exc:

        st.error(f"Error displaying strategic evaluation: {exc}")


# =====================================================
# TAB 3: MILESTONE 3
# =====================================================

with tab_m3:

    show_milestone3_dashboard(API)


# =====================================================
# TAB 4: LANGCHAIN AI AGENTS (RESEARCH, MATH & CODE)
# =====================================================

with tab_agents:
    st.subheader(":material/smart_toy: LangChain AI Agents Chatbot")
    st.caption(
        "Select a submitted project, choose one of the 3 specialized LangChain agents "
        "(Research, Math, or Code), and chat interactively with full Market & Risk context."
    )

    try:
        r_proj = requests.get(f"{API}/api/projects", timeout=10)
        if r_proj.status_code != 200:
            st.error("Failed to fetch projects from backend.")
        else:
            agent_projects = r_proj.json()
            if not agent_projects:
                st.info("No projects recorded yet. Submit a project in 'Project Input' first.")
            else:
                sel_col1, sel_col2, sel_col3 = st.columns([1.4, 1.3, 0.5])

                proj_map = {
                    f"#{p['project_id']} - {p['project_name']} ({p['project_type']})": p
                    for p in agent_projects
                }
                with sel_col1:
                    sel_label = st.selectbox(
                        "1. Select Project",
                        list(proj_map.keys()),
                        key="agent_proj_select",
                    )
                sel_proj = proj_map[sel_label]
                apid = sel_proj["project_id"]

                agent_options = {
                    "🌐 Research Agent (Live Web Search)": "research",
                    "🧮 Math Agent (Financial & Risk Calculator)": "math",
                    "💻 Code Agent (Code Review & Architecture)": "code",
                }
                with sel_col2:
                    sel_agent_label = st.selectbox(
                        "2. Select LangChain Agent",
                        list(agent_options.keys()),
                        key="agent_type_select",
                    )
                selected_agent_type = agent_options[sel_agent_label]

                chat_key = f"agent_chat_history_{apid}"
                if chat_key not in st.session_state:
                    st.session_state[chat_key] = []

                with sel_col3:
                    st.write("")
                    st.write("")
                    if st.button(":material/delete_outline: Clear", key=f"clear_chat_{apid}", use_container_width=True):
                        st.session_state[chat_key] = []
                        st.rerun()

                has_mkt = "✅ Loaded" if sel_proj.get("market_analysis") else "⚠️ Not run yet"
                has_risk = (
                    f"✅ {sel_proj['risk_assessment']['overall_risk_score']}% ({sel_proj['risk_assessment']['risk_level']})"
                    if sel_proj.get("risk_assessment")
                    else "⚠️ Not run yet"
                )
                st.caption(
                    f"**Industry:** {sel_proj['industry']} | **Budget:** ${float(sel_proj['budget']):,.2f} | "
                    f"**Market Context:** {has_mkt} | **Risk Context:** {has_risk}"
                )

                st.markdown("---")

                # Display chat messages
                chat_history = st.session_state[chat_key]
                if not chat_history:
                    st.info(
                        f"Start chatting with **{sel_agent_label}** about **{sel_proj['project_name']}**! "
                        "Ask for live market research, runway/ROI math, or paste code for review."
                    )
                else:
                    for msg in chat_history:
                        role = msg["role"]
                        avatar = "🧑" if role == "user" else "🤖"
                        with st.chat_message(role, avatar=avatar):
                            if role == "assistant" and msg.get("agent_label"):
                                tools_txt = ", ".join(msg.get("tools_used") or [])
                                badge = f"**{msg['agent_label']}**" + (f" • Tool: `{tools_txt}`" if tools_txt else "")
                                st.caption(badge)
                            st.markdown(msg["content"])

                # Chat input text field + Send button
                with st.form(f"agent_chat_form_{apid}", clear_on_submit=True):
                    user_msg = st.text_area(
                        "Your message (ask a question, enter calculations, or paste code)",
                        height=95,
                        placeholder="Type your message to the selected agent...",
                    )
                    send_btn = st.form_submit_button(":material/send: Send Message", use_container_width=True)

                if send_btn:
                    if not user_msg.strip():
                        st.warning("Please enter a message before sending.")
                    else:
                        clean_msg = user_msg.strip()
                        st.session_state[chat_key].append({"role": "user", "content": clean_msg})

                        with st.spinner(f"{sel_agent_label} is thinking..."):
                            resp = requests.post(
                                f"{API}/api/projects/{apid}/agent-chat",
                                json={
                                    "agent_type": selected_agent_type,
                                    "message": clean_msg,
                                    "history": [
                                        {"role": m["role"], "content": m["content"]}
                                        for m in st.session_state[chat_key][:-1]
                                    ],
                                },
                                timeout=120,
                            )
                        if resp.ok:
                            data = resp.json()
                            st.session_state[chat_key].append({
                                "role": "assistant",
                                "content": data.get("reply", ""),
                                "agent_label": sel_agent_label,
                                "tools_used": data.get("tools_used", []),
                            })
                            st.rerun()
                        else:
                            st.error(f"Agent chat failed: {resp.text}")
    except requests.exceptions.RequestException:
        st.warning(f"Could not connect to backend at {API}. Ensure FastAPI is running on port 8001.")
    except Exception as exc:
        st.error(f"Error in AI Agents chat tab: {exc}")


# =====================================================
# TAB 5: EARLY WARNING & WHAT-IF SIMULATOR
# =====================================================

with tab_ews:
    show_early_warning_and_whatif(API)


# =====================================================
# TAB 6: EXECUTIVE DASHBOARD (MILESTONE 4)
# =====================================================

with tab_dashboard:
    show_executive_dashboard(API)


# =====================================================
# TAB 6: PAST PROJECTS
# =====================================================

with tab_history:

    try:

        r = requests.get(
            f"{API}/api/projects",
            timeout=10
        )

        if r.status_code == 200:

            projects = r.json()

            if not projects:

                st.info("No projects recorded yet.")

            else:

                for p in projects:

                    with st.expander(
                        f"#{p['project_id']} - {p['project_name']} "
                        f"({p['project_type']}) - {p['industry']}"
                    ):

                        st.markdown(
                            f"**Budget:** ${p['budget']:,.2f} | "
                            f"**Target:** {p['target_market']} | "
                            f"**Created:** {p['created_at']}"
                        )

                        st.markdown(
                            f"**Description:** {p['description']}"
                        )

                        t1, t2 = st.tabs([
                            "📈 Market Intelligence & Competitors",
                            "🎯 Risk, SWOT & Feasibility"
                        ])

                        with t1:
                            show_market_analysis(p)

                        with t2:
                            show_strategic_dashboard(p, key_prefix="hist")

    except requests.exceptions.RequestException:

        st.warning(
            f"Could not connect to backend at {API}."
        )

    except Exception as exc:

        st.error(f"Error displaying past projects: {exc}")