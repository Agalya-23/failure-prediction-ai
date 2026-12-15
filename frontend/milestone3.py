# frontend/milestone3.py

import html
import requests
import streamlit as st
from icons import svg_icon

RISK_FILTER_CATEGORIES = [
    "All Risks",
    "Financial",
    "Market",
    "Technical",
    "Operational",
    "Competition",
    "Regulatory",
]

PRIORITY_BADGE_STYLES = {
    "critical": ("#fde8e8", "#c81e1e", "#f8b4b4"),
    "high": ("#fef3c7", "#b45309", "#fcd34d"),
    "medium": ("#d1fae5", "#047857", "#6ee7b7"),
    "low": ("#dbeafe", "#1d4ed8", "#93c5fd"),
}


def _esc(val) -> str:
    return html.escape(str(val or "")).replace("\n", " ")


def _render_html(markup: str):
    """Strip indentation and blank lines so Streamlit never parses HTML as a Markdown code block."""
    cleaned = "\n".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


def _extract_api_error(resp: requests.Response) -> str:
    try:
        data = resp.json()
        if isinstance(data, dict) and "detail" in data:
            return str(data["detail"])
    except Exception:
        pass
    return resp.text or f"HTTP {resp.status_code}"


def _inject_m3_css():
    _render_html("""
    <style>
    .m3-col-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 12px 16px;
        border-radius: 12px;
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(255, 255, 255, 0.1);
        margin-bottom: 12px;
    }
    .m3-col-title {
        font-size: 18px;
        font-weight: 700;
    }
    .m3-gemini-badge {
        background: linear-gradient(135deg, #6366f1, #8b5cf6);
        color: #ffffff;
        font-size: 11px;
        font-weight: 700;
        padding: 4px 11px;
        border-radius: 999px;
    }
    .m3-card {
        background: rgba(255, 255, 255, 0.035);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 12px;
        padding: 16px 18px;
        margin-bottom: 12px;
    }
    .m3-card-top {
        display: flex;
        justify-content: space-between;
        align-items: flex-start;
        gap: 10px;
        margin-bottom: 8px;
    }
    .m3-card-title {
        font-size: 15.5px;
        font-weight: 700;
        line-height: 1.35;
    }
    .m3-badge {
        display: inline-block;
        font-size: 11px;
        font-weight: 700;
        padding: 3px 10px;
        border-radius: 999px;
        white-space: nowrap;
    }
    .m3-cat-tag {
        display: inline-block;
        font-size: 11px;
        font-weight: 600;
        color: #93c5fd;
        background: rgba(59, 130, 246, 0.14);
        border: 1px solid rgba(59, 130, 246, 0.3);
        border-radius: 6px;
        padding: 2px 9px;
        margin-bottom: 8px;
    }
    .m3-meta-row {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 10px;
        font-size: 12px;
        color: rgba(255, 255, 255, 0.82);
    }
    .m3-meta-chip {
        background: rgba(255, 255, 255, 0.06);
        border-radius: 6px;
        padding: 4px 9px;
    }
    .m3-summary-bar {
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        align-items: center;
        gap: 12px;
        background: rgba(255, 255, 255, 0.035);
        border: 1px solid rgba(255, 255, 255, 0.1);
        border-radius: 12px;
        padding: 12px 16px;
        margin-bottom: 14px;
    }
    </style>
    """)


def _badge_html(label: str, level: str) -> str:
    bg, fg, border = PRIORITY_BADGE_STYLES.get(
        (level or "medium").strip().lower(),
        PRIORITY_BADGE_STYLES["medium"],
    )
    return (
        f'<span class="m3-badge" style="background:{bg};color:{fg};'
        f'border:1px solid {border};">{_esc(label)}</span>'
    )


def _safe_get(url: str, timeout: int = 20):
    try:
        resp = requests.get(url, timeout=timeout)
        if not resp.ok:
            return None, _extract_api_error(resp)
        return resp.json(), None
    except requests.exceptions.Timeout:
        return None, "Request timed out while fetching data from the backend."
    except requests.exceptions.ConnectionError:
        return None, "Cannot connect to backend API. Ensure FastAPI is running."
    except requests.exceptions.RequestException as exc:
        return None, f"Network error: {exc}"


