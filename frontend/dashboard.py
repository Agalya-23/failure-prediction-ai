# frontend/dashboard.py

import html
import json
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


def _safe_get(url: str, timeout: int = 15):
    try:
        r = requests.get(url, timeout=timeout)
        if r.ok:
            return r.json(), None
        return None, r.text
    except Exception as exc:
        return None, str(exc)


def _risk_color(score: float) -> str:
    if score >= 65:
        return "#ef4444"
    if score >= 35:
        return "#f59e0b"
    return "#10b981"


def _build_export_markdown(
    proj: dict,
    rec_data: dict | None,
    mit_data: dict | None,
    ews_data: dict | None = None,
    what_if_data: dict | None = None,
) -> str:
    mkt = proj.get("market_analysis") or {}
    risk = proj.get("risk_assessment") or {}
    swot = proj.get("swot_analysis") or {}
    feas = proj.get("feasibility_assessment") or {}

    lines = [
        f"# Executive Assessment Report: {proj.get('project_name', 'Project')}",
        f"- **Type:** {proj.get('project_type')} | **Industry:** {proj.get('industry')} | **Model:** {proj.get('business_model')}",
        f"- **Budget:** ${float(proj.get('budget', 0)):,.2f} | **Target Market:** {proj.get('target_market')}",
        f"- **Description:** {proj.get('description')}",
        "",
        "## 1. Risk Analytics",
        f"- **Overall Risk Score:** {risk.get('overall_risk_score', 'N/A')}% ({risk.get('risk_level', 'N/A')})",
        f"- **Success Probability:** {risk.get('success_probability_indicator', 'N/A')}%",
        f"- **Market Risk:** {risk.get('market_risk', 'N/A')}% | **Financial Risk:** {risk.get('financial_risk', 'N/A')}%",
        f"- **Technical Risk:** {risk.get('technical_risk', 'N/A')}% | **Operational Risk:** {risk.get('operational_risk', 'N/A')}%",
        f"- **Feasibility Score:** {feas.get('feasibility_score', 'N/A')}% ({feas.get('feasibility_status', 'N/A')})",
        "",
        "## 2. Market Intelligence",
        f"- **TAM:** {mkt.get('tam', 'N/A')} | **SAM:** {mkt.get('sam', 'N/A')} | **SOM:** {mkt.get('som', 'N/A')} | **Growth:** {mkt.get('growth_rate', 'N/A')}",
        f"- **Summary:** {mkt.get('summary', 'N/A')}",
        "",
        "## 3. SWOT Highlights",
        f"- **Strengths:** {', '.join(swot.get('strengths', [])[:3]) or 'N/A'}",
        f"- **Weaknesses:** {', '.join(swot.get('weaknesses', [])[:3]) or 'N/A'}",
        f"- **Opportunities:** {', '.join(swot.get('opportunities', [])[:3]) or 'N/A'}",
        f"- **Threats:** {', '.join(swot.get('threats', [])[:3]) or 'N/A'}",
    ]

    if rec_data and isinstance(rec_data.get("result"), dict):
        res = rec_data["result"]
        lines.append("")
        lines.append("## 4. Strategic Recommendations")
        for key in ["project_improvements", "business_strategy", "financial_plan", "expansion_opportunities"]:
            items = res.get(key) or []
            if isinstance(items, list) and items:
                lines.append(f"### {key.replace('_', ' ').title()}")
                for it in items[:4]:
                    if isinstance(it, dict):
                        lines.append(f"- **{it.get('title', 'Action')}**: {it.get('description', it.get('summary', ''))}")
                    else:
                        lines.append(f"- {it}")

    if mit_data and isinstance(mit_data.get("result"), dict):
        mres = mit_data["result"]
        lines.append("")
        lines.append("## 5. Risk Mitigation Strategies")
        for s in (mres.get("strategies") or [])[:5]:
            if isinstance(s, dict):
                lines.append(f"- **{s.get('risk_category', 'Risk')}**: {s.get('strategy', s.get('mitigation_plan', ''))}")

    if ews_data:
        ml_p = ews_data.get("ml_prediction") or {}
        lines.append("")
        lines.append("## 6. Early Warning System & ML Prediction (Milestone 4)")
        lines.append(
            f"- **Classification:** {ews_data.get('classification', 'N/A')} "
            f"({ews_data.get('failure_probability', 'N/A')}% Failure Possibility)"
        )
        if ml_p.get("predicted_class"):
            lines.append(
                f"- **Random Forest ML Prediction:** {ml_p['predicted_class']} "
                f"({ml_p.get('confidence', 0):.1f}% confidence)"
            )
        for w in ews_data.get("warnings", [])[:4]:
            lines.append(f"- **{w.get('title')} ({w.get('severity')}):** {w.get('reason')}")

    if what_if_data:
        lines.append("")
        lines.append("## 7. What-If Simulation Impact (Milestone 4)")
        lines.append(
            f"- **Original Risk:** {what_if_data.get('baseline_score')}% ({what_if_data.get('baseline_level')}) "
            f"-> **Modified Risk:** {what_if_data.get('modified_score')}% ({what_if_data.get('modified_level')})"
        )

    return "\n".join(lines)


