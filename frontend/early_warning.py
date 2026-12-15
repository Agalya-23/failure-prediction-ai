# frontend/early_warning.py

import html
import pandas as pd
import requests
import streamlit as st
from icons import svg_icon


def _esc(val) -> str:
    if val is None:
        return ""
    return html.escape(str(val))


def _render_html(markup: str):
    cleaned = "\n".join(line.lstrip() for line in markup.splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


TIER_COLORS = {
    "Critical": ("#ef4444", "rgba(239, 68, 68, 0.16)"),
    "High": ("#f97316", "rgba(249, 115, 22, 0.16)"),
    "Moderate": ("#f59e0b", "rgba(245, 158, 11, 0.16)"),
    "Low Risk": ("#3b82f6", "rgba(59, 130, 246, 0.16)"),
    "Safe": ("#10b981", "rgba(16, 185, 129, 0.16)"),
}


def show_early_warning_and_whatif(api_base: str):
    st.subheader(":material/notification_important: Failure Prediction / Early Warning & What-If Simulator")
    st.caption(
        "Classify project failure risk (Critical, High, Moderate, Low Risk, Safe), "
        "inspect why, and simulate future condition improvements."
    )

    try:
        r_proj = requests.get(f"{api_base}/api/projects", timeout=10)
        if not r_proj.ok:
            st.error("Failed to fetch projects from backend.")
            return
        projects = r_proj.json()
    except Exception:
        st.warning(f"Could not connect to backend at {api_base}. Ensure FastAPI is running.")
        return

    if not projects:
        st.info("No projects found. Submit a project in 'Project Input' first.")
        return

    proj_map = {
        f"#{p['project_id']} - {p['project_name']} ({p['project_type']})": p
        for p in projects
    }
    sel_label = st.selectbox(
        "Select Project",
        list(proj_map.keys()),
        key="ews_proj_select",
    )
    proj = proj_map[sel_label]
    pid = proj["project_id"]

    # Fetch Early Warning Assessment
    ews_resp = requests.get(f"{api_base}/api/projects/{pid}/early-warning", timeout=15)
    if not ews_resp.ok:
        st.error(f"Could not load Early Warning data: {ews_resp.text}")
        return
    ews = ews_resp.json()

    col_ews, col_whatif = st.columns([1, 1.15], gap="large")

    # ==========================================================
    # LEFT: EARLY WARNING SYSTEM (Classification + 4 Points)
    # ==========================================================
    with col_ews:
        st.markdown("#### :material/gpp_maybe: Early Warning System")
        tier = ews.get("classification", "Moderate")
        f_prob = float(ews.get("failure_probability", 50.0))
        fg, bg = TIER_COLORS.get(tier, ("#f59e0b", "rgba(245, 158, 11, 0.16)"))

        _render_html(f"""
        <div style="background:{bg};border:1px solid {fg};border-radius:12px;padding:18px;text-align:center;margin-bottom:14px;">
            <div style="font-size:12px;letter-spacing:1.2px;text-transform:uppercase;color:rgba(255,255,255,0.75);">
                Failure Possibility Classification
            </div>
            <div style="font-size:42px;font-weight:800;color:{fg};margin:6px 0;">
                {f_prob:.1f}%
            </div>
            <span style="display:inline-block;background:{fg};color:#fff;font-weight:700;font-size:13px;padding:4px 14px;border-radius:999px;">
                { _esc(tier.upper()) }
            </span>
        </div>
        """)

        st.markdown(ews.get("summary", ""))

        ml_pred = ews.get("ml_prediction") or {}
        if ml_pred.get("predicted_class"):
            st.markdown(
                f":material/psychology: **Random Forest ML Model:** Predicted **`{ml_pred['predicted_class']}`** "
                f"({ml_pred.get('confidence', 0):.1f}% confidence)"
            )
            probs = ml_pred.get("probabilities") or {}
            if probs:
                df_ml = pd.DataFrame({
                    "Risk Class": list(probs.keys()),
                    "Probability %": list(probs.values()),
                }).set_index("Risk Class")
                st.bar_chart(df_ml, height=150)

        st.markdown("##### :material/warning: Why It's Classified Here (4 Key Warning Points)")

        for idx, w in enumerate(ews.get("warnings", [])[:4], 1):
            sev = w.get("severity", "Moderate")
            s_fg, _ = TIER_COLORS.get(sev, ("#f59e0b", ""))
            _render_html(f"""
            <div style="background:rgba(255,255,255,0.03);border-left:3px solid {s_fg};border-radius:8px;padding:10px 12px;margin-bottom:8px;">
                <div style="display:flex;justify-content:space-between;align-items:center;">
                    <strong style="font-size:13.5px;">{svg_icon("alert_triangle", s_fg, 14)} {idx}. {_esc(w.get('title'))}</strong>
                    <span style="font-size:11px;font-weight:700;color:{s_fg};">{_esc(sev)}</span>
                </div>
                <div style="font-size:12.5px;color:rgba(255,255,255,0.82);margin-top:4px;">
                    {_esc(w.get('reason'))}
                </div>
            </div>
            """)

    # ==========================================================
    # RIGHT: WHAT-IF CONDITION SIMULATOR
    # ==========================================================
    with col_whatif:
        st.markdown("#### :material/tune: What-If Condition Simulator")
        st.caption("Modify project conditions to simulate future impact on the risk score.")

        risk = proj.get("risk_assessment") or {}
        base_inputs = risk.get("input_data") or {}

        with st.form(f"what_if_form_{pid}"):
            c1, c2 = st.columns(2)
            with c1:
                w_budget = st.slider(
                    "Budget Adequacy (1–5)", 1, 5,
                    int(base_inputs.get("budget_adequacy", 2)),
                    help="Higher = stronger financial runway",
                )
                w_team = st.slider(
                    "Team Experience (1–5)", 1, 5,
                    int(base_inputs.get("team_experience", 2)),
                    help="Higher = stronger execution team",
                )
            with c2:
                w_market = st.slider(
                    "Market Validation (1–5)", 1, 5,
                    int(base_inputs.get("market_validation", 2)),
                    help="Higher = stronger customer proof",
                )
                w_comp = st.slider(
                    "Competition Intensity (1–5)", 1, 5,
                    int(base_inputs.get("competition_intensity", 4)),
                    help="Lower = less crowded market",
                )

            sim_btn = st.form_submit_button(":material/auto_graph: Simulate What-If Impact", use_container_width=True)

        if sim_btn:
            sim_payload = {
                "budget_adequacy": w_budget,
                "team_experience": w_team,
                "market_validation": w_market,
                "competition_intensity": w_comp,
            }
            sim_resp = requests.post(f"{api_base}/api/projects/{pid}/what-if", json=sim_payload, timeout=15)
            if sim_resp.ok:
                st.session_state[f"what_if_result_{pid}"] = sim_resp.json()
            else:
                st.error(f"Simulation failed: {sim_resp.text}")

        sim_res = st.session_state.get(f"what_if_result_{pid}")
        if sim_res:
            b_score = sim_res["baseline_score"]
            m_score = sim_res["modified_score"]
            delta = sim_res["score_delta"]
            b_lvl = sim_res["baseline_level"]
            m_lvl = sim_res["modified_level"]

            m1, m2, m3 = st.columns(3)
            m1.metric("Current Project Risk", f"{b_score:.1f}%", b_lvl)
            m2.metric("Modified Risk Score", f"{m_score:.1f}%", f"{delta:+.1f} pts", delta_color="inverse")
            m3.metric("Success Prob. After", f"{sim_res['success_probability_after']:.1f}%", f"{-delta:+.1f}%", delta_color="normal")

            sim_status = sim_res.get("status", "")
            sim_msg = sim_res.get("message", "")
            sim_ml = sim_res.get("ml_prediction") or {}
            if sim_msg:
                st.info(
                    f"**Status: {sim_status}** — {sim_msg}. "
                    + (
                        f"🤖 **Simulated ML Prediction:** `{sim_ml.get('warning_level', sim_ml.get('predicted_class'))}` "
                        f"({sim_ml.get('confidence', 0):.1f}% confidence)"
                        if sim_ml.get("predicted_class")
                        else ""
                    )
                )

            st.markdown("##### :material/trending_down: Step-by-Step Impact of Changes")
            steps = sim_res.get("step_by_step_impact", [])
            for stp in steps:
                d_txt = f" ({stp['delta']:+.1f})" if stp["delta"] != 0 else ""
                st.write(f"• **{stp['step']}** $\\rightarrow$ **{stp['score']:.1f}** (`{stp['level']}`){d_txt}")

            if len(steps) > 1:
                df_steps = pd.DataFrame(steps)[["step", "score"]].set_index("step")
                st.bar_chart(df_steps, height=190)
        else:
            st.info("Adjust the sliders above and click **Simulate What-If Impact** to see how your risk score changes.")