def _safe_post(url: str, timeout: int = 120):
    try:
        resp = requests.post(url, timeout=timeout)
        if not resp.ok:
            return None, _extract_api_error(resp)
        return resp.json(), None
    except requests.exceptions.Timeout:
        return None, "AI request timed out. Please try again."
    except requests.exceptions.ConnectionError:
        return None, "Cannot connect to backend API. Ensure FastAPI is running."
    except requests.exceptions.RequestException as exc:
        return None, f"Network error: {exc}"


def _render_recommendations_column(rec_records: list | None):
    _render_html(f"""
    <div class="m3-col-header">
        <div class="m3-col-title">{svg_icon("lightbulb", "#fbbf24", 18)} AI Strategic Recommendations</div>
        <span class="m3-gemini-badge">Gemini Powered</span>
    </div>
    """)

    if not rec_records:
        st.info("No strategic recommendations available yet for this project.")
        return

    latest = rec_records[0]
    result = latest.get("result") or {}
    if result.get("fallback_used") and result.get("warning"):
        st.warning(result["warning"])

    items = result.get("strategic_recommendations") or result.get("recommendations") or []
    if not items:
        st.warning("Recommendation record exists but contains no items. Click Regenerate to refresh.")
        return

    with st.container(height=620):
        for item in items:
            priority = item.get("priority", "Medium")
            category = item.get("category", "Strategy")
            title = item.get("title", "Strategic Recommendation")
            desc = item.get("description", "")
            reason = item.get("reason") or item.get("why_it_matters") or item.get("action") or ""
            timeline = item.get("timeline", "Short-term (3-6 months)")
            impact = item.get("expected_impact") or item.get("expected_benefit") or "N/A"

            _render_html(f"""
            <div class="m3-card">
                <div class="m3-card-top">
                    <div class="m3-card-title">{_esc(title)}</div>
                    {_badge_html(f"Priority: {priority}", priority)}
                </div>
                <div class="m3-cat-tag">{_esc(category)}</div>
                <div style="font-size:13.5px;color:rgba(255,255,255,0.88);margin-bottom:8px;">{_esc(desc)}</div>
                <div style="font-size:12.5px;color:rgba(255,255,255,0.74);margin-bottom:6px;">
                    <strong>Why it matters:</strong> {_esc(reason)}
                </div>
                <div class="m3-meta-row">
                    <span class="m3-meta-chip">⏱️ {_esc(timeline)}</span>
                    <span class="m3-meta-chip">📈 {_esc(impact)}</span>
                </div>
            </div>
            """)