def show_executive_dashboard(api_base: str):
    _render_html("""
    <style>
        .dash-card {
            background: rgba(255, 255, 255, 0.04);
            border: 1px solid rgba(255, 255, 255, 0.12);
            border-radius: 12px;
            padding: 16px;
            margin-bottom: 14px;
        }
        .dash-kpi {
            background: rgba(255, 255, 255, 0.04);
            border: 1px solid rgba(255, 255, 255, 0.12);
            border-radius: 12px;
            padding: 14px 10px;
            text-align: center;
            margin-bottom: 12px;
        }
        .dash-kpi-label {
            font-size: 12px;
            color: rgba(255, 255, 255, 0.68);
            margin-bottom: 4px;
        }
        .dash-kpi-val {
            font-size: 30px;
            font-weight: 800;
            line-height: 1.15;
        }
        .dash-kpi-sub {
            font-size: 11px;
            margin-top: 4px;
            color: rgba(255, 255, 255, 0.65);
        }
        .dash-badge {
            display: inline-block;
            font-size: 11px;
            font-weight: 700;
            padding: 3px 9px;
            border-radius: 999px;
        }
        .badge-high { background: rgba(239, 68, 68, 0.18); color: #fca5a5; border: 1px solid rgba(239, 68, 68, 0.4); }
        .badge-med  { background: rgba(245, 158, 11, 0.18); color: #fcd34d; border: 1px solid rgba(245, 158, 11, 0.4); }
        .badge-blue { background: rgba(59, 130, 246, 0.18); color: #93c5fd; border: 1px solid rgba(59, 130, 246, 0.4); }
        .dash-next-box {
            background: rgba(37, 99, 235, 0.14);
            border: 1px solid rgba(59, 130, 246, 0.35);
            border-radius: 12px;
            padding: 16px;
            margin-top: 8px;
        }
        .step-pill {
            display: inline-block;
            width: 20px;
            height: 20px;
            line-height: 20px;
            text-align: center;
            border-radius: 50%;
            background: #2563eb;
            color: #ffffff;
            font-size: 11px;
            font-weight: 700;
            margin-right: 8px;
        }
    </style>
    """)

    st.subheader(":material/dashboard: Executive Risk Analytics Dashboard")
    st.caption("Unified Risk Analytics, Assessment Report & Strategic Insights across all Milestones")

    projects, err = _safe_get(f"{api_base}/api/projects", timeout=10)
    if err:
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
        "Select Project for Executive Dashboard",
        list(proj_map.keys()),
        key="exec_dash_proj_select",
    )
    proj = proj_map[sel_label]
    pid = proj["project_id"]

    # Fetch Milestone 3 & Milestone 4 data if available
    rec_list, _ = _safe_get(f"{api_base}/api/projects/{pid}/recommendations", timeout=10)
    mit_list, _ = _safe_get(f"{api_base}/api/projects/{pid}/mitigation", timeout=10)
    ews_data, _ = _safe_get(f"{api_base}/api/projects/{pid}/early-warning", timeout=10)
    what_if_data = st.session_state.get(f"what_if_result_{pid}")
    latest_rec = rec_list[0] if isinstance(rec_list, list) and rec_list else None
    latest_mit = mit_list[0] if isinstance(mit_list, list) and mit_list else None

    mkt = proj.get("market_analysis") or {}
    comps = proj.get("competitors") or []
    risk = proj.get("risk_assessment") or {}
    swot = proj.get("swot_analysis") or {}
    feas = proj.get("feasibility_assessment") or {}

    # Top status strip
    s_m1 = "✅" if mkt else "⏳"
    s_m2 = "✅" if (risk and swot and feas) else "⏳"
    s_m3 = "✅" if (latest_rec or latest_mit) else "⏳"
    st.markdown(
        f"**Industry:** {proj['industry']} &nbsp;|&nbsp; "
        f"**Model:** {proj['business_model']} &nbsp;|&nbsp; "
        f"**Budget:** ${float(proj['budget']):,.2f} &nbsp;|&nbsp; "
        f"**Market (M1):** {s_m1} &nbsp;|&nbsp; "
        f"**Risk/SWOT/Feas (M2):** {s_m2} &nbsp;|&nbsp; "
        f"**Recommendations (M3):** {s_m3}"
    )

    st.markdown("---")

    col_left, col_mid, col_right = st.columns([1.05, 1.45, 1.1], gap="medium")

    # ==========================================================
    # COLUMN 1: RISK ANALYTICS (2x2 KPI Grid + Breakdown Chart)
    # ==========================================================
    with col_left:
        st.markdown("#### :material/bar_chart: Risk Analytics")

        overall = round(float(risk.get("overall_risk_score", 0.0)), 1) if risk else None
        prob = round(float(risk.get("success_probability_indicator", 0.0)), 1) if risk else None
        mkt_risk = round(float(risk.get("market_risk", 0.0)), 1) if risk else None
        tech_risk = round(float(risk.get("technical_risk", 0.0)), 1) if risk else None
        fin_risk = round(float(risk.get("financial_risk", 0.0)), 1) if risk else None
        ops_risk = round(float(risk.get("operational_risk", 0.0)), 1) if risk else None
        comp_risk = round(float(risk.get("competition_regulatory_risk", 0.0)), 1) if risk else None
        feas_score = round(float(feas.get("feasibility_score", 0.0)), 1) if feas else None

        k1, k2 = st.columns(2)
        with k1:
            ov_txt = f"{overall:.0f}%" if overall is not None else "N/A"
            ov_col = _risk_color(overall) if overall is not None else "#94a3b8"
            ov_sub = f"{_esc(risk.get('risk_level', 'Pending'))} Risk" if risk else "Run Risk Engine"
            _render_html(f"""
            <div class="dash-kpi">
                <div class="dash-kpi-label">{svg_icon("shield_alert", ov_col, 14)} Overall Risk</div>
                <div class="dash-kpi-val" style="color:{ov_col};">{ov_txt}</div>
                <div class="dash-kpi-sub">{ov_sub}</div>
            </div>
            """)

            mk_txt = f"{mkt_risk:.0f}%" if mkt_risk is not None else "N/A"
            mk_col = _risk_color(mkt_risk) if mkt_risk is not None else "#94a3b8"
            _render_html(f"""
            <div class="dash-kpi">
                <div class="dash-kpi-label">{svg_icon("globe", mk_col, 14)} Market Risk</div>
                <div class="dash-kpi-val" style="color:{mk_col};">{mk_txt}</div>
                <div class="dash-kpi-sub">TAM: {_esc(mkt.get('tam', 'N/A'))}</div>
            </div>
            """)

        with k2:
            pr_txt = f"{prob:.0f}%" if prob is not None else "N/A"
            pr_col = "#10b981" if (prob is not None and prob >= 50) else ("#f59e0b" if prob is not None else "#94a3b8")
            _render_html(f"""
            <div class="dash-kpi">
                <div class="dash-kpi-label">{svg_icon("trending_up", pr_col, 14)} Success Prob.</div>
                <div class="dash-kpi-val" style="color:{pr_col};">{pr_txt}</div>
                <div class="dash-kpi-sub">Feasibility: {f'{feas_score:.0f}%' if feas_score is not None else 'N/A'}</div>
            </div>
            """)

            tc_txt = f"{tech_risk:.0f}%" if tech_risk is not None else "N/A"
            tc_col = _risk_color(tech_risk) if tech_risk is not None else "#94a3b8"
            _render_html(f"""
            <div class="dash-kpi">
                <div class="dash-kpi-label">{svg_icon("cpu", tc_col, 14)} Tech Risk</div>
                <div class="dash-kpi-val" style="color:{tc_col};">{tc_txt}</div>
                <div class="dash-kpi-sub">Financial: {f'{fin_risk:.0f}%' if fin_risk is not None else 'N/A'}</div>
            </div>
            """)

        st.markdown("##### Risk Breakdown (%)")
        if risk:
            df_risk = pd.DataFrame({
                "Category": ["Financial", "Market", "Technical", "Operational", "Comp/Reg"],
                "Risk %": [fin_risk, mkt_risk, tech_risk, ops_risk, comp_risk],
            }).set_index("Category")
            st.bar_chart(df_risk, height=210)
        else:
            st.info("Run Risk Assessment in 'Risk, SWOT & Feasibility' tab to view the chart.")

    # ==========================================================
    # COLUMN 2: ASSESSMENT REPORT (Export + 3 Priority Cards)
    # ==========================================================
    with col_mid:
        h_c1, h_c2 = st.columns([2.2, 1])
        with h_c1:
            st.markdown("#### :material/description: Assessment Report")
        with h_c2:
            export_md = _build_export_markdown(proj, latest_rec, latest_mit, ews_data, what_if_data)
            st.download_button(
                ":material/download: Export Report",
                data=export_md,
                file_name=f"{proj['project_name'].replace(' ', '_')}_report.md",
                mime="text/markdown",
                use_container_width=True,
            )

        # Card 1: Key Findings (High Priority)
        findings = []
        if comps:
            findings.append(f"Market competition: {len(comps)} direct/indirect competitors identified ({', '.join(c['competitor_name'] for c in comps[:3])}).")
        if mkt.get("growth_rate"):
            findings.append(f"Market growth outlook: {mkt['growth_rate']} in {proj['target_market']}.")
        for w in (swot.get("weaknesses") or [])[:2]:
            findings.append(w)
        if not findings:
            findings.append("Run Market Analysis and SWOT to populate key findings.")

        findings_html = "".join(f"<li style='margin-bottom:4px;'>{_esc(f)}</li>" for f in findings[:4])
        _render_html(f"""
        <div class="dash-card">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                <strong style="font-size:15px;">{svg_icon("search", "#f87171", 16)} Key Findings</strong>
                <span class="dash-badge badge-high">High Priority</span>
            </div>
            <ul style="font-size:13px;padding-left:18px;margin:0;color:rgba(255,255,255,0.86);">
                {findings_html}
            </ul>
        </div>
        """)

        # Card 2: Risk Assessment Summary (Medium Priority)
        if risk:
            risk_lines = [
                f"<strong>Market Risk ({mkt_risk:.0f}%):</strong> Competition & market validation exposure.",
                f"<strong>Financial Risk ({fin_risk:.0f}%):</strong> Budget adequacy against ${float(proj['budget']):,.0f} target.",
                f"<strong>Technical Risk ({tech_risk:.0f}%):</strong> Product readiness & execution complexity.",
                f"<strong>Operational Risk ({ops_risk:.0f}%):</strong> Team experience & resource availability.",
            ]
        else:
            risk_lines = ["Risk Assessment has not been run yet for this project."]
        risk_html = "".join(f"<div style='font-size:13px;margin-bottom:4px;color:rgba(255,255,255,0.86);'>{ln}</div>" for ln in risk_lines)
        _render_html(f"""
        <div class="dash-card">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                <strong style="font-size:15px;">{svg_icon("shield_alert", "#fbbf24", 16)} Risk Assessment</strong>
                <span class="dash-badge badge-med">Medium Priority</span>
            </div>
            {risk_html}
        </div>
        """)

        # Card 3: Recommendations (Action Required)
        rec_bullets = []
        if latest_rec and isinstance(latest_rec.get("result"), dict):
            r_dict = latest_rec["result"]
            for key in ["project_improvements", "business_strategy"]:
                for item in (r_dict.get(key) or [])[:2]:
                    if isinstance(item, dict):
                        rec_bullets.append(item.get("title") or item.get("description", ""))
                    elif isinstance(item, str):
                        rec_bullets.append(item)
        if not rec_bullets and latest_mit and isinstance(latest_mit.get("result"), dict):
            for s in (latest_mit["result"].get("strategies") or [])[:3]:
                if isinstance(s, dict):
                    rec_bullets.append(s.get("strategy") or s.get("risk_category", ""))
        if not rec_bullets:
            rec_bullets = [
                "Open 'Recommendations & Strategic Reasoning' tab to generate AI action plans.",
                "Validate core assumptions with early target customers.",
            ]

        rec_html = "".join(f"<li style='margin-bottom:4px;'>{_esc(b)}</li>" for b in rec_bullets[:4])
        _render_html(f"""
        <div class="dash-card">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                <strong style="font-size:15px;">{svg_icon("list_checks", "#f87171", 16)} Recommendations</strong>
                <span class="dash-badge badge-high">Action Required</span>
            </div>
            <ol style="font-size:13px;padding-left:18px;margin:0;color:rgba(255,255,255,0.86);">
                {rec_html}
            </ol>
        </div>
        """)

    # ==========================================================
    # COLUMN 3: STRATEGIC INSIGHTS + RECOMMENDED NEXT STEPS
    # ==========================================================
    with col_right:
        st.markdown("#### :material/tips_and_updates: Strategic Insights")

        # Card A: Funding / Financial Strategy (Critical Impact)
        fin_text = ""
        if latest_rec and isinstance(latest_rec.get("result"), dict):
            fin_list = latest_rec["result"].get("financial_plan") or []
            if fin_list and isinstance(fin_list[0], dict):
                fin_text = fin_list[0].get("description") or fin_list[0].get("title", "")
            elif fin_list and isinstance(fin_list[0], str):
                fin_text = fin_list[0]
        if not fin_text:
            fin_text = feas.get("resources") or f"Current budget is ${float(proj['budget']):,.2f}. Monitor monthly burn rate and reserve 20% contingency."

        _render_html(f"""
        <div class="dash-card">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                <strong style="font-size:15px;">{svg_icon("wallet", "#f87171", 16)} Funding Strategy</strong>
                <span class="dash-badge badge-high">Critical Impact</span>
            </div>
            <div style="font-size:13px;color:rgba(255,255,255,0.85);">
                {_esc(fin_text[:240])}{"..." if len(fin_text) > 240 else ""}
            </div>
        </div>
        """)

        # Card B: Technical / Competitive Advantage (Medium Impact)
        adv_text = feas.get("advantages") or ""
        if not adv_text and swot.get("strengths"):
            adv_text = " • ".join(swot["strengths"][:2])
        if not adv_text:
            adv_text = "Run SWOT & Feasibility Assessment to highlight core competitive advantages."

        _render_html(f"""
        <div class="dash-card">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                <strong style="font-size:15px;">{svg_icon("zap", "#fbbf24", 16)} Technical Advantage</strong>
                <span class="dash-badge badge-med">Medium Impact</span>
            </div>
            <div style="font-size:13px;color:rgba(255,255,255,0.85);">
                {_esc(adv_text[:240])}{"..." if len(adv_text) > 240 else ""}
            </div>
        </div>
        """)

        # Card C: Recommended Next Steps (Blue Box)
        next_steps = []
        if latest_rec and isinstance(latest_rec.get("result"), dict):
            exp_list = latest_rec["result"].get("expansion_opportunities") or []
            for item in exp_list[:3]:
                if isinstance(item, dict):
                    next_steps.append(item.get("title") or item.get("description", ""))
                elif isinstance(item, str):
                    next_steps.append(item)
        if not next_steps:
            next_steps = [
                "Review high-priority risks & adjust budget/readiness sliders",
                "Execute top mitigation strategies for identified weaknesses",
                "Use AI Agents chat tab for live research & financial math",
            ]

        steps_html = "".join(
            f"<div style='font-size:13px;margin-bottom:8px;display:flex;align-items:flex-start;'>"
            f"<span class='step-pill'>{idx}</span><span>{_esc(step[:120])}</span></div>"
            for idx, step in enumerate(next_steps[:3], 1)
        )
        _render_html(f"""
        <div class="dash-next-box">
            <div style="font-size:14px;font-weight:700;color:#93c5fd;margin-bottom:10px;">
                Recommended Next Steps
            </div>
            {steps_html}
        </div>
        """)

    # ==========================================================
    # BOTTOM ROW: SWOT & FEASIBILITY SUMMARY
    # ==========================================================
    st.markdown("---")
    st.markdown("#### :material/explore: SWOT & Feasibility Overview")
    b_swot, b_feas = st.columns(2, gap="medium")
    with b_swot:
        s_top = (swot.get("strengths") or ["Not generated yet"])[0]
        w_top = (swot.get("weaknesses") or ["Not generated yet"])[0]
        o_top = (swot.get("opportunities") or ["Not generated yet"])[0]
        t_top = (swot.get("threats") or ["Not generated yet"])[0]
        _render_html(f"""
        <div class="dash-card">
            <strong style="font-size:14px;">{svg_icon("bar_chart", "#93c5fd", 15)} SWOT Highlights</strong>
            <div style="font-size:12.5px;margin-top:6px;">{svg_icon("plus_circle", "#81c784", 14)} <strong>Strength:</strong> {_esc(s_top)}</div>
            <div style="font-size:12.5px;margin-top:4px;">{svg_icon("minus_circle", "#e57373", 14)} <strong>Weakness:</strong> {_esc(w_top)}</div>
            <div style="font-size:12.5px;margin-top:4px;">{svg_icon("trending_up", "#64b5f6", 14)} <strong>Opportunity:</strong> {_esc(o_top)}</div>
            <div style="font-size:12.5px;margin-top:4px;">{svg_icon("alert_triangle", "#ffb74d", 14)} <strong>Threat:</strong> {_esc(t_top)}</div>
        </div>
        """)
    with b_feas:
        f_sc = f"{float(feas.get('feasibility_score', 0)):.1f}%" if feas else "N/A"
        f_st = feas.get("feasibility_status", "Feasibility not generated yet")
        f_tm = feas.get("timeline", "Timeline not assessed yet")
        _render_html(f"""
        <div class="dash-card">
            <strong style="font-size:14px;">{svg_icon("shield_check", "#26a69a", 15)} Feasibility Summary ({_esc(f_sc)})</strong>
            <div style="font-size:12.5px;margin-top:6px;"><strong>Status:</strong> {_esc(f_st)}</div>
            <div style="font-size:12.5px;margin-top:4px;">{svg_icon("clock", "#93c5fd", 13)} <strong>Timeline:</strong> {_esc(str(f_tm)[:180])}{"..." if len(str(f_tm)) > 180 else ""}</div>
        </div>
        """)