def _render_mitigation_column(pid: int, mit_records: list | None):
    _render_html(f"""
    <div class="m3-col-header">
        <div class="m3-col-title">{svg_icon("shield_check", "#34d399", 18)} Risk Mitigation & Improvement Engine</div>
        <span>{svg_icon("shield_alert", "#60a5fa", 18)}</span>
    </div>
    """)

    selected_cat = st.radio(
        "Filter Risks by Category",
        RISK_FILTER_CATEGORIES,
        horizontal=True,
        key="m3_risk_filter",
        label_visibility="collapsed",
    )

    if not mit_records:
        st.info("No risk mitigation strategies available yet for this project.")
        return

    latest = mit_records[0]
    result = latest.get("result") or {}
    if result.get("fallback_used") and result.get("warning"):
        st.warning(result["warning"])

    strategies = result.get("mitigation_strategies", [])
    overall_improvements = result.get("overall_improvements", [])

    if selected_cat != "All Risks":
        filtered = [
            s for s in strategies
            if selected_cat.lower() in str(s.get("category") or s.get("risk_category") or "").lower()
            or selected_cat.lower() in str(s.get("risk", "")).lower()
        ]
    else:
        filtered = strategies

    with st.container(height=580):
        if not filtered:
            st.info(
                f"No risks found under '{selected_cat}'. "
                "Switch filter to 'All Risks' to view all identified risks."
            )
        else:
            for item in filtered:
                category = item.get("category") or item.get("risk_category") or "General"
                risk_title = item.get("risk") or item.get("risk_title") or "Identified Risk"
                severity = item.get("severity", "Medium")
                priority = item.get("priority") or severity
                impact = item.get("impact") or f"{severity} Impact"
                explanation = item.get("explanation") or item.get("risk_explanation") or ""
                mitigation = item.get("mitigation") or item.get("mitigation_strategy") or ""
                improvement = item.get("improvement") or item.get("expected_outcome") or ""
                timeline = item.get("timeline", "Short-term (1-3 months)")

                _render_html(f"""
                <div class="m3-card">
                    <div class="m3-card-top">
                        <div style="font-size:14px;font-weight:700;color:#f87171;">⚠️ {_esc(risk_title)}</div>
                        {_badge_html(impact, severity)}
                    </div>
                    <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-bottom:8px;">
                        <span class="m3-cat-tag" style="margin-bottom:0;">{_esc(category)}</span>
                        {_badge_html(f"Severity: {severity}", severity)}
                        {_badge_html(f"Priority: {priority}", priority)}
                    </div>
                    <div style="font-size:12.5px;color:rgba(255,255,255,0.76);margin-bottom:8px;">
                        <strong>Risk Explanation:</strong> {_esc(explanation)}
                    </div>
                    <div style="font-size:13px;color:rgba(255,255,255,0.9);margin-bottom:6px;">
                        <strong>Mitigation Action:</strong> {_esc(mitigation)}
                    </div>
                    <div style="font-size:12.5px;color:#6ee7b7;margin-bottom:6px;">
                        <strong>Improvement Suggestion:</strong> {_esc(improvement)}
                    </div>
                    <div class="m3-meta-row">
                        <span class="m3-meta-chip">⏱️ Implementation Timeline: {_esc(timeline)}</span>
                    </div>
                </div>
                """)

        if overall_improvements:
            bullets = "".join(
                f"<li style='margin-bottom:4px;'>{_esc(imp)}</li>"
                for imp in overall_improvements
            )
            _render_html(f"""
            <div class="m3-card" style="border-left:3px solid #10b981;">
                <div class="m3-card-title" style="margin-bottom:6px;">{svg_icon("check_circle", "#10b981", 16)} Overall Business Improvements</div>
                <ul style="font-size:12.5px;padding-left:18px;margin:0;color:rgba(255,255,255,0.85);">{bullets}</ul>
            </div>
            """)


def show_milestone3_dashboard(api_base: str):
    _inject_m3_css()

    st.subheader(":material/lightbulb: Recommendations & Strategic Reasoning")
    st.caption(
        "Automatic Gemini-powered strategic recommendations "
        "and risk mitigation tailored to each project"
    )

    projects, proj_err = _safe_get(f"{api_base}/api/projects", timeout=15)
    if proj_err:
        st.error(proj_err)
        return

    if not projects:
        st.info(
            "No projects found yet. Submit a project in "
            "Project Input to automatically generate "
            "Strategic Recommendations & Risk Mitigation."
        )
        return

    project_map = {
        f"#{p['project_id']} - {p['project_name']} ({p['project_type']})": p
        for p in projects
    }
    labels = list(project_map.keys())

    synced_pid = st.session_state.get("selected_project_id")
    if synced_pid is not None:
        for lbl in labels:
            if project_map[lbl]["project_id"] == synced_pid:
                st.session_state["m3_project_selector"] = lbl
                break
    elif st.session_state.get("m3_project_selector") not in project_map:
        st.session_state["m3_project_selector"] = labels[0]

    def _on_m3_project_change():
        chosen = st.session_state.get("m3_project_selector")
        if chosen in project_map:
            new_pid = project_map[chosen]["project_id"]
            st.session_state["selected_project_id"] = new_pid
            st.session_state["strat_project_selector"] = chosen

    selected_label = st.selectbox(
        "Select Project to View Recommendations & Risk Mitigation",
        labels,
        key="m3_project_selector",
        on_change=_on_m3_project_change,
    )

    proj = project_map[selected_label]
    pid = proj["project_id"]
    st.session_state["selected_project_id"] = pid

    # Always fetch fresh project record so risk score matches Risk Score Engine identically
    fresh_proj, fresh_err = _safe_get(f"{api_base}/api/projects/{pid}", timeout=10)
    if fresh_proj and not fresh_err:
        proj = fresh_proj

    r_data = proj.get("risk_assessment")
    if r_data:
        score = round(float(r_data.get("overall_risk_score", 0.0)), 2)
        level = r_data.get("risk_level", "Medium")
        prob = round(100.0 - score, 2)
        if score < 35:
            score_color = "#4caf50"
        elif score < 65:
            score_color = "#ff9800"
        else:
            score_color = "#f44336"
        risk_summary_html = (
            f'<div style="display:flex;gap:14px;align-items:center;flex-wrap:wrap;">'
            f'<span>Overall Risk Score: <strong style="color:{score_color};">{score:.2f} ({_esc(level)} Risk)</strong></span>'
            f'<span>Success Probability: <strong style="color:#4caf50;">{prob:.2f}%</strong></span>'
            f'</div>'
        )
    else:
        risk_summary_html = (
            '<span style="color:#fbbf24;">Risk Assessment not yet generated '
            '(analyzed directly from project profile)</span>'
        )

    _render_html(f"""
    <div class="m3-summary-bar">
        <div style="font-size:13px;color:rgba(255,255,255,0.85);">
            <strong>Industry:</strong> {_esc(proj['industry'])} &nbsp;|&nbsp;
            <strong>Model:</strong> {_esc(proj['business_model'])} &nbsp;|&nbsp;
            <strong>Budget:</strong> ${float(proj['budget']):,.2f} &nbsp;|&nbsp;
            <strong>Target:</strong> {_esc(proj['target_market'])}
        </div>
        <div style="font-size:13px;">{risk_summary_html}</div>
    </div>
    """)

    rec_records, rec_err = _safe_get(f"{api_base}/api/projects/{pid}/recommendations", timeout=20)
    mit_records, mit_err = _safe_get(f"{api_base}/api/projects/{pid}/mitigation", timeout=20)

    if rec_err:
        st.error(f"Recommendations fetch error: {rec_err}")
    if mit_err:
        st.error(f"Mitigation fetch error: {mit_err}")

    attempted_key = f"m3_auto_attempted_{pid}"
    if not rec_err and not mit_err and not st.session_state.get(attempted_key):
        if not rec_records or not mit_records:
            st.session_state[attempted_key] = True
            needs_rerun = False
            if not rec_records:
                with st.spinner("Automatically generating AI Strategic Recommendations for this project..."):
                    rec_data, err = _safe_post(f"{api_base}/api/projects/{pid}/recommendations", timeout=120)
                    if err:
                        st.error(f"Automatic recommendation generation failed: {err}")
                    elif rec_data:
                        rec_records = [rec_data]
                        needs_rerun = True
            if not mit_records:
                with st.spinner("Automatically generating Risk Mitigation Strategies for this project..."):
                    mit_data, err = _safe_post(f"{api_base}/api/projects/{pid}/mitigation", timeout=120)
                    if err:
                        st.error(f"Automatic risk mitigation generation failed: {err}")
                    elif mit_data:
                        mit_records = [mit_data]
                        needs_rerun = True
            if needs_rerun:
                st.rerun()

    regen_c1, regen_c2, regen_c3 = st.columns([1, 1, 1.2])
    regen_rec = regen_c1.button("🔄 Regenerate Recommendations", key=f"m3_regen_rec_{pid}", use_container_width=True)
    regen_mit = regen_c2.button("🔄 Regenerate Risk Mitigation", key=f"m3_regen_mit_{pid}", use_container_width=True)
    regen_both = regen_c3.button("🔄 Regenerate Both", key=f"m3_regen_both_{pid}", type="secondary", use_container_width=True)

    if regen_rec or regen_both:
        with st.spinner("Regenerating strategic recommendations with Gemini..."):
            _, err = _safe_post(f"{api_base}/api/projects/{pid}/recommendations?force=true", timeout=120)
            if err:
                st.error(f"Failed to regenerate recommendations: {err}")
            elif not regen_both:
                st.success("Strategic recommendations updated!")
                st.rerun()

    if regen_mit or regen_both:
        with st.spinner("Regenerating risk mitigation strategies with Gemini..."):
            _, err = _safe_post(f"{api_base}/api/projects/{pid}/mitigation?force=true", timeout=120)
            if err:
                st.error(f"Failed to regenerate risk mitigation: {err}")
            else:
                st.success("Recommendations and risk mitigation updated!" if regen_both else "Risk mitigation strategies updated!")
                st.rerun()

    st.markdown("---")

    col_left, col_right = st.columns([1, 1.15], gap="large")
    with col_left:
        _render_recommendations_column(rec_records)
    with col_right:
        _render_mitigation_column(pid, mit_records)
